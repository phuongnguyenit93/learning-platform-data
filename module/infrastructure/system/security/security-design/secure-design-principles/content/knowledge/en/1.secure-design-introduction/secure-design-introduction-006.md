# Risk-Reduction Mindset Before Writing Code

## 1. One Design Decision Can Create Hundreds of Vulnerabilities

Suppose a development team is tasked with adding a **grade sheet export** feature to a learning platform. The familiar approach is to start writing an API, query class grades, generate a CSV file, and return a download link. When tested with an instructor account, the feature works.

Yet ask these questions before writing the first line of code:

- If a student changes the class ID in the request, does the API return another class's grade sheet?
- If two schools share the platform, can an account from school A request a report from school B?
- If the CSV file resides in storage with a public URL, who can read the data after the URL is shared?
- If an instructor's permissions are revoked right after the report is generated, can they still download the file?
- If the authorization service fails, will the system deny or skip the check?
- If the report-generation service is compromised, can it read all user data?

These questions primarily ask not **how to write a function**, but **what the system allows, whom it trusts, and how it responds when assumptions break**. They shape API architecture, service privileges, data models, file storage, and error-handling flows. Writing code very carefully on top of an overly permissive architecture can still produce an insecure system.

In the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, the core mindset is identifying risks before implementation and applying secure design principles such as **least privilege**, **secure by default**, **defense in depth**, **fail-secure error handling**, defining **trust boundaries**, and **attack surface reduction** to make verifiable architectural decisions.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish security risk, threat, weakness, and control within a design decision.
2. Turn business requirements into questions about assets, actors, trust boundaries, and abuse scenarios.
3. Prioritize risks by **likelihood, impact, and context** instead of listing arbitrary security measures.
4. Choose architectural-level controls, stating trade-offs and verification criteria before coding.
5. Practice this workflow on a grade sheet export feature with background processing and private file storage.

## 2. Shifting from "The Feature Works" to "The Feature Works Securely"

A typical functional requirement:

> Instructors can export the grade sheet of their class as a CSV.

This requirement **does not say enough** about who must not export, data scope, permission revocation, or failure handling. A secure design must add verifiable attributes, such as:

> Only an assigned instructor or authorized role may export grades for a class within the correct organization; reports are stored privately; every download checks current permissions; when permissions cannot be determined, access is not granted.

The difference shows up in the questions asked:

| Function-Only View | Design-Risk View |
| --- | --- |
| Does the API fetching data by `courseId` run? | Who controls `courseId`, and can it point to someone else's data? |
| Can the file be downloaded? | Who can retrieve the file, for how long, and what happens after permissions are revoked? |
| Can the worker generate reports? | How much data access does the worker need, and could it be abused to read out of scope? |
| Does a valid request return HTTP 200? | Are unauthorized requests denied across all equivalent paths? |
| Does the system run when services are healthy? | When authorization, queues, or file storage fail, which state remains safe? |

An early risk-reduction mindset does not demand a perfect design upfront. It requires **dangerous assumptions to be stated explicitly**, major risks to be addressed structurally, and residual risks to be recognized before release.

### Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Asset** | Something of value that needs protection | Grades, personal data, grade modification rights, access keys |
| **Threat** | A way an actor or event can cause harm | A user attempts to read grades of another class |
| **Weakness / Vulnerability** | A condition enabling a threat to become an incident | The API checks only login, not permissions on the class |
| **Risk** | Likelihood combined with the consequence of an adverse scenario | Mass grade exposure if anyone can alter `courseId` |
| **Control** | Measure reducing likelihood or impact | Per-resource authorization, tenant isolation, access logging |
| **Residual risk** | Risk remaining after controls are applied | A time-limited download URL can still be shared while valid |

A specific vulnerability is one way risk manifests; not all risks stem from syntax errors or library bugs. For instance, placing all private reports in a public bucket is a flawed **configuration and architectural decision**, even if the CSV-generation code has zero bugs.

## 3. Starting from Assets, Consequences, and Protection Goals

Before selecting a framework, endpoint, or encryption technology, answer: **if the system is abused or fails, what actually causes harm?**

