# Attack Surface in Design

## 1. Why Think About Attack Surface Before Writing Code?

A learning platform needs students to submit assignments, instructors to download submissions for grading, the system to send notifications, and an external automated grading partner to return results via webhook. The development team plans to expose an API for each feature, build an admin page, add a file storage bucket, and connect to external services.

Every feature serves a legitimate business purpose. However, a design that only asks **"does the feature work yet?"** often misses critical questions:

- Which points can receive data, requests, or connections from the outside?
- Which entry points can perform sensitive actions, even if users do not see a button in the UI?
- From where can service accounts, admin APIs, debug ports, and file repositories be accessed?
- Which trust boundaries do uploaded files, webhooks, and results from external services cross?
- If one component is compromised, which other components can it call and what data can it read?
- Are there any components, permissions, or data flows that are not actually needed to meet business requirements?

The set of points where an actor can interact, send data, or attempt to exploit to affect the system is called the **attack surface**. Evaluating the attack surface during design helps uncover attack paths before they are replicated across code, deployment, and operations.

This lesson belongs to the **Attack Surface Reduction** chapter in the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. It ties into secure design objectives: applying **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identifying **trust boundaries**, and evaluating architectural decisions before implementation.

### Learning Objectives

After this lesson, you can:

1. Explain the attack surface at the architectural level and distinguish it from vulnerabilities, threats, and risks.
2. Identify the entry points, data paths, reachability, and execution permissions that make up the attack surface.
3. Draw data flow diagrams, mark trust boundaries, and build an attack surface inventory.
4. Evaluate options for reducing the attack surface while preserving required business functionality.
5. Translate design decisions into controls and verification criteria that can be executed before release.

## 2. What Is the Attack Surface and What Does It Include?

The **attack surface** is the totality of **reachable points and interaction capabilities** through which an actor can attempt to cause unintended impact on system assets. An actor can be an outsider, a logged-in user, an integrated service, a compromised internal account, or a faulty software component.

The attack surface spans multiple layers, not just public URLs:

| Layer | Examples | Questions to Ask |
| --- | --- | --- |
| **Interfaces and APIs** | Login page, report export API, internal APIs, WebSocket, GraphQL | Who can call it? Which methods and operations are supported? |
| **Network Infrastructure** | Service ports, ingress, DNS, VPN, admin interfaces, database ports | Do connections travel from untrusted zones to sensitive zones? |
| **Input Data** | Uploaded files, URLs, JSON, images, documents, webhooks, queue messages | Who controls the content? Which component parses or executes it? |
| **Identity and Permissions** | User accounts, API tokens, service accounts, IAM roles, deployment keys | What can an identity do and on which resources? |
| **Data and Storage** | Buckets, backups, file download paths, caches, exported data | What data could be unintentionally read, modified, or exposed? |
| **Operations and Development** | Health/debug endpoints, admin consoles, CI/CD, logging systems, runtime config | Do supporting tools open additional access or control capabilities? |
| **Dependencies and Integrations** | SDKs, library packages, images, email/grading services, other providers | Which components are trusted and can introduce data or code into the system? |

Not every present component is exploitable. However, **the more unnecessary capabilities and access paths exist**, the more places the team must protect, patch, test, and monitor.

### Distinguishing Commonly Confused Concepts

| Concept | Question | Example |
| --- | --- | --- |
| **Attack surface** | What points or capabilities does the system have that can be reached or abused? | The `/admin/exports` API can receive requests from the Internet |
| **Attack vector** | Which path or method can an actor use to attack? | Sending requests to the admin API using a leaked token |
| **Vulnerability** | What weakness can be exploited? | The API fails to check permissions on the resource |
| **Threat** | What could cause harm and how? | An unauthorized person attempts to download gradebooks |
| **Risk** | What is the likelihood and impact of the bad scenario? | Exposure of data across multiple classes when the export endpoint is abused |
| **Control** | Which mechanism reduces likelihood or impact? | Restricting admin access paths, enforcing authorization checks, reducing service permissions |

For example: **a publicly exposed admin endpoint** is part of the attack surface; **missing authorization checks** is a vulnerability; **exposure of student grades** is a consequence that can constitute risk. Shrinking the attack surface reduces opportunities for access and abuse, but **does not automatically prove that every remaining point is secure**.

## 3. The Attack Surface Has More Dimensions Than Endpoint Count