For the grade sheet export feature, key assets include:

- **Data:** grades, student identifiers, instructor comments, and generated reports.
- **Business capabilities:** exporting reports, modifying grades, assigning instructor permissions, accessing multiple classes or organizations.
- **Access credentials:** login sessions, tokens, service identities, keys used to access storage.
- **System resources:** CPU for report generation, file storage space, database queries, queue capacity.

For each asset, ask three groups of questions:

1. **Confidentiality:** Who may read it? What happens if data leaks to other users, other organizations, or the public?
2. **Integrity:** Who may modify it? Can unauthorized changes falsify academic results or business decisions?
3. **Availability:** If the feature is overloaded or a dependency fails, who is affected, for how long, and what recovery paths exist?

For example, grade sheets are private data: leaking one class's grades is already an incident; leaking reports across all schools has a far greater impact. Conversely, a few minutes of delay in file export may be acceptable if the business does not require real-time output. Recognizing these differences helps **invest controls proportionally to consequences**, instead of applying the same solution everywhere.

**Output needed before coding:** a list of assets, legitimately authorized actors, sensitive operations, and the impact of at least one disclosure, tampering, or disruption scenario.

## 4. Identifying Who Participates and Where Trust Changes

### 4.1. Listing Actors and Actually Needed Permissions

It is not just "user" and "admin." A multi-school platform may have students, instructors, academic managers, report export services, operations accounts, and external integrations.

Permissions must bind to **identity + action + resource + scope**, rather than checking role names alone:

| Actor | Legitimate Need | Permissions They Should Not Have by Default |
| --- | --- | --- |
| Student | View their own published grades | Export the whole class or other classes |
| Instructor | Export grades for assigned classes per policy | Read every class across every school |
| Academic manager | View reports within assigned unit | Default access to platform-wide data |
| Export worker | Read required data and write output files | Modify grades, manage accounts, read all tenants unrestricted |
| Operations tooling | View job status, health metrics | Automatically read grade contents or retrieve download keys |

A system can authenticate an instructor accurately and still grant wrong permissions if it fails to check **whether the class is still under that instructor's assignment**.

### 4.2. Map Trust Boundaries; Do Not Assume Everything "Server-Side" Is Trusted

A trust boundary appears whenever data or actions cross between zones with different control authorities. For example:

```mermaid
flowchart LR
    B["Instructor browser"] -->|"Untrusted request, class ID by default"| A["API"]
    A -->|"Check identity, tenant, class, and action"| P["Permission policy"]
    A -->|"Scope-constrained task"| Q[("Queue")]
    Q -->|"Payload must be re-verified"| W["Report generation worker"]
    W -->|"Read only within granted scope"| D[("Database")]
    W -->|"Write private file"| S[("File storage")]
    B -->|"Download request"| A
    A -->|"Read only after checking current permissions"| S
```

Pay attention on the diagram to:

- **Client → API:** parameters, self-asserted identities, and filenames come from a user-controlled environment; they must be authenticated, verified, and constrained.
- **API → queue → worker:** messages can be stale, duplicated, altered by misconfiguration, or carry an expired scope. Workers should not treat every payload field as proof of permission.
- **Worker → database:** a worker with an overly broad DB account can turn a worker bug or compromise into a platform-wide incident.
- **Application → file storage:** the fact that an API previously allowed report creation does not automatically make every URL pointing to the report safe.
- **Tenant A ↔ Tenant B:** even when sharing services and database tables, the rights of two organizations must remain isolated.

**A useful recurring question:** If one component is controlled by an attacker, what mechanism still allows the next component to reject out-of-scope actions?

## 5. Thinking Ahead About How the Feature Can Be Abused or Break

Instead of describing only the "happy path," sketch **abuse cases**: an actor tries to use the feature through the UI or call services directly to achieve an unauthorized outcome.

For example:

1. A student guesses a class ID and calls the export API as if they were an instructor.
2. An instructor at school A modifies `tenantId` or `courseId` to export school B's data.
3. Someone with a report download URL shares it in a group chat.
4. An instructor's permissions are revoked, yet old reports remain in file storage.
5. A request is replayed repeatedly, spawning thousands of jobs and exhausting CPU and storage.
6. A worker receives a job while the authorization service is unresponsive, then proceeds using broad default permissions.

These scenarios must include both **deliberate abuse** and **unintentional failures**. Developers may not control network outages or dependency crashes, but they can design safe responses.

### Using STRIDE to Avoid Blind Spots

STRIDE is a way to ask questions during threat modeling; not every category is mandatory for every feature:

| Category | Questions for the Report Export Feature |
| --- | --- |
| **S – Spoofing** | Can a leaked token be used or a worker identity spoofed? |
| **T – Tampering** | Can `courseId` in a job be modified or file contents altered after export? |
| **R – Repudiation** | Can we tell who created, downloaded, and shared export rights during an investigation? |
| **I – Information Disclosure** | Can URLs, error responses, logs, or reports expose someone else's grades? |
| **D – Denial of Service** | Can a user submit many heavy jobs to overload the system? |
| **E – Elevation of Privilege** | Can a student, instructor, or worker perform actions beyond their scope? |

Do not try to build a long threat list just to fill out a template. Every meaningful scenario should link to an **asset**, **path**, **consequence**, and **decision that can change the design**.

## 6. Prioritizing Risks Before Choosing Controls

Not every scenario warrants the same investment. You can use qualitative scales of **likelihood** and **impact** (low / medium / high) with stated reasoning:

- Likelihood is influenced by exposure, ease of exploitation, who can reach the path, and existing controls.
- Impact reflects the number of affected people or organizations, data sensitivity, disruption potential, and recovery difficulty.
- Priority is a **context-dependent decision**, not an exact product of multiplying arbitrary numbers.

An initial assessment table for the grade export feature:

| Risk | Assumed Likelihood | Impact | Priority | Basis for Assessment |
| --- | --- | --- | --- | --- |
| Export API lacks class-level authorization check | High | High | Very high | Any logged-in user can swap IDs and call directly |
| Report storage bucket configured as public | Medium | High | High | A single leaked URL exposes personal data |
| Worker has read permission across all tenants | Medium | High | High | If the worker fails or is compromised, blast radius is broad |
| Repeated export jobs cause overload | Medium | Medium | Medium | Impacts availability; mitigatable via resource limits |
| Slow report export under heavy load | High | Low to medium | Per SLA | Business can tolerate asynchronous processing |

The levels above are **illustrative assumptions only**. With real data on user counts, permission systems, deployment setup, exposure, and legal obligations, the team must re-evaluate. One cannot assume every system carries identical risk levels.

A well-prioritized control usually addresses the **root cause**. If queries are not scoped by tenant, extending log retention or adding alerts cannot replace fixing data-access rules.

## 7. Turning Risks into Architectural Decisions

After identifying risks, the team must choose **where controls sit, who owns them, and what failure states look like**.

### 7.1. Choosing Security Invariants

A **security invariant** is a property the system must preserve on every valid path, even when users alter parameters or a component fails.

For the grade sheet export feature:

1. No one may create or download a class report outside their current permission scope.
2. Every job and every report belongs to a server-determined tenant and data scope.
3. No report is public by default.
4. Authorization lookup failures never become access grants.
5. The report worker has no permission to modify grades or administer users.
6. Reports do not persist indefinitely; retention and deletion policies must be explicit.

These invariants let the team evaluate different solutions without tying immediately to a specific framework.

### 7.2. Applying Secure Design Principles at the Right Places

| Principle | Concrete Architectural Decision | Risk Reduced |
| --- | --- | --- |
| **Least privilege** | Worker has only permissions needed to read scoped grades, create files, and update job status | Limits impact if the worker or its service key is compromised |
| **Secure by default** | Newly created files are stored privately; access is denied without explicit policy rules | Prevents new resources from becoming public automatically |
| **Defense in depth** | API permission checks; tenant constraints in queries; storage permissions; download path controls | A single mistake is unlikely to cause broad data leakage |
| **Fail securely** | When permissions cannot be verified, do not return reports; return appropriate errors and log safely | Prevents "skip check to keep going" during dependency outages |
| **Minimize attack surface** | No public storage read paths; disable debug endpoints; rate-limit API and job creation | Fewer paths to access or abuse |
| **Complete mediation** | Check permissions on job creation, job status checks, and file downloads | Avoids leaving an unguarded path to the same data |