Counting open APIs and ports is useful when building an inventory, but it is not enough to assess risk. Two systems with 20 endpoints can have vastly different exposure levels.

Analyze at least six dimensions:

1. **Reachability:** Public Internet, partner network, internal network, management environment, or local process only?
2. **Input trustworthiness:** Self-declared user input, partner webhook, internal message, complex files, or verified data?
3. **Privilege strength:** Read-only public data, read personal data, update grades, manage identities, or modify infrastructure?
4. **Asset sensitivity and scope:** One submission, one class, one tenant, or the entire platform?
5. **Complexity and state:** A static endpoint, multi-state API, file parser, batch function, or replayable asynchronous flow?
6. **Observability and recovery:** Are there controls and detection for anomalous behavior, permission revocation, component isolation, and safe recovery?

An endpoint that only returns public data has a different impact level than an endpoint that can export all gradebooks. An internal API using a privileged admin account remains a significant surface if it can be called by another compromised service.

**There is no simple formula where "fewer endpoints = secure."** The goal is to **eliminate unnecessary paths and capabilities**, then control what must exist.

### External and Internal Surface

- **External:** Points that users and systems outside the trust boundary can reach directly, such as public APIs, webhook endpoints, or public file buckets.
- **Internal:** Capabilities of components on the internal network, service-to-service permissions, admin interfaces, queue messages, database queries, and operational accounts.

A component on the internal network can still process untrusted data or be compromised. Therefore, **"behind a firewall" does not mean the attack surface is eliminated**; it only changes reachability and the associated control layers.

## 4. Identifying the Attack Surface From an Architecture Diagram

Suppose the learning platform has the following processing flow:

```mermaid
flowchart LR
    STUDENT["Student / browser"] -->|"Log in, submit file, view grades"| EDGE["Ingress / API Gateway"]
    TEACHER["Instructor"] -->|"View class, export grades"| EDGE
    PARTNER["External grading service"] -->|"Webhook returns results"| WH["Webhook endpoint"]
    EDGE --> APP["Business API"]
    WH --> APP
    APP -->|"Job message"| Q[("Queue")]
    Q --> WORKER["File processing / report export worker"]
    APP --> DB[("Multi-tenant DB")]
    WORKER --> DB
    WORKER --> STORE[("Private file store")]
    APP --> STORE
    OPS["Operator"] -->|"Privileged administration"| MGMT["Internal admin interface"]
    MGMT --> APP
```

This diagram is a **starting point**, not a security guarantee. It needs trust boundaries, sensitive data, and the capabilities of each connection annotated.

### Boundaries to Mark

| Boundary | Assumption to Verify | Risk if Assumption Fails |
| --- | --- | --- |
| Browser → API | Client can send any syntactically valid parameter and has no inherent authority over resources | Changing `courseId` or `jobId` to read others' data |
| Partner → Webhook | Messages may be spoofed, replayed, or malformed | Invalid grading results alter grades |
| API → Queue → Worker | Jobs may be duplicated, stale, or carry an invalid scope | Worker queries excessive data or executes unauthorized operations |
| Worker → DB / File store | Worker identity holds only required permissions | Compromised component causes broad data exposure or tampering |
| Operator → Admin interface | Only authorized identities from controlled access paths | Admin tools abused to escalate privileges or alter data |
| Tenant A ↔ Tenant B | A shared connection does not drop ownership constraints | Cross-school, cross-class, or cross-organization access |

**Key design question:** If the component on the left is compromised or sends bad data, does the component on the right enforce appropriate permission limits and data validation?

### Distinguishing Data Flow From Control Flow

A connection solely for sending metrics carries different risk than a connection that allows running administrative tasks. When drawing diagrams, specify **permitted actions** rather than just connecting boxes with arrows. "API → DB" is too generic; "API only `SELECT`s student data within tenant scope" helps identify the permission limits that need verification.

## 5. Design Decisions That Commonly Bloat the Attack Surface

### 5.1. Publicly Exposing Entry Points Meant to Be Internal Only

For example: admin ports, profilers, debuggers, data export endpoints, or databases placed on a shared public ingress for "convenient access." Even with authentication, these points create additional paths from the Internet to sensitive capabilities.

**Reduction approach:** Do not publish features that have no public requirement; separate administrative paths, restrict connection sources, and enforce authorization at the service. Do not treat hard-to-guess paths as a protection mechanism.