Note: UI security keeps the user experience clear, but resource permissions must be enforced in an authoritative server component. A valid ID, an unexpired token, or an existing job **does not prove by itself** that the caller is authorized to read the corresponding data.

### 7.3. Comparing Options Before Writing Code

Suppose reports are large and must be generated asynchronously. The team weighs download mechanisms:

| Option | Benefit | Risk / Trade-off |
| --- | --- | --- |
| Public storage URL | Simple, fast download | Anyone with the URL can read it; hard to revoke; unsuitable for sensitive data |
| Short-lived signed URL after permission check | Storage serves downloads directly; reduces API load | URL can be used by another recipient while valid; immediate permission revocation may not block already-issued URLs |
| Download via API with authentication and live permission check | Every download enforces the latest policy; centralized access control | Increases application load and transfer cost; requires designing performance, timeouts, and safe streaming |

If the business requires permission revocation to take effect **immediately at download time**, downloading through the API with per-request authorization fits better. If a short window for signed URLs is acceptable, explicitly document window length, URL protection, sharing risks, and residual risk. No single choice is universally optimal; what matters is **recording selection criteria upfront**.

## 8. Practicing the Design of the Report Export Feature

### 8.1. Locking Down the Security Contract Before Implementation

The API can be described at the design level:

```text
POST /courses/{courseId}/grade-exports
  - Require valid identity
  - Determine tenant from verified context
  - Check export permission on courseId within that tenant
  - Create job bound to tenant, course, requester, and allowed scope
  - Return jobId, do not immediately return a public URL

GET /grade-exports/{jobId}
  - Check caller has permission to view job status
  - Do not disclose jobs belonging to another tenant

GET /grade-exports/{jobId}/download
  - Check current permissions for the exported data
  - Read object only from private storage
  - Deny when permissions cannot be verified
```

Specifically, `jobId` is an **identifier**, not a password or access pass. Knowing `jobId` must never bypass authorization checks.

### 8.2. Clarifying the Processing Flow and Component Responsibilities

1. User requests report export, sending `courseId`.
2. API authenticates, derives tenant from verified identity, looks up the class, and evaluates `exportGrades` permission.
3. When permitted, API creates a job with the needed fields. Never trust client-supplied `tenantId`, roles, or student lists.
4. Worker picks up the job, validates structure and processing scope constraints; uses a least-privilege service identity. If permissions can change while queued, design specifies how to re-verify before generating the report.
5. Worker writes the file into private storage, linked to the job and retention policy; API allows download only after appropriate permission checks.
6. When the job expires or is no longer needed, the system deletes the file per policy; errors and critical accesses leave sufficient trace for investigation without logging exposed data.

A **pseudocode** snippet highlights where controls belong:

```ts
async function requestGradeExport(request) {
  const principal = requireAuthenticatedPrincipal(request);
  const course = await courses.findWithinTenant(
    request.params.courseId,
    principal.tenantId
  );
  if (!course) return notFound();

  const allowed = await policy.can(
    principal,
    "exportGrades",
    course
  );
  if (!allowed) return forbidden();

  // tenantId and requesterId come from server-side trusted context.
  const job = await exports.create({
    tenantId: principal.tenantId,
    courseId: course.id,
    requesterId: principal.id,
    state: "PENDING"
  });
  await queue.enqueue({ jobId: job.id });
  return accepted({ jobId: job.id });
}
```

This illustrates decision placement, not a complete implementation. A production system must keep job creation and message enqueueing consistent when one step fails (e.g., via an outbox), guard against duplicate job submissions, and validate worker integrity. The download API and worker must still perform their respective checks; a check at the job-creation API **is not permanent authorization**.

### 8.3. Designing Failure Paths Too