### 5.2. Generic APIs With Overly Broad Permissions

An endpoint like `POST /admin/action` accepting dynamic action types can create many hard-to-control capabilities. An "export everything" API shared across multiple audiences can also expand data scope beyond necessity.

**Reduction approach:** Design explicit permitted actions scoped by resource, role, and boundary; avoid unnecessary generic command execution mechanisms.

### 5.3. Experimental Features Left in Production

Routes like `/debug`, `/test-upload`, sandbox environments sharing real infrastructure, or overly privileged demo accounts can be forgotten after development.

**Reduction approach:** Strip them from builds/deployments or lock them down with sufficiently strong policy if actually required; verify the final configuration and actual network entry points.

### 5.4. Unnecessarily Expanding Input Data Types

Allowing uploads of many file types, unlimited sizes, or passing unverified content into complex parsers increases processing paths and failure modes.

**Reduction approach:** Support only formats required by business needs, enforce size limits, process files in isolation, verify content, and restrict parser component permissions. Checking file extensions alone does not prove content is safe.

### 5.5. Services Able to Call and Read Too Much

A worker tasked solely with generating CSVs that uses a database account able to modify grades, read all tenants, and manage buckets has a wider attack surface than needed.

**Reduction approach:** Separate identities per component, action- and resource-scoped permissions, appropriate lifetimes, tenant constraints in queries, and limits on calling other services.

### 5.6. Uninventoried Third-Party Integrations or Dependencies

Every new webhook, SDK, code-execution component, library package, and provider can introduce additional data or capabilities into the system.

**Reduction approach:** Integrate only what is needed, verify data sources, scope credential permissions, evaluate shared permissions/data, and maintain dependency update management. Deleting every library is not always better: reimplementing standard mechanisms in-house can increase bugs and maintenance cost.

## 6. Method for Evaluating Attack Surface Before Implementation

### Step 1 — Lock Down Features and Assets

Explicitly state **who needs to do what on which asset**, e.g.: "An assigned instructor can download the grade report for classes belonging to their tenant." Identify personal data, grades, submission files, access keys, data modification capabilities, and operational resources requiring protection.

### Step 2 — Inventory Entry Points and Permissions

List APIs, URLs, ports, webhooks, queues, jobs, admin consoles, file stores, CI/CD, and identities. For each point, record **reachability, accepted input types, performable actions, and impactable assets**.

### Step 3 — Map Data Paths and Mark Trust Boundaries

Paths from client to API, webhook to worker, worker to DB, and application to file store must be clearly specified. Note indirect paths such as signed download URLs, backups, caches, and multi-tenant data tables.

### Step 4 — Write Abuse Scenarios

Ask whether users can swap IDs, submit out-of-scope file types, spoof webhooks, call admin endpoints, exploit leaked keys, or flood jobs. Describe concrete consequences rather than simply writing "could be hacked."

### Step 5 — Find Unnecessary Parts

For each entry point and permission, ask: **is it strictly required to fulfill the approved functionality?** If not, consider removing it. If so, look for ways to narrow callers, operations, data, scope, duration, and environment.

### Step 6 — Choose Controls and Document Trade-Offs

Tie every change to a specific risk. For instance, closing a debug port reduces process-control paths; restricting worker permissions reduces impact if the worker is compromised. Document the operational cost or availability impact of the choice.

### Step 7 — Define Verification Evidence

Write test cases and configuration checks **before writing code**: admin paths unreachable from the Internet, worker unable to modify grades, reports undownloadable without authorization, unauthenticated webhooks unable to alter data.

### Step 8 — Maintain the Inventory Across the Change Lifecycle

Whenever adding an API, opening a port, granting an IAM role, deploying an integration, or changing a data flow, re-evaluate the inventory. The attack surface is not static after release day.

## 7. Attack Surface Inventory Table for Reviews

A concise table needs enough detail to drive decisions:

| ID | Entry Point / Capability | Who Can Reach It? | Asset / Permission | Needed? | Reduction Approach & Evidence |
| --- | --- | --- | --- | --- | --- |
| AS-01 | Submission API | Authenticated students | Submission files, storage | Yes | Enrolled classes only; format/size limits; test cross-class access |
| AS-02 | Auto-grading webhook | Partner service and actors able to send HTTP to endpoint | Grading results, submission state | Yes | Verify source, job, anti-replay; test forged messages |
| AS-03 | Grade export API | Authorized instructors/staff | Sensitive per-class data | Yes | Check actor–action–resource–tenant; test ID tampering |
| AS-04 | Worker debug console | Currently configured via public ingress | Process state and control capabilities | No | Remove route/port in production; verify actual listeners/ingress |
| AS-05 | Report store | Worker and download API | CSV files containing personal data | Yes | Private bucket; only authorized API reads appropriately; test public download |
| AS-06 | Export worker DB account | Worker if compromised | Currently has read/write across all grades | Yes, but too broad | Scope down to read-only within required range; verify `UPDATE` is denied |
| AS-07 | Legacy demo endpoint | Internet users | Test data and config may still exist | No | Remove from release; check API inventory |

**"Who Can Reach It?"** must reflect actual deployment reality. An endpoint requiring a token can still be called from the Internet; that differs from an endpoint present only in the management zone. Both still require proper authentication and authorization.

## 8. Architectural Strategies to Reduce the Attack Surface

### 8.1. Eliminate Unnecessary Capabilities

This is often the strongest approach because a component that no longer exists needs no dedicated protection path. Examples: removing test APIs, legacy services with no users, debug ports, or unused file-publishing permissions.

Removal must be based on business and dependency impact assessment; do not delete an endpoint actively used by an integration simply because traffic is low.

### 8.2. Reduce Exposure

An API genuinely meant only for operations should not traverse public paths if unnecessary. Use network segmentation, private ingress, connection policies, and appropriate identities to restrict who can reach it.

**Note:** Moving from public to internal reduces who can reach it, but does not replace authorization checks. Internal services can still have bugs or be compromised.

### 8.3. Reduce Per-Point Capabilities and Permissions

Restrict a worker to required actions; restrict endpoints to required resources and methods; restrict download URLs to appropriate objects and lifetimes. Data permissions should follow tenant/class, not client-asserted IDs.

Least privilege reduces **achievable impact** even when an entry point remains.

### 8.4. Reduce Data and State to Process

Accept only required fields, formats, and sizes. Do not pass personal data to partners if the workflow can use scoped reference IDs. For grading results, accept only permitted states and business transitions.

Constraining input data **does not replace authentication or authorization**; it reduces the processing branches and edge cases the system must defend.

### 8.5. Control at Every Boundary

The API checks user permissions; the worker verifies jobs and scopes queries; the file store keeps data private; the gateway rate-limits traffic; monitoring detects anomalies. Layers must complement each other and avoid relying solely on an unverified `tenantId`.

### 8.6. Design Fail-Secure Error States

When the policy service fails, do not bypass authorization; when file scanning fails, do not treat the file as approved; when the private store fails, do not fall back to a public bucket; when the tenant cannot be determined, do not default to a global tenant.

A fallback path can inadvertently expand the attack surface without adding a single endpoint. Treat **degraded states** as part of security design.

## 9. Case Study: Reducing the Attack Surface for Submission and Grading

### 9.1. Initial Design

A team proposes:

- Any logged-in user can call `POST /submissions/upload` with a self-chosen `courseId`.
- The API accepts many file types with no size limit and passes them directly to the worker's parser.
- The worker shares the same admin DB account as the API.
- Partner webhook results are trusted based solely on the partner name in the payload.
- Result files sit in a public-read bucket for "easy sharing."
- The `/debug/jobs` endpoint is left public for investigations.

This design exhibits multiple attack surface issues: unconstrained public entry points, untrusted complex data processing, broad service permissions, unverified webhooks, public data storage, and a debug interface.

### 9.2. Redesign

```mermaid
flowchart LR
    U["Student / instructor"] --> G["API with authentication and class-level authorization"]
    P["Grading partner"] --> WH["Webhook: verify source, job, and state"]
    WH --> V["Result validation service"]
    G -->|"Constrained and quarantined file"| QUAR[("Unapproved file quarantine")]
    QUAR --> S["Narrowly privileged processing worker"]
    S -->|"Valid data only"| DB[("Tenant-partitioned data")]
    S --> RES[("Private file store")]
    G -->|"Authorized download path"| RES
    OPS["Authorized operations"] --> MGMT["Dedicated management channel"]
```

### 9.3. Mapping Risk → Decision → Verification