| Failure | Expected Behavior | Rationale |
| --- | --- | --- |
| Caller cannot be authenticated | Deny sensitive request | No identity to base permission decisions on |
| Authorization service does not respond | Grant no extra permissions or return data; return controlled error | Prevents dependency outages from bypassing verification |
| Duplicate job submission | Handle idempotently or detect duplicates per policy | Avoids duplicate files and unexpected load |
| Worker loses data access permission | Job fails safely; never self-elevates privileges | Preserves service privilege boundaries |
| File storage unreachable | Do not return another file or fallback public path | Preserves data confidentiality invariant |
| User loses permission before download | Deny new download attempts per current policy | Ensures permission revocation takes effect on the download path |
| Job runs too long or file is too large | Enforce time, size, and resource limits | Protects availability |

For every error, information returned to the client must be enough for the user to act on without exposing storage structure, another tenant's data, or service secrets. Investigative logs should include correlation ID, identity, and check result as appropriate; avoid logging grade sheets, tokens, or sensitive download URLs.

### 8.4. Turning Invariants into Test Criteria

Do not wait for code to think about tests. Write **allowed** and **denied** conditions right in the design doc:

| Test Scenario | Required Outcome |
| --- | --- |
| Assigned instructor creates and downloads report | Permitted within proper scope |
| Student calls job creation API directly | Denied |
| Instructor changes `courseId` to an unassigned class | Denied |
| Instructor in tenant A sends class ID from tenant B | Cannot read tenant B data |
| User guesses someone else's `jobId` | Cannot view status or download file |
| Instructor permissions revoked after job completes | Subsequent download attempts denied per chosen policy |
| Authorization service times out | No new permissions created or out-of-scope reports returned |
| Worker attempts grade modification using its service identity | Denied by actual access controls |
| User creates jobs exceeding quota | Rate-limited or throttled per resource policy |

This list serves as a **design verification contract** for development and subsequent testing. It helps reviewers spot missing controls before running a single line of code.

## 9. A Short Process for Architecture Review Sessions

A feature-design review can follow seven steps:

1. **State the business goal in one sentence.** Specify who needs to do what and on which resource.
2. **Select critical assets.** Ask what concrete harm occurs if data is misread, tampered with, or unavailable.
3. **Map data flows and trust boundaries.** Include users, background services, data stores, external providers, and admin paths.
4. **Identify abuse cases and dependency failures.** Examine ID swapping, stale permissions, source spoofing, message replay, resource exhaustion, and auth/authz outages.
5. **Prioritize using evidence and assumptions.** Clearly note what is known versus what must be tested or confirmed with business owners.
6. **Choose boundary controls and record trade-offs.** Apply least privilege, default deny, defense in depth, fail-secure error handling, and entry-point minimization.
7. **Define invariants and test criteria.** Write success cases, denial cases, and conditions that must hold during failures.

### Template for Recording a Design Decision

A brief record prevents the team from losing track of why an approach was chosen:

```text
Decision: Download grade reports through an API checking current permissions.

Context:
- Reports contain students' personal information.
- Class assignment permissions may change at any time.

Primary Risk:
- Out-of-scope users retain old URLs and continue downloading reports.

Options Considered:
- Public URL: rejected because downloaders cannot be controlled.
- Short-lived signed URL: fast, but leaves a URL-sharing window.
- Download via API: re-checks permissions per download, adds transfer cost.

Selection:
- API verifies identity and class permissions before reading the private file.

Residual Risk / Trade-offs:
- API bears file transfer load; requires size limits and monitoring.

Verification Criteria:
- After permission revocation, all new download requests are denied.
- Users of another tenant cannot retrieve reports using jobId.

Owner / Review Trigger:
- Feature team; revisit when changing the permission model
  or switching file distribution mechanisms.
```

The goal of this record is not bureaucracy, but helping implementers and reviewers understand **why a control exists** and when it must be re-evaluated.

## 10. Signs of Thinking Too Late

During reviews, watch out for these statements:

**"We'll finish the API first and add permissions later."** If tenant or resource permissions are missing from the data model, retrofitting them later may require rewriting every query and export path. Define permission scopes upfront.