| Risk | Surface Reduction Decision | Required Evidence |
| --- | --- | --- |
| Student submits to an unenrolled class | Check `submitAssignment` permission on specific class and assignment at API | Sending another class's `courseId` is rejected; no submission created |
| Untrusted files enter a powerful processor | Support only required file types; cap size; quarantine; split parser privileges | Test wrong file type, oversized file, pending-scan state, and worker privileges |
| Forged or stale webhook alters grades | Verify message source; bind to job; anti-replay; check state before update | Test bad signature, non-existent job, duplicate/stale events; grades unchanged |
| Compromised worker reads or modifies broad data | Dedicated identity, narrow DB privileges, scoped by tenant and job | Verify worker attempts to edit out-of-scope grades or read other tenants are blocked |
| File download path shared publicly | Private bucket; authorization check at download API or scoped/timed signed URL if approved | Unauthorized users cannot download; test expired URL and revocation policy |
| Debug endpoint accidentally exposed | Do not deploy public debug route; use isolated admin channel | Verify routes, ports, and production configuration |

**Regarding signed URLs:** A valid signed URL can be used by anyone holding it, depending on the storage mechanism. Thus, if business requirements demand immediate permission revocation, design an appropriate download mechanism; shortening URL lifetime only bounds the exposure window and does not guarantee instant revocation.

### 9.4. Consequence Analysis When One Component Is Compromised

Suppose the file-processing worker is exploited via uploaded content. In the initial design, the worker uses an admin identity and can affect platform-wide data. In the new design, the worker cannot modify grades, lacks IAM management permissions, and accesses only the data sources needed for the job.

This exemplifies **blast radius reduction**: it may not prevent every parser bug, but it shrinks the permissions and connections an unauthorized actor can leverage post-compromise.

## 10. Example of Enforcing Design Intent at the API

A class-scoped endpoint must verify **caller, action, resource, and tenant**. Below is TypeScript pseudocode illustrating control placement:

```ts
app.post("/api/courses/:courseId/submissions", requireLogin, async (req, res) => {
  const actor = req.authenticatedPrincipal;
  const course = await courses.findWithinTenant(
    req.params.courseId,
    actor.tenantId
  );

  if (!course) return res.sendStatus(404);

  const decision = await policy.evaluate({
    subject: actor.id,
    action: "submitAssignment",
    resource: course,
    context: { tenantId: actor.tenantId }
  });

  if (decision === "DENY") return res.sendStatus(403);
  if (decision !== "ALLOW") return res.sendStatus(503);

  const intake = await uploads.acceptToQuarantine({
    principalId: actor.id,
    tenantId: actor.tenantId,
    courseId: course.id,
    file: req.file
  });

  return res.status(202).json({ submissionId: intake.id });
});
```

This is **not production-ready code**: the example omits details such as verifying permission on the specific assignment, enforcing file size/content limits prior to intake, deduplication, resource controls, and secure file storage mechanisms. In practice, input limit checks must be enforced early at appropriate boundaries, including the gateway and multipart handler layers.

The key takeaway is **never use a client-supplied `courseId` as proof of authorization**. The system must resolve the resource within the authenticated tenant scope and make an allow decision before creating any sensitive side effect. Downstream processing workers must be constrained accordingly.

### Preventing Surface Bloat When Adding Features

If a "bulk submit" or "submit on behalf of student" feature is added later, do not simply allow reusing the API with a client-sent `isAdmin=true` flag. Treat it as a **new capability**: who needs it, which permissions apply, what scope, which boundaries change, and what negative tests must be added.

## 11. Measuring and Verifying Surface Reduction

Several indicators can be tracked:

| Indicator | Proper Usage | Interpretation Limits |
| --- | --- | --- |
| Number of Internet-reachable endpoints/ports | Compare before/after design, spot redundant features | Does not reflect sensitivity or privilege of each point |
| Number of public admin interfaces | Confirm admin paths are separated and restricted | A single interface can still be very risky |
| Number of workloads using broad/wildcard privileges | Track progress in narrowing service permissions | A narrow policy on paper may not match effective permissions |
| Number of paths to sensitive data | Audit APIs, exports, buckets, caches, and integrations | Must identify all paths, including indirect ones |
| Percentage of entry points with owners and policies | Supports lifecycle management and reviews | Having a policy does not prove enforcement |
| Number of unneeded released components | Detect legacy endpoints, debug ports, unused accounts | Removal decisions require checking dependencies |
| Number of verified failure paths | Measure control over fallbacks and dependency failures | Tests require realistic scope, fixtures, and outcomes |

Do not game metrics by deleting routes while consolidating every operation into one super-powered admin API. **Evaluating surface reduction quality must tie to assets, reachability, privileges, and consequences.**

### Verification at Three Stages

1. **Pre-deployment:** Review data diagrams, entry point inventories, permission matrices, intended configuration, and threat scenarios.
2. **In CI/CD:** Automate checks for manifests, open ports, IAM policies, debug endpoints, release artifacts, dependencies, and rules.
3. **Post-deployment:** Verify **actual** entry points and permissions using authorized and unauthorized identities; compare live configuration against approved architecture.

A config file stating "private" is insufficient if the live bucket still allows public reads. An undocumented endpoint accessible in production remains an attack surface to manage.

## 12. Testing Failure Cases and Overlooked Paths

| Test Case | Behavior to Prove |
| --- | --- |
| Direct call to an endpoint absent from the UI | Does not bypass authentication/authorization |
| Tenant A account tries a real ID from Tenant B | Cannot read/modify Tenant B data |
| Unauthorized user tries report download URL | Receives no sensitive content or info |
| Submit invalid file format or oversized file | Rejected or quarantined per policy; not passed to privileged processing |
| Forged webhook, bad signature, or replayed event | Does not alter state outside business rules |
| Worker attempts grade modification or IAM change | Denied by actual privileges, not just application logic |
| Policy service timeout | Performs no sensitive operation when permission decision is missing |
| Private store failure | Does not fall back to public path or unguarded bucket |
| Runtime starts with debug/inspector enabled | Deployment policy blocks or avoids exposing control points |
| New config opens ingress/port | Release checks detect changes outside the approved inventory |

**Also verify side effects.** An API returning `403` after already creating a job or file is a failure. Check databases, queues, file stores, and emitted events after a request is denied.

Testing must occur in authorized environments on permitted data, preferring synthetic fixtures and isolation to avoid impacting real users.

## 13. Documenting Surface Reduction Decisions in Architecture Docs

A decision record should capture:

```text
Decision ID: ASR-01
Feature: Generate and download grade reports.
Assets: Student data and per-tenant reports.

Initial Surface:
- Export route callable from the Internet using courseId.
- Worker uses DB account with permissions to update all grades.
- Report store readable directly via public URL.

Risks:
- Cross-class/cross-tenant access; data exposure via bucket;
  broad impact if worker is compromised.

Decision:
- API enforces class/tenant authorization; all download paths are controlled.
- Worker has read-only access to required scope, no grade-modification rights.
- Report store is private; no admin paths exposed to the Internet.

Trade-offs:
- Adds authorization checks and requires managing separate identities.
- Download path through API may increase system load; requires performance design.

Verification:
- Test unauthorized and cross-tenant users.
- Test worker's actual DB/IAM permissions.
- Test unauthenticated bucket access paths.
- Audit ports, routes, and permissions post-deployment.

Residual risk:
- Valid accounts can still be compromised or share reports.
- Mitigations: export limits, monitoring, and revocation.
Owner/review trigger:
- Backend + Platform; re-review when adding report types or integrations.
```

For each change, record **the removed or narrowed path** and **evidence that the new condition holds**. This helps reviewers understand why an API requires resource-level authorization, why a port cannot be public, and why worker privileges are constrained.

## 14. Common Misconceptions

**"Just putting the system behind a VPN eliminates the attack surface."** A VPN restricts who can connect, but internal APIs and privileges can still be abused by compromised identities or faulty internal components. Protection is needed at component boundaries.

**"Hiding an API in the frontend closes the access path."** Users can send HTTP requests directly; hiding buttons only improves UI and does not enforce authorization.

**"Fewer endpoints is always safer."** One generic endpoint with full administrative rights can be far more dangerous than multiple narrowly scoped, separated, well-controlled endpoints.

**"A firewall and WAF are enough."** Perimeter layers can reduce certain attack paths, but they do not replace resource-level authorization checks, data protection, or constraining worker capabilities.

**"External libraries always increase risk so we should write everything ourselves."** Dependencies must be inventoried, updated, and least-privileged; reimplementing complex mechanisms without expertise can introduce even more weaknesses.