**"The frontend already hides the button."** Users can call APIs directly or tamper with parameters. The UI is not an enforcement boundary over data.

**"All services are on the internal network, so they trust each other."** An internal service can still be misconfigured or compromised. Connectivity and data access should follow actual need.

**"We have logs, so if data leaks we can trace it."** Logs support detection and investigation; they do not stop unauthorized data from being returned. Block it right at the access path.

**"When auth fails, let traffic through so we don't disrupt users."** For sensitive operations, granting access without verification can have severe consequences. Engineer availability into the authorization system instead of opening access during failures.

**"We use HTTPS, so the file download URL is secure."** HTTPS protects the transport channel; if a URL allows unauthorized users to download a file, HTTPS does not fix that flaw.

**"We must deploy every possible security measure."** Unsuitable, redundant controls add complexity. Choose controls based on risk, asset value, attack paths, and operational capability, then assess residual risk.

## 11. Practice Exercise: Decisions Before Building a New Feature

**Prompt:** A learning platform wants to let instructors send student submissions to an external grading service. Grading results return via webhook. The team is considering sending the full file along with student details and letting the webhook update grades directly.

Answer for yourself:

1. Which assets need protection? Which data actually needs to leave the system?
2. Which trust boundaries appear when submission files and grading results cross the external service?
3. If someone spoofs a webhook or replays an old result, what could be corrupted?
4. Does the external grading service need the student's full name, email, and internal ID?
5. If the grading service suffers an outage or returns invalid data, what is the safe state for submissions and grades?
6. What are three critical test criteria to write before coding?

### Reference Guidance

**Assets and data minimization:** submission files, student identity, feedback, and grades are assets. Send only fields needed for grading; random request IDs can replace personal details if business rules allow. Outbound data transfers must align with the organization's data protection rules.

**Trust boundaries:** from API to external system, from external system into webhook, from webhook into the grade-recording service, and from that service to the database. Do not automatically treat partner-returned data as valid or authorized to update grades.

**Anti-spoofing and anti-replay:** verify sender identity with an appropriate mechanism (e.g., properly validated message signatures); bind results to created requests, enforce timestamps or event IDs, and handle duplicates. Results must pass format validation, submission-state checks, and business rules before being persisted.

**Least privilege:** the integration needs only permissions required to receive files and return results. The webhook receiver should not hold administrative privileges over all grades; the business service decides whether to accept an update.

**Fail securely:** invalid webhooks are rejected; if the sender or submission state cannot be verified, preserve existing grades and record the event for handling. Partner outages must not automatically mark submissions as passed or publish grades.

**Test criteria:** a spoofed webhook cannot alter grades; a replayed result causes no erroneous or duplicate update; a result belonging to another submission or another tenant is denied. Additional tests can cover partner timeouts and revoked instructor permissions.

## 12. Pre-Coding Checklist

Check off each item during design review:

- [ ] I know the assets to protect and the consequences if they are disclosed, modified, or disrupted.
- [ ] I have specified who can perform each action on which resource, within which tenant/scope.
- [ ] Data flows and trust boundaries have been drawn or described.
- [ ] Assumptions such as "logged in," "on internal network," or "hard-to-guess URL" have been examined.
- [ ] I have described at least one abuse path, one privilege-escalation/bypass case, and one dependency-failure case.
- [ ] Service permissions, APIs, data access, and default configurations are limited to what is needed.
- [ ] Controls sit at authoritative enforcement points, including background paths and data downloads.
- [ ] High-priority risks are addressed by concrete decisions; residual risks are documented.
- [ ] Clear test criteria exist for both allowed and denied paths.
- [ ] Owners and triggers for re-evaluating decisions are defined.

### Key Takeaway

A secure design mindset begins by asking **"what could cause harm, and which decisions reduce that harm?"** before asking **"how do we write the code?"** Move from assets, actors, trust boundaries, and abuse scenarios to architectural choices, security invariants, and verification criteria. Doing so prevents flaws from repeating across features, contains impact when a component fails, and makes trade-offs explicit right from the design phase.