**"Internal features don't need review."** Admin interfaces, background jobs, debug consoles, and IAM often hold high privileges. The internal surface must be evaluated by impact if a subsystem is compromised.

**"We deleted the old API, so the path is gone."** Routes may linger in earlier versions, caches, gateways, old containers, or parallel environments. Verify actual entry points after deployment.

## 15. Hands-On Exercise: Reviewing a New Feature

**Prompt:** A learning platform wants to let instructors download all class submissions as a ZIP file. The team proposes:

1. A single `GET /api/export?courseId=...` API shared by students and instructors.
2. The API creates a job and a worker uses a DB account with admin rights across all tenants.
3. The ZIP file is placed in a public bucket to reduce API load.
4. The worker's debug port will be opened temporarily on production ingress.
5. For easy integration, the grading partner's webhook can send a URL telling the worker to fetch a file itself.

**Tasks:**

- List at least five points/capabilities creating attack surface and the assets that could be affected.
- Mark trust boundaries for the ZIP export request, external URL, worker, and file store.
- Identify what can be removed, what requires privilege reduction, and what needs additional control layers.
- Write three security invariants and six test cases for the chosen changes.
- Record one residual risk remaining after attack surface reduction.

### Suggested Solution

**Attack points:** The export API, `courseId` parameter, worker admin account, public bucket, debug port, and the URL passed to the worker. Each point has distinct input types and impact privileges. Partner-supplied URLs must be treated as **untrusted data**, not free instructions for the worker to access internal networks or out-of-scope resources.

**Decisions:** Allow only authorized instructors for the class to export ZIPs; derive tenant from the authenticated identity; constrain worker permissions, job size, and queried data; keep ZIPs private and download via an authorized path; never expose the debug port publicly; if URL fetching is truly required, restrict allowed destinations and handling against unintended access risks.

**Invariants:** (1) No exporting/downloading submissions outside the authorized class and tenant; (2) worker holds no admin privileges or out-of-scope data-modification rights; (3) submission data is never made public during job creation or upon error.

**Tests:** Student calling export API is denied; instructor swapping `courseId` across classes is blocked; Tenant A user cannot export Tenant B class; worker cannot modify data using actual DB permissions; ZIP URL is inaccessible without authorization; debug port is unreachable from public paths. Additional tests can cover input URLs targeting disallowed destinations, oversized jobs, and authorization check failures.

**Residual risk:** An authorized instructor can still share the ZIP after downloading. Export policies, retention limits, and appropriate monitoring are required; surface reduction does not eliminate all abuse by authorized users.

## 16. Attack Surface Review Checklist

- [ ] Assets, features, and legitimate actors have been identified?
- [ ] Is there a complete inventory of APIs, ports, webhooks, queues, file stores, IAM, operational tools, and integrations?
- [ ] Are trust boundaries and sensitive data flows clearly shown on diagrams?
- [ ] Have public, internal, and administrative access points been distinguished?
- [ ] Does every entry point have a clear owner and business justification?
- [ ] Have unnecessary legacy endpoints, debug ports, or integrations been removed?
- [ ] Are actions and permissions scoped by principal, resource, tenant, environment, and time?
- [ ] Are data types, file formats, sizes, job counts, and processing scopes constrained to requirements?
- [ ] Do export paths, download URLs, replicas, caches, and file stores have corresponding controls?
- [ ] Are background and third-party services verified and privilege-bounded at each boundary?
- [ ] Could fallbacks and dependency failures open permissions or expose data?
- [ ] Are there denial tests, tests against real service privileges, and side-effect checks?
- [ ] Have live routes, ports, configs, and permissions been verified post-deployment?
- [ ] Does every feature addition or access expansion trigger a re-review?
- [ ] Are trade-offs, evidence, and residual risks documented in architectural decisions?

## 17. Key Takeaways

**Attack surface in design** is the set of interaction paths, entry points, reachability, and privileges that can be abused to impact system assets. Reducing the attack surface begins with **accurate inventory**, **identifying trust boundaries**, and **eliminating or narrowing what is unnecessary**. Points that must exist must be protected with least privilege, secure defaults, consistent authorization checks, defense in depth, and fail-secure error handling. Every decision must be backed by verification evidence across architecture, deployment configuration, and actual access paths.
