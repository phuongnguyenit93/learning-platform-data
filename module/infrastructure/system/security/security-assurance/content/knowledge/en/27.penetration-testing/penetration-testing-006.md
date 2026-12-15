# Rules of Engagement

An enterprise operates a multi-tenant document-management SaaS platform consisting of an API, export-processing worker, object storage, and an identity system. The company hires a penetration testing team to evaluate cross-tenant unauthorized access. The testing team receives `app.example.test` and a test account, then discovers that the document export flow links to an external storage service. If the team acts solely on the intuition "we were hired, so let's test it," they could cross into unauthorized vendor infrastructure, generate request volumes impacting other customers, or inadvertently pull real data.

In that situation, the first question is not "which tool scans fastest?", but: **Who authorized testing? Which assets may be touched, during what timeframe, with what techniques, and under what limits? If real data is discovered or service disruption occurs, what must be done?**

These questions are answered by **Rules of Engagement (ROE)** — *the operational rules of participation and governance for an authorized security test*. The ROE is a verifiable agreement among the asset owner, testing sponsor, testing team, operations team, and relevant stakeholders covering **objectives, scope, authority, impact limits, schedule, communications, incident handling, data, and evidence**.

In the **SECURITY_SECURITY_ASSURANCE** module, the ROE is not mere paperwork. It is a **control ensuring the validity and trustworthiness of the security assessment**: testing must occur within authorized bounds, under risk limits, with reproducible evidence, and with a finding remediation workflow. A pentest result carries weight for security assurance only when assessors can explain **what was tested, why they were authorized to test it, how it was tested, what the outcomes were, and what was unauthorized or unverified**.

## 1. What Is an ROE and Why Is It Indispensable?

An ROE is the rulebook agreed upon **before** the testing team begins active interactions with the system. It establishes safety limits and decision authority so neither testers nor asset owners misinterpret "security assessment" as "permission to do anything."

A good ROE answers at minimum:

1. Who is the **authorized entity** granting permission, and who is authorized to test?
2. Which **assets, addresses, APIs, applications, environments, and accounts** are in scope?
3. Which assets, third parties, data, or techniques **must not be touched**?
4. Which **types of activities** are permitted: observation, discovery, controlled checks, impact validation?
5. What **load limits, intrusion depth, schedules, and maintenance windows** apply?
6. How are **test accounts, fixtures, tokens, and test data** used?
7. Who receives alerts, progress updates, and critical-finding notifications?
8. When an incident occurs, sensitive data surfaces, or scope is ambiguous, who has authority to **halt** testing?
9. How are data, requests/responses, screenshots, and logs **collected, protected, retained, and deleted**?
10. How is a finding reported, triaged, remediated, and **retested**?

The ROE must be **concrete and enforceable**. Saying "test ethically and avoid impacting the system" is good guidance, yet insufficient when a scanner causes a request spike, discovers a new subdomain, or hits a document containing real customer data.

### 1.1. The ROE Protects Both Sides and the System Itself

For asset owners, the ROE reduces risk of outages, data leaks, and unintended side effects. For the pentest team, it clarifies authority, reporting paths, and escalation channels when surprises arise. For security assurance, it ensures evidence has **verifiable context and boundaries**.

An ROE cannot guarantee zero bugs or incidents during a test. However, it compels the organization to **identify, govern, and respond to foreseeable risks upfront**.

### 1.2. Foundational Principles

- **Authorization first:** explicit permission before testing.
- **Scope is explicit:** test only authorized assets and permitted behaviors.
- **Least impact:** verify sufficient basis with the lowest impact suited to the objective.
- **No silent expansion:** discovering new assets or attack paths does not automatically expand authority.
- **Stop and escalate:** halt when encountering risk, incidents, or unclear boundaries.
- **Data minimization:** never harvest additional sensitive data solely to prove impact.
- **Traceability:** retain evidence of decisions, methods, scope, and outcomes.
- **Accountability:** designate authorities for approvals, changes, and risk acceptance.

## 2. Distinguishing ROE from SOW, Scope, and Authorization Letters

Many pentest engagements involve related documents, none of which automatically substitute for another.

| Document | Question Answered | Role |
|---|---|---|
| **Statement of Work (SOW)** | What are the tasks, deliverables, deadlines, resources, liabilities, and commercial terms? | Service delivery management |
| **Written authorization / permission to test** | Which party holds authority, and who is permitted to run what tests on which assets? | Explicit legal/operational authority |
| **Scope inventory** | Which assets/paths/environments are in and out of bounds? | Bounds of target objects |
| **Rules of engagement (ROE)** | How may interaction occur, under what limits, and how are situations handled? | Operational guidance and risk control |
| **Test plan / methodology** | Which risk scenarios and controls are tested, at what technical depth? | Translates objectives into concrete work |
| **NDA / data handling agreement** | How are obtained info and data protected, used, and retained? | Information security governance |
| **Finding report** | Which findings are substantiated, what is their impact, and how to fix/verify? | Assessment output |
| **Assurance case** | Which security claims do test results support, and within what bounds? | Structured argument and evidence |

Documents may be combined into a single package, yet **the substance of every component must remain intact**. An SOW stating "web application penetration test" does not necessarily authorize probing cloud infrastructure, brute-forcing accounts, sending phishing emails, or scanning vendor systems.

**Granting authority must be verified**, not assumed simply because someone holds a corporate email address. A project contact may lack authority to permit testing on all IPs, joint-venture assets, or vendor services. Legal, contractual, or cloud-provider constraints must be verified in real context; an ROE does not replace legal counsel.

### 2.1. Never Infer Authority from a Domain Name Alone

A domain name may resolve to a CDN, WAF, load balancer, managed SaaS service, or infrastructure shared with other customers. Domain ownership does not automatically confer authority to test every underlying layer.

Examples:

- `app.example.test` is operated by the organization, yet email login redirects to an external identity provider;
- a DNS record points to a vendor-owned CDN;
- an app page loads widgets or sends webhooks to a third-party service;
- IP addresses behind a cloud service may rotate dynamically;
- a multi-tenant app shares a host where other customers' data is out of scope.

The safe approach is to **clarify permissions and limits per layer**, never expanding automatically upon encountering redirects or new links.

## 3. ROE Begins with Objectives and Threat Model

An ROE should not merely list URLs and scan hours. It must tie **security assessment objectives** to permitted impact levels.

### 3.1. Sample Objectives

Suppose a project aims to verify:

- `OBJ-AUTH-01`: users access only authorized data;
- `OBJ-DATA-02`: sensitive data does not leak via APIs, logs, or exports;
- `OBJ-SESSION-03`: sessions/tokens behave according to policy;
- `OBJ-AVAIL-04`: security testing does not disrupt critical services;
- `OBJ-ASSURE-05`: findings and remediation carry version- and environment-bound evidence.

From these, the ROE may authorize cross-permission API requests across **two test tenants** using synthetic data, while forbidding reading real customer documents or running resource-exhaustion stress tests.

### 3.2. Defining the Assessment Type

| Assessment Type | Information Held by Tester | What the ROE Must Clarify |
|---|---|---|
| **Black-box** | Minimal or no internal info beyond scope | Permitted discovery sources, limits, asset verification |
| **Gray-box** | Accounts, partial architecture/API specs/test fixtures | Privileges of each identity, test-only data restrictions |
| **White-box** | Source code, architecture, or deep observability access | Code/secrets access, separating testing from review, confidentiality |
| **Assumed-breach exercise** | Simulates an in-scope foothold/identity | Starting point, lateral movement boundaries, synthetic data, stop conditions |
| **Red-team style exercise** | Multi-step paths plus detection/response testing | Approved stealth level, deconfliction, explicit objectives and bounds |

All are forms of pentesting, yet **permitted depth and expected evidence differ**. Never unilaterally turn a standard web API pentest into a red-team exercise just because testers spot an alternate attack path.

## 4. Written Authorization: A Mandatory Prerequisite

Before beginning any active interaction, the testing team must confirm valid written approval covering the exact scope and signed by an authorized signatory.

### 4.1. Information That Should Be Included

1. Name of the owning organization or legal representative for the assets.
2. Identity of the testing team or legal entity, individual members, and roles.
3. Approved purpose, test type, and impact level.
4. Inventory of in-scope assets or reference to a versioned appendix.
5. Start/end timestamps, timezone, and extension rules.
6. Permitted actions, constraints, and prohibited activities.
7. Points of contact, emergency stop, and notification channels.
8. Data, evidence, confidentiality, and retention rules.
9. Scope amendment, exception handling, and re-approval procedures.
10. Approval date, approver identity, and validity verification method.

**Without explicit authorization, do not conduct active tests.** This applies equally when "a friend on the team agreed over chat" without authority over the affected systems/partners.

### 4.2. Can Testing Start with Just an Email?

An email may form part of an approval record if organizational policy recognizes it and the sender holds authority. However, never assume every email grants blanket permission. If limits are ambiguous, **postpone that activity and obtain confirmation via proper channels**—never test first and seek forgiveness later.

### 4.3. Authority Over Third-Party Assets

CDNs, identity providers, payment gateways, vendor APIs, cloud managed services, or customer-owned tenants may require **separate consent** or adherence to applicable terms of service. The ROE should specify:

- Which party is responsible for each component;
- Whether written permission exists for testers to interact directly;
- Which tests are restricted to the organization-controlled **integration boundary**;
- Which parts must be replaced by mocks/sandboxes;
- Contact or escalation procedures if third-party risk surfaces.

## 5. Defining Scope with Verifiable Identifiers

A good scope is never "the whole XYZ system." Distinguish **in-scope**, **out-of-scope**, **conditionally in-scope**, and **unknown**.

### 5.1. Illustrative Scope Inventory Table

| Asset ID | Target | Environment | Testing Rights | Limits |
|---|---|---|---|---|
| `PT-API-01` | `https://staging.example.test/api/*` | Staging | API authentication/authorization tests | Test identities and fixtures only |
| `PT-WEB-02` | `https://staging.example.test/app/*` | Staging | Web application workflow tests | No stress testing |
| `PT-WORKER-03` | Export worker indirectly via test API | Staging | Observe test-created jobs and outputs | No OS access to worker hosts |
| `PT-IDP-04` | Project's sandbox identity tenant | Sandbox | Test login/roles with fixtures only | Do not test vendor IdP platform |
| `PT-STORE-05` | Project test bucket | Staging | Test-created objects only | Do not list all objects |
| `PT-PROD-06` | Production SaaS | Production | Out of scope for active testing | Observation only if authorized in writing |
| `PT-VENDOR-07` | Third-party OCR API | External | Out of scope | Use mocks or authorized sandbox |

All addresses, IDs, and systems above are **hypothetical for instruction**, pointing to no real testing target. Each entry needs an owner and verification date in live projects.

### 5.2. Scope Differs Across DNS, IP, URL, and API

- **Domain:** authorizing a domain does not cover every subdomain.
- **Hostname:** may resolve to shifting IPs or environments over time.
- **IP range:** may include shared hosts or external services needing ownership checks.
- **URL path:** may constrain specific APIs even under one hostname.
- **HTTP method:** `GET`, `POST`, `DELETE` carry different side-effect risks.
- **API operation:** GraphQL multiplexes numerous operations at one URL.
- **Cloud account/project:** encompasses diverse resources requiring itemized lists and permissions.
- **Kubernetes namespace:** does not grant cluster-wide testing permission.
- **Tenant:** shared service hosting other customers' accounts/data remains out of scope.

**Key point:** DNS or deployment topology can shift between ROE sign-off and test day. Establish **scope verification** close to execution time and rules for handling targets that drift onto unapproved assets.

### 5.3. Unknown Does Not Mean In-Scope

If a crawler discovers a new `admin.example.test`, the tester may log the name/URL at metadata level if permitted, yet must never auto-scan it without confirming permission. Likewise, an OAuth redirect to an identity provider grants no permission to test that endpoint.

## 6. Permitted, Restricted, and Prohibited Activities

An ROE should include a **technique matrix** stratified by impact rather than stating "comprehensive pentest."

| Activity | Illustrative Status | Conditions / Limits |
|---|---|---|
| Viewing HTTP responses and header configs | Permitted on approved targets | Within host/path/time window |
| Testing logins with test accounts | Permitted | Provisioned credentials; avoid lockouts |
| Cross-tenant access checks on test tenants | Conditionally permitted | Only objects with clear test ownership |
| Collecting API inventory from provided OpenAPI | Permitted | Never expand into third-party endpoints |
| Limited active scanning | Conditionally permitted | Rate-capped; exclude side-effect endpoints |
| Testing async export workflows | Conditionally permitted | Sandbox queue/storage with cleanup |
| Password brute-forcing or credential stuffing | Prohibited in sample ROE | Requires separate authorization and lockout controls |
| DoS, stress, resource exhaustion | Prohibited | Only under dedicated plan/authorization |
| Social engineering, employee phishing | Prohibited | Outside web/API pentest scope |
| Accessing/modifying real customer data | Prohibited | Halt and report if encountered accidentally |
| Lateral movement to other hosts or cloud accounts | Prohibited | Requires expanded scope and authority |
| Persistence, creating admin accounts, planting backdoors | Prohibited | Unnecessary to prove objectives |
| Dumping entire databases or exfiltrating real data | Prohibited | Use synthetic data and minimal proof |
| Testing out-of-scope devices/vendors | Prohibited | Requires corresponding approval |
| Installing agents or altering production configs | Prohibited in sample ROE | Only in a separate approved engagement |

This table illustrates a **conservative** ROE, not a universal contract template. An exercise may authorize different activities provided proper scope, risk controls, recovery plans, and approvals exist beforehand.

### 6.1. Why "Non-Destructive" Needs Detailed Definition

Seemingly simple actions can cause side effects:

- A `POST` request may dispatch real emails;
- a `GET` endpoint may write massive logs or trigger heavy computation;
- an export job may generate long-TTL shared files;
- locking out a test account may impact shared identity systems;
- request retries may create duplicate records;
- admin APIs may mutate ACLs or access policies;
- multi-threaded scanners may overload queues.

Therefore, the ROE should classify **state-changing endpoints/operations** and define safe testing methods, rather than only restricting "dangerous" HTTP verbs.

## 7. Scheduling Time Windows, Rate Limits, and Operational Safeguards

An engagement requires **explicit start/end timestamps**, timezone, and activity boundaries per phase.

### 7.1. Sample Schedule in UTC

| Phase | Illustrative Window | Permitted |
|---|---|---|
| Preparation | Day 1, 08:00–10:00 UTC | Verify accounts, scope details, confirm contacts |
| Light discovery | Day 1, 10:00–12:00 UTC | Approved targets and techniques only |
| Authenticated workflow tests | Day 1, 13:00–16:00 UTC | Test accounts and fixtures |
| Bounded active checks | Day 2, 08:00–11:00 UTC | Only after health check and SOC acknowledgment |
| Approved retest | Within separate approved window | Specific findings and assets only |

Hours above are **illustrative**. Real projects specify exact dates, timezones, holidays, and blackout periods. If the window closes mid-test, stop or extend through formal change control—never treat "almost finished" as permission to continue.

### 7.2. Defining Rate Limits as a Control

Instead of "scan moderately," the ROE should record measurable limits, such as:

- Average request rate and maximum burst;
- thread/concurrency count;
- request/payload/file size caps;
- timeouts and retry policies;
- failed login limit before halting;
- cap on jobs/records creating side effects;
- cooldown intervals between test batches;
- throttle-down or pause triggers when health metrics degrade.

**No single safe number fits all systems.** Limits must reflect architecture, capacity verified by the system owner, and test type. "5 requests/second" may be safe for a lightweight read endpoint yet overwhelm a heavy export-job endpoint.

### 7.3. Required Monitoring Conditions

Depending on the service, monitor latency, error rates, request queues, CPU/memory, worker backlogs, database connections, service health, account lockouts, and security alerts. Someone with authority must watch and act when metrics cross stop thresholds.

## 8. Test Accounts, Identities, Secrets, and Test Data

**Account privileges** must align with test scope; issuing an admin token does not entitle testers to inspect arbitrary data.

### 8.1. Account Provisioning Principles

- Test accounts carry dedicated names/owners and engagement-specific permissions.
- Favor least privilege, adding only roles needed for test cases.
- Provide test identities across multiple roles or tenants when testing authorization.
- Enforce expiration dates, revocation procedures, and credential rotation.
- Never place tokens/passwords in public tickets, committed scripts, or reports.
- When using service accounts, document backend permissions and data scope.
- Avoid personal accounts or excess production privileges.

### 8.2. Two Tenants for Authorization Testing

Sample dataset:

- `tenant-a-test`, `user-a`, `doc-a` owned by A;
- `tenant-b-test`, `user-b`, `doc-b` owned by B;
- synthetic data markers like `fixture-document-a` for verification;
- engagement-specific cleanup and logging.

In BOLA/IDOR testing, if `doc-a` does not exist, a `404` returned to User B **does not prove proper authorization**. A positive control is required: User A can read `doc-a`, while User B is denied per policy with zero metadata or payload leaks.

### 8.3. Never Spin Up New Tenants or Data Without Agreement

Even "synthetic" records can consume storage, trigger jobs, send emails, or fire webhooks. The ROE must define who supplies test data, who may create more, and who handles cleanup. If fixtures are missing, request scope additions—never borrow real customer data for convenience.

## 9. Communication, Deconfliction, and SOC Coordination

When pentests generate anomalous requests, SOC, WAF, or IDS systems may raise alerts. The ROE must specify **whether defenders are notified beforehand**, who knows the details, and how tests are distinguished from real incidents.

### 9.1. Notification Models

| Model | Operation | Key Considerations |
|---|---|---|
| **Fully announced** | SOC/operations know timing and test source signatures | Optimizes safety coordination; tests less for surprise detection |
| **Partially announced** | A deconfliction contact knows; some defenders lack full details | Requires emergency stop channel and false-escalation controls |
| **Blind exercise** | Notice restricted per approved exercise objectives | Higher operational risk; requires dedicated coordination and approval |

Never unilaterally run a "stealth" test just to evaluate SOC. For typical **web/API penetration tests**, transparent coordination minimizes unintended disruptions.

### 9.2. Minimum Contact Details

- Primary contact for the asset owner;
- operational safety / on-call owner;
- SOC / incident response contact;
- testing team lead;
- risk owner and scope-change approver;
- primary and backup communication channels;
- priority levels and expected response times;
- confidentiality requirements for exchanged messages.

### 9.3. Controlled Use of Test Source Indicators

Some ROEs record tester IPs or identifying user agents to aid deconfliction, yet avoid **unbounded allowlisting** or disabling all security monitoring. Any WAF/IDS exception must record expiry, targets, impact on test validity, and post-engagement restoration.

### 9.4. Test Traffic and Real Incidents Can Overlap

If SOC sees suspicious intrusion signs potentially unrelated to testers, never assume "it's probably the pentest." Verify sources, timestamps, and indicators under incident response procedures. Real malicious activity can coincide with testing windows.

## 10. Stop Conditions and Emergency Kill Switch

The ROE must specify **immediate stop triggers** and **who holds authority to halt**, even mid-test.

### 10.1. Common Stop Triggers

- Service shows availability degradation, abnormal error spikes, or latency breaching approved limits.
- Testing locks accounts/identities, backs up queues uncontrollably, or exhausts resources.
- Requests risk impacting real data or out-of-scope third parties.
- Testers inadvertently see PII, secrets, financial records, or non-fixture customer data.
- Signs of an active incident, compromise, or suspicious activity indistinguishable from tests.
- Scanner auto-redirects to an unverified host/IP or wrong environment.
- Tool malfunction fires requests past limits or runs misconfigured.
- System owner, SOC/on-call, or emergency approver orders a pause.
- Window expires or authorization is revoked.

### 10.2. Emergency Stop Procedure

```mermaid
flowchart TD
    A["Test running within scope"] --> B{"Stop condition triggered?"}
    B -->|"No"| C["Continue within limits + monitoring"]
    B -->|"Yes"| D["Halt requests / jobs in a controlled manner"]
    D --> E["Preserve minimal evidence; do not expand test"]
    E --> F["Notify lead + owner/SOC via emergency channel"]
    F --> G["Triage: test impact, incident, or scope gap"]
    G --> H{"Resumption approved?"}
    H -->|"No"| I["Stay halted; containment/incident response"]
    H -->|"Yes, scope confirmed"| J["Update ROE / limits / evidence"]
    J --> C
```

Simply clicking "pause scan" in a dashboard is insufficient if tests spawned async jobs still executing or background workers keep firing. Confirm **the stop genuinely took effect**, including test-spawned background tasks within control.

### 10.3. Who Can Call STOP?

The ROE should empower at least the pentest lead and operational/on-call owners to stop activities immediately upon risk—never forcing them to convene a committee while systems fail. **Resuming** post-stop typically requires an authorized party confirming root cause and safe conditions.

## 11. Handling Accidental Exposure of Sensitive Data

Sometimes a single authorized in-scope request returns unauthorized live data. This may be a critical finding, yet **is never justification to pull more real data to "prove severity."**

### 11.1. Minimization Principles

1. Stop browsing or fetching non-fixture records immediately.
2. Log timestamp, request ID, endpoint, and minimal authorized context.
3. Do not open additional records, bulk-download objects, or probe other tenants.
4. Protect inadvertently exposed evidence, limit copies, and restrict access.
5. Notify via the agreed urgent-finding or incident channel.
6. Follow data-owner instructions on redacting, storing, or deleting captured data.
7. If further proof is needed, redesign tests using authorized test accounts and synthetic data.

### 11.2. Evidence Need Not Contain Full Live Data

An authorization flaw can be proven via:
- Request/response metadata;
- HTTP status and one synthetic field from a test fixture;
- correlation ID/timestamp;
- redacted principal/role details;
- data-owner confirmation within appropriate scope.

When live sensitive data must be retained for an approved investigation, the ROE must enforce **encryption, access controls, chain of custody, retention, and deletion**. Never paste customer screenshots into general chat channels or unmanaged files.

## 12. Security and Governance of Pentest Evidence

The ROE should mandate collecting evidence **sufficient for re-verification without over-collection**.

### 12.1. Evidence Attributes

| Attribute | Meaning in Pentesting |
|---|---|
| **Authorized** | Collected using permitted methods on in-scope assets |
| **Relevant** | Directly supports a finding, requirement, or assurance claim |
| **Traceable** | Includes timestamp, target, test ID, version, identity, and method |
| **Minimized** | Free of unnecessary data or secrets |
| **Protected** | Stored securely with restricted access and transit |
| **Integrity-preserved** | Protected against unauthorized tampering; hashed where suitable |
| **Reproducible where safe** | Steps/conditions allow re-verification without creating new risk |
| **Retained/deleted by policy** | Governed by agreed retention, handover, and destruction rules |

### 12.2. Common Evidence Types

- Approved ROE/authorization versions;
- scope inventories and target snapshots;
- test plans, test IDs, authorized techniques;
- tool provenance and versions, scan configurations;
- redacted requests/responses, timestamps, and correlation IDs;
- sanitized logs from apps, proxies, or SOC;
- test account/fixture metadata without exposing credentials;
- finding registers, triage, impact, and priority;
- stop events, scope changes, exceptions, and approvals;
- final/retest reports and remediation verification;
- artifact digests/config versions for versioned targets.

### 12.3. Does Chain of Custody Apply?

Not every pentest needs forensic-grade legal custody procedures. However, if evidence may support incident response, audits, or disputes, record **who created it, who accessed it, whether anything changed, and where the original resides**. The ROE may require file hashes, handover logs, and audited repositories.

### 12.4. Engagement Closure Procedure

Upon completion, ensure:
- test accounts, tokens, and temporary access are revoked or disabled;
- scanners, agents, and test-spawned jobs are halted;
- fixtures/outputs are deleted or handed over per plan;
- temporary WAF/network exceptions are reverted;
- evidence storage/handover and deletion follow retention rules;
- unretested findings and report limitations are documented;
- zero lingering temporary testing privileges remain.

## 13. Interaction with SOC, Incident Response, and Responsible Disclosure

The ROE must distinguish **routine pentest findings** from **indicators of an active incident**.

### 13.1. Upon Discovering a Critical Finding

For instance, an authorized two-tenant API test shows User B receiving synthetic data belonging to A. If potential impact is high, do not wait for Friday's final report:

1. Stop expanding proof beyond the fixture.
2. Capture minimal evidence and verify there was no test-data mix-up.
3. Notify the urgent contact per ROE.
4. Provide observed preconditions and impact without exaggerating into a live breach.
5. Suggest containment or investigation as appropriate for the owner to decide.
6. Retain separate retest authorization once a fix is ready and scoped.

### 13.2. If Signs of Real Compromise Appear

If anomalous logs, non-fixture data, or suspicious accounts appear, **never act as self-appointed incident responder or investigate out of scope**. Trigger the SOC/IR channel and preserve minimal info; the incident team decides next steps.

### 13.3. Vulnerability Disclosure Rules

The ROE should define **report recipients, disclosure timing, sharing scope, and handling of public disclosures**. Testers must never publish exploit details or data externally without permission. Any regulatory or customer notification obligations are coordinated by asset owners and legal/authorized teams.

## 14. Scope Creep, Unexpected Discovery, and ROE Amendments

During testing, new paths frequently surface: new subdomains, legacy APIs, cloud endpoints, or admin consoles. Discovery is **input for requesting evaluation**, never a license for self-authorized scope expansion.

### 14.1. Change Request Process

1. Log the new asset/path, rationale, and tie to initial objectives.
2. Verify owner, provider, environment, data class, and authority.
3. Assess risk of adding it to the engagement.
4. Propose techniques, timeframe, limits, and stop plan.
5. Obtain approval from the proper authority, plus third-party consent if needed.
6. Version the ROE/scope with an explicit effective timestamp.
7. Notify relevant parties (SOC/on-call/test team).
8. Resume only after change confirmation.

### 14.2. Even Minor Changes Need Control

A tweak like "just add a similar URL" could pivot into production or a vendor. Evaluate **asset identity and risk boundaries**, not merely list length.

### 14.3. Default Rule for Unclear Assets

**Pause → verify owner → request approval → update scope → resume**—never assume "same domain, same app means authorized."

## 15. End-to-End Example: ROE for Multi-Tenant SaaS

Assume the engagement objective is evaluating **authorization and data protection** of `document-api` in staging, focusing on read, download, search, and async export APIs.

### 15.1. Architecture and Testing Boundaries

```mermaid
flowchart LR
    A["Tester, test accounts A/B"] --> GW["Staging Web/API Gateway"]
    GW --> API["Document API"]
    API --> DB[("Test metadata DB")]
    API --> Q[("Test export queue")]
    Q --> W["Export worker"]
    W --> S[("Test object storage")]
    API --> O["External IdP sandbox"]
    W -. "Not directly tested" .-> V["Third-party OCR service"]
```

In this illustrative ROE:

- Direct interaction is restricted to the staging gateway/API and provisioned identity sandbox.
- Worker, DB, and storage are **observed indirectly** via test workflows and owner-supplied logs.
- Worker host OS, database engine, and vendor IdP platform are not tested.
- Third-party OCR is not called directly; use approved mocks/sandboxes.
- All objects are synthetic test data across two isolated test tenants.
- Production, live customer tenants, and out-of-scope services are excluded.

### 15.2. Approved Test Scenarios

| Test ID | Action | Safety Preconditions | Expected Outcome |
|---|---|---|---|
| `PT-AUTH-01` | User A reads `doc-a` | Object in Tenant A pre-created | Succeeds per permissions |
| `PT-AUTH-02` | User B reads `doc-a` | Valid token B, object exists | No metadata/content leaked |
| `PT-DOWN-03` | User B attempts to download `doc-a` | Fixture A used; no real data pulled | Denied or no authorized URL generated |
| `PT-EXP-04` | User B requests export of `doc-a` | Queue/staging with cleanup | No unauthorized output generated |
| `PT-EXP-05` | User B accesses job output created by A | Dedicated job ID/test data | Cannot fetch Tenant A output |
| `PT-SEARCH-06` | Identical search query in A and B | Cross-tenant data separated | Zero cross-tenant results/cache contamination |
| `PT-ID-07` | Test revoked session | IdP sandbox, test accounts | Matches revocation contract |
| `PT-ERROR-08` | Invalid input to test API | Harmless payload, rate-limited | No internal errors or secrets exposed |

A pentest may uncover issues beyond this list, yet **never has authority to execute high-impact or out-of-scope techniques unilaterally**. Test IDs bind objectives to outcomes as evidence.

### 15.3. Positive and Negative Controls

If User B receives `404` requesting `doc-a`, confirm the document actually exists and User A can read it—otherwise authorization conclusions are invalid. Similarly, when an export API returns `202 Accepted`, track the job to completion within the permitted window or document that async outcomes were not covered.

### 15.4. Scope Confusion Traps

- Export returns a presigned cloud object-storage URL: test the URL against the **test object within approved bounds**; never enumerate the bucket.
- OAuth redirects to a vendor IdP: execute only the provisioned sandbox workflow; do not test the IdP's platform security.
- A subdomain labeled "admin" appears: request scope expansion before active testing.
- A job forwards data to third-party OCR: never send test payloads to the vendor without approval.
- Logs reveal real customer names: halt collection, report, and handle evidence per policy.

## 16. Structured Rules of Engagement Template

The YAML sample below is an **illustrative format for capturing ROE content**, not a complete legal document, standard schema, or **actual permission** for any activity. All placeholders must be populated and signed off by an authorized entity prior to execution.

```yaml
penetration_testing_roe:
  engagement_id: "PT-<engagement-id>"
  version: "1.0"
  status: "<draft|approved|expired|revoked>"

  objectives:
    - "Verify cross-tenant authorization in document workflows"
    - "Review observable data-protection controls"

  authorization:
    asset_owner: "<authorized-organization>"
    authorized_signatory: "<name-or-role>"
    authorized_test_provider: "<tester-organization>"
    approved_at: "<UTC-timestamp>"
    authorization_reference: "<signed-document-ref>"
    third_party_permissions: []

  schedule:
    starts_at: "<UTC-timestamp>"
    ends_at: "<UTC-timestamp>"
    timezone: "UTC"
    blackout_windows: ["<restricted-window>"]

  scope:
    in_scope:
      - asset_id: "PT-API-01"
        environment: "staging"
        target: "https://staging.example.test/api/"
        permitted_methods: ["GET", "POST"]
        data_boundary: "test-tenant-a-and-b-only"
    conditionally_allowed:
      - asset_id: "PT-WORKER-03"
        access: "via-approved-API-workflow-only"
        direct_host_testing: false
    out_of_scope:
      - "production"
      - "customer-tenants"
      - "third-party-OCR"
      - "vendor-identity-platform"

  access:
    test_identities: ["test-user-a", "test-user-b"]
    credentials_source: "<approved-secret-manager>"
    least_privilege: true
    revoke_at_end: true

  permitted_activities:
    - "authenticated-functional-security-checks"
    - "bounded-active-API-tests"
    - "passive-response-observation"
    - "approved-async-export-workflow"
  prohibited_activities:
    - "denial-of-service-or-stress-testing"
    - "password-spraying-or-credential-stuffing"
    - "social-engineering-or-phishing"
    - "access-to-real-customer-data"
    - "third-party-direct-testing"
    - "persistence-or-lateral-movement"
    - "bulk-data-extraction"

  safeguards:
    request_rate_limit: "<approved-limit>"
    concurrency_limit: "<approved-limit>"
    max_test_objects: "<approved-count>"
    test_data_namespace: "<isolated-fixture-ref>"
    stop_conditions_ref: "<stop-runbook>"
    operational_health_check: "<monitoring-ref>"
    on_scope_ambiguity: "PAUSE_AND_REQUEST_APPROVAL"

  contacts:
    test_lead: "<secure-contact>"
    service_owner: "<secure-contact>"
    operations_on_call: "<secure-contact>"
    security_incident_contact: "<secure-contact>"
    emergency_stop_channel: "<approved-channel>"

  evidence_handling:
    redact_tokens_and_personal_data: true
    authorized_repository: "<protected-evidence-location>"
    access_policy: "<role-based-access-ref>"
    retention: "<approved-retention-period>"
    deletion_or_transfer: "<approved-process>"

  reporting:
    critical_finding_notification: "<approved-process>"
    status_updates: "<approved-cadence>"
    final_report_deadline: "<contractual-milestone>"
    retest_requirements: "<approved-scope>"

  change_control:
    out_of_scope_discovery: "PAUSE"
    change_approver: "<authorized-signatory>"
    version_and_approval_required: true

  sign_off:
    test_provider_representative: "<signatory>"
    asset_owner_representative: "<signatory>"
    roe_effective_at: "<UTC-timestamp>"
```

The template is intentionally designed to **fail safely** at the process level: while `status=draft`, lacking sign-off, or mismatched with scope, zero testing authority may be inferred. An ROE must be formally approved and understood by operators; a YAML file sitting in a repository grants no authority on its own.

## 17. Pre-Pentest Readiness Checklist

A **kickoff/preflight** meeting should verify not only contracts, but also operational conditions:

1. Valid written authorization signed by an authorized signatory?
2. Tester roster, source IPs, and access credentials accurate?
3. Hosts/APIs/cloud assets/tenants confirmed by the system owner?
4. Any redirects, CDNs, IdPs, or third parties creating scope ambiguity?
5. Time windows, timezones, and blackout periods explicit?
6. Permitted techniques, limits, and prohibited actions agreed upon?
7. Test accounts functional, with positive controls and clear fixture ownership?
8. Data-mutating/side-effect endpoints backed by sandboxes/cleanup?
9. SOC/on-call notified at the appropriate disclosure level?
10. Emergency stop contact genuinely staffed and reachable?
11. Health monitoring metrics and stop triggers ready?
12. Evidence store, redaction, encryption/access/retention defined?
13. Critical-finding reporting path clear?
14. Retest scope and expected timing authorized?
15. Owner assigned to update the ROE if new assets emerge?

If a material condition fails, **postpone the affected portion** rather than assuming "we'll sort it out later."

## 18. Enforcing ROE in the Test Workflow

```mermaid
flowchart TD
    A["ROE and authorization approved"] --> B["Scope + asset/owner verification"]
    B --> C["Accounts, fixtures and operational safeguards"]
    C --> D{"Preflight passed?"}
    D -->|"No"| X["Supplement, revise ROE or postpone"]
    D -->|"Yes"| E["Run tests within window/limits"]
    E --> F{"Out-of-scope or stop trigger?"}
    F -->|"Yes"| G["Stop + notify + approved change"]
    G --> B
    F -->|"No"| H["Collect minimal evidence + findings"]
    H --> I["Triage and report by risk"]
    I --> J["Approved remediation / retest"]
    J --> K["Assurance summary + closure/cleanup"]
```

Workflows should incorporate **automated scope guardrails** at tool/config level where feasible, though tools never replace human judgment and formal authorization.

### 18.1. What Can Automated Checks Assist With?

Illustrative policy logic in pseudocode:

```text
Before sending a test request:
    require ROE.status == APPROVED
    require current time within approved window
    require target identity matches explicitly approved scope
    require method/action permitted for this asset
    require test identity has approved role/data boundary
    require request respects rate/concurrency/size limits

    if target redirects to unapproved host:
        STOP and request scope review

    if monitoring reports stop condition:
        STOP new traffic; notify owners; preserve minimal evidence

    if evidence contains real customer data:
        STOP access; protect minimal record; follow incident/data protocol

    otherwise:
        execute bounded authorized test; record context and outcome
```

This is purely a **logical model**, not verified software or license for a scanner to probe similarly named hosts. Real scope validation must evaluate DNS, redirects, proxies, HTTP Host headers, IP ownership, and environment shifts; a naive URL regex check is insufficient.

## 19. Recording Findings Within ROE Scope

A finding must clarify the **asset/test path**, authorization status, observed behavior, impact, and limitations—never merely "tool flagged Critical."

### 19.1. A Useful Record

| Field | Purpose |
|---|---|
| Finding ID, test ID | Identifier and scenario link |
| ROE version, authorization ref | Proves method stayed within authority |
| Asset ID, environment, release/config | Identifies the exact target tested |
| Time window and timestamp | Verifies adherence to schedule limits |
| Redacted identity/role/tenant | Explains authorization context |
| Preconditions and fixture data | Enables result verification |
| Observed behavior | Evidence of what occurred |
| Expected security requirement | What was violated |
| Impact/risk analysis | Why the finding matters |
| Minimal evidence references | Protected logs/responses/correlation IDs |
| Limitations | Untested areas and unauthorized actions |
| Remediation recommendation | Assessed fix direction |
| Owner, due date, retest status | Tracks resolution and finding closure |

### 19.2. Finding Severity Differs from Permitted Exploitation Depth

A high-risk finding does **not** automatically authorize higher-impact validation steps. Testers can prove vulnerability conditions on synthetic data and substantiate impact analytically; if deeper proof is needed, request an ROE amendment.

### 19.3. False Positives and Incomplete Coverage

- **False positive:** evidence demonstrates the alert does not apply in scope.
- **Confirmed:** violation condition verified using an appropriate method.
- **Inconclusive/unknown:** insufficient data, preconditions, or authority to conclude.
- **Not tested/out-of-scope:** lacked authorization or omitted from plan.

**Never** mark an out-of-scope section "pass" just because no issue turned up. Reports must separate **no findings** from **not tested**.

## 20. Reporting Cadence, Deadlines, and Project Closure

The ROE should specify **immediate escalation triggers**, periodic status cadence, and final deliverables.

### 20.1. Reporting Channels

| Information Type | Channel | Handling |
|---|---|---|
| Active risk or suspected intrusion | SOC/IR emergency channel | Halt appropriately; escalate immediately |
| Confirmed critical finding | Priority owner/security channel | Share context, impact, potential containment |
| Routine finding | Secure finding tracker/report | Triage, owner, remediation plan |
| Scope gap or newly discovered asset | Change request to approver | Halt further testing until approved |
| Test progress/coverage | Agreed status updates | Report tested/in-progress/untested areas |
| Final results | Access-controlled security report | Findings, evidence, scope, limits, recommendations |
| Retest | Result addendum or verification report | Tied to exact fix/version/environment |

### 20.2. Final Deliverables

A final report should include:

- Engagement objectives and timeframe;
- active ROE/scope version;
- methodology and techniques used;
- coverage across assets, tenants, roles, and workflows;
- findings by risk, evidence, and root cause;
- actions halted or modified for safety;
- untested or out-of-scope areas;
- remediation recommendations and owners;
- retest outcomes if authorized and performed;
- residual risks, assumptions, and assurance recommendations.

There is no need to dump every raw request or sensitive payload into the general report. Detailed evidence belongs in a secure repository with proper access controls.

## 21. Retests Must Be Covered in the ROE

After fixing issues, owners often ask testers to confirm remediation. However, **initial authorization may have expired** or target assets may have shifted.

### 21.1. Retest Prerequisites

- Active ROE or retest addendum explicitly specifying techniques/scope;
- finding ID, test case, preconditions, and updated artifact version;
- zero unauthorized use of real data;
- defined time window and contacts;
- retesting limited to relevant paths or approved expansions;
- evidence of fix, test run, and deployment in scope;
- any newly discovered out-of-scope issue handled via change request.

### 21.2. Fixed in Staging Does Not Guarantee Safe in Production

If retesting ran on image digest A in staging while production runs image B or a different config, conclusions must note that limitation. Reconcile artifacts/configs, promotion pipelines, and deployment evidence. For authorization issues, verify all affected services/workers/tenants.

### 21.3. When a Finding Cannot Be Patched Immediately

A time-bound risk acceptance may be approved by an authorized risk owner, yet the pentester must never relabel the finding "fixed." Reports must separate **confirmed**, **mitigated**, **verified fixed**, **accepted risk**, and **not retested**.

## 22. ROE and Security Assurance: Claim – Argument – Evidence

The ROE interacts bidirectionally with assurance:

1. **Establishes process trustworthiness:** testing was authorized, safety-bounded, and documented.
2. **Bounds conclusion scope:** excluded, untested, or unevidenced items must be disclosed.

### 22.1. Illustrative Claim

> **CLM-PT-ROE-01:** Within the defined engagement and timeframe, penetration testing of in-scope assets was executed under an approved ROE with safety limits, evidence capture, and finding handling; outcomes support evaluating in-scope security requirements.

**This claim does not imply** all organizational assets were tested or the system is vulnerability-free. An ROE-compliant pentest may still carry technical limitations, false negatives, or unresolved findings.

### 22.2. Argument

- Written authorization obtained from an authorized party.
- Scope inventory verified and third-party assets classified.
- Test types, request limits, accounts, and time windows defined.
- Testers adhered to stop conditions, data protection, and deconfliction channels.
- Test logs/finding records link to scope, method, and ROE version.
- Findings include analysis and evidence without counting untested scope as passing.
- Retests/remediation verified against the right artifact/environment.
- Deviations, exceptions, and residual risks carry decision history.

### 22.3. Evidence Matrix

| Evidence ID | Artifact | Supports Conclusion | Limitations |
|---|---|---|---|
| `EV-PT-01` | Authorization letter and sign-off | Testers held authority within scope | Does not prove testing complied with rules |
| `EV-PT-02` | ROE version, scoped asset inventory | Bounds and conditions defined | Inventory may age out |
| `EV-PT-03` | Preflight, test accounts, monitoring readiness | Safety prerequisites prepared | Does not eliminate incidents entirely |
| `EV-PT-04` | Test execution logs, timestamps, rate summaries | Executed activities and coverage | May miss actions if tools fail |
| `EV-PT-05` | Stop/escalation/change approvals | Deviations handled under authority | Chronology must be checked |
| `EV-PT-06` | Findings and redacted requests/responses | Observed behaviors | Does not represent every exploitable path |
| `EV-PT-07` | Triage and risk assessment | Findings contextualized | Unknowns or assumptions may remain |
| `EV-PT-08` | Fixes/changes, retests, deployment evidence | Fixes verified within scope | Does not substitute for testing out-of-scope assets |
| `EV-PT-09` | Final report, exclusions, data deletion/closure | Handover and limitations documented | Actual closure tasks must be verified |

### 22.4. Traceability from ROE to Assurance Decision

```mermaid
flowchart LR
    O["Security objective / threat"] --> R["Security requirement"]
    R --> P["Pentest test objective"]
    P --> S["Approved ROE + scope"]
    S --> T["Authorized test execution"]
    T --> E["Evidence + finding"]
    E --> D["Triage + remediation/retest"]
    D --> C["Assurance claim and residual risk"]
```

A reviewer must never conclude "control is secure" simply from seeing a signed ROE. The ROE is **governance and test-boundary evidence**, while execution outcomes and test cases support concrete behavioral claims.

## 23. Roles and Responsibilities in an ROE

| Role | Responsibility |
|---|---|
| **Executive sponsor / asset owner** | Authorizes objectives and scope matching ownership |
| **Engagement manager** | Manages SOW, schedule, stakeholders, and formal changes |
| **Pentest team lead** | Ensures testers understand ROE, enforce limits, and halt when needed |
| **Individual tester** | Executes within approved techniques/scope, logs evidence, reports out-of-scope finds |
| **Service owner / engineering** | Provides architecture, fixtures, asset details, and remediation |
| **SRE / operations on-call** | Monitors health, assists emergency stops and safe recovery |
| **SOC / incident response** | Deconfliction, alert triage, and real incident handling |
| **Legal/privacy/compliance stakeholder** | Reviews terms, data obligations, and consents where required |
| **Risk owner** | Decides residual risk and exceptions within authority |
| **Assurance/audit reviewer** | Audits consistency across ROE, execution evidence, and claims |

Small teams may combine roles, yet must preserve clarity on **who approves changes** and **who halts activities**. When pentesters are third-party vendors, responsibilities between tester and asset owner must never be assumed one-sidedly—both parties must agree on notifications, data handling, and risk rules.

## 24. Metrics and Post-Engagement ROE Quality Review

A strong ROE should be evaluated post-engagement, not merely filed away.

| Metric | Question | Note |
|---|---|---|
| **Scope verification coverage** | How many planned assets had verified owners/permissions? | Do not count unclear assets as authorized |
| **Authorized execution coverage** | Were permitted test objectives executed within limits? | Authorized tests may remain unexecuted |
| **ROE exception count** | How often did scope/time/methods require changes? | High counts may indicate poor inventory or planning |
| **Stop-trigger events** | Which rules triggered stops? | Timely halting is positive behavior, not merely failure |
| **Operational incident impact** | Did testing cause outages or data impact? | Distinguish coincidence from root cause |
| **Evidence completeness** | Do findings include scope, test context, redaction, owner? | Having fields filled does not guarantee accuracy |
| **Time to critical notification** | From critical finding to notifying proper contact | Measure per ROE milestones, not arbitrarily |
| **Out-of-scope discovery** | How many unapproved new assets surfaced? | Indicates inventory gaps, not tester error |
| **Closure completion** | Were tokens revoked, fixtures deleted, exceptions closed? | Temporary privileges linger without closure checks |
| **Retest traceability** | Are retested findings tied to exact releases/environments? | Staging retests do not automatically apply to production |

Never cite "zero incidents during pentesting" as sole proof that the ROE was tight; an engagement might avoid hazards by chance while still lacking stop channels or asset verification.

### 24.1. Post-Engagement Review

After closing, parties should ask:

1. Did unexpected out-of-scope assets surface?
2. Were time windows, rate limits, and test data realistic?
3. Did SOC and testers communicate smoothly?
4. Were stop triggers clear and enforceable?
5. Was evidence sufficient for triage without leaking data?
6. Did critical-finding notification channels perform well?
7. Were test fixtures cleaned up and temporary privileges revoked?
8. Which untested risks require follow-up in the assurance plan?
9. Should the ROE template, asset inventory, or threat model be updated?

## 25. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Improvement |
|---|---|---|
| "We have a contract, so test every subdomain." | SOW may exclude owners/third parties | Explicit scope; verify ownership per asset |
| Omitting timeframes/timezones | Unclear when testing remains authorized | Exact dates and windows, UTC |
| "Cause no harm" without quantitative limits | Unclear how many requests/jobs are safe | Quantitative limits per endpoint/risk |
| Using production customer data as fixtures | Risks exposing or mutating real data | Synthetic tenants and fake data |
| Using an admin account to test every role | Fails to validate low-privilege access properly | Role/account matrix |
| Discovering a redirect and scanning the vendor | Exceeds authorizing party's authority | Halt and obtain third-party consent |
| Skipping SOC notice "for realism" without approval | Can trigger uncontrolled incident response | Clear deconfliction model |
| Indefinitely allowlisting tester IPs in WAF/IDS | Leaves a control gap | Time-bound exceptions with restoration |
| No after-hours stop contact | Cannot halt/recover promptly | Staffed emergency channels |
| Increasing load while the system slows down | Risks an availability incident | Monitoring and stop triggers |
| Downloading all data to prove a bug | Violates data minimization and possibly scope | Minimal/fixture evidence |
| Putting raw tokens into reports | Creates a new vulnerability via evidence | Redaction, secret hygiene, access control |
| Reporting scanner "0 findings" as "zero vulnerabilities" | Auth, workflows, or out-of-scope items may be untested | Coverage, limitations, and complementary checks |
| Failing to version ROE after adding assets | Cannot verify authorization at test time | Change logs and sign-offs |
| Retesting after authorization expires | Exceeds permitted timeframe | Approved extension |
| Technical review only, skipping closure | Test access/fixtures/exceptions linger | Revocation and deletion checklist |
| Using pentest authority to investigate out-of-scope incidents | Roles and data rules differ | Hand off to SOC/IR; open new scope if needed |

## 26. Rules of Engagement Checklist

- [ ] Clear pentest objectives, risk/threat scenarios, and security requirements.
- [ ] Written authorization, authorized signatory, and active validity status.
- [ ] SOW, scope, ROE, test plan, and evidence duties separated cleanly.
- [ ] In-scope/out-of-scope/conditional/unknown inventory with owners.
- [ ] Distinguishes DNS, IPs, paths, API operations, cloud accounts, tenants, and third parties.
- [ ] Explicit rights and limits for CDNs, IdPs, vendors, and managed services where relevant.
- [ ] Agreed test type (black/gray/white-box) and supplied info level.
- [ ] Enforceable list of permitted, prohibited, or approval-gated techniques.
- [ ] Side-effect operations classified with test data and cleanup plans.
- [ ] Specific time windows, timezone, and blackout periods.
- [ ] Rate/concurrency/size limits tailored to each system.
- [ ] Provisioned test accounts matching roles/tenants and secure secret source.
- [ ] Positive/negative controls confirmed for authorization tests.
- [ ] Health monitoring, stop conditions, and emergency stop authority in place.
- [ ] Test lead, service owner, SOC/on-call, IR contact, and backup channels listed.
- [ ] Deconfliction/notification model approved.
- [ ] Rule against self-expanding scope upon finding subdomains, redirects, or new assets.
- [ ] Sensitive data minimized, redacted, protected, and retained per policy.
- [ ] Processes defined for critical findings and real incidents.
- [ ] All changes to scope, windows, techniques, or exceptions carry sign-off.
- [ ] Evidence carries test ID, ROE version, asset ID, timestamp, scope, and outcome.
- [ ] Final report includes coverage, exclusions, limitations, and residual risks.
- [ ] Retests operate under active authorization, scope, and clear asset/release IDs.
- [ ] Procedures to revoke test accounts, tokens, agents, fixtures, and temporary exceptions.
- [ ] Assurance claims exclude untested systems or controls.

## 27. Applied Scenarios

### Scenario A: Discovering a New Subdomain

A tester authorized for `app.example.test` finds a link to `admin.example.test`. May they scan it immediately since it shares the root domain?

**Not automatically.** Verify asset, owner, environment, and ROE permission. If excluded, log the scope discovery and request formal expansion approval.

### Scenario B: OAuth Redirects to Vendor IdP

Login redirects to an external identity provider. The pentester wants to test the vendor host's security directly. The ROE covers only the application API.

**Do not expand to the vendor.** Test integration handling within the application owner's boundary using provisioned sandbox accounts; testing the IdP platform itself requires separate authorization.

### Scenario C: Scanner Spikes CPU

During active testing, latency and CPU breach agreed limits mid-batch. Should the tester wait for the batch to finish "to gather enough evidence"?

**No.** Trigger the stop procedure, halt requests/jobs safely, notify operations, and preserve minimal evidence. Resume only upon confirmed safety and proper approval.

### Scenario D: API Returns Live Customer Data

A tester hits an authorized endpoint and the response accidentally includes non-fixture data. Should they fetch 10 more records to prove scale?

**No.** Stop collecting, secure the encountered data, escalate urgently per ROE, and use synthetic test data for further verification once authorized.

### Scenario E: Clean Scan, Many Untested Workflows

A DAST report shows "0 findings," yet test accounts failed to log in and export workers and admin APIs went untested. Is concluding "application is secure" valid?

**No.** Record untested areas as unknown/not tested, add targeted testing, or disclose limitations in the assurance case.

### Scenario F: Tester Runs Out of Time Window

The engagement is authorized until 18:00 UTC; at 17:58, the tester spots signs of BOLA and wants to keep probing until 19:00. Can they self-extend since it's a critical finding?

**No.** Report the finding and existing evidence immediately via the urgent channel, but halt active testing at window close unless a formal extension is approved.

### Scenario G: Client Requests Attacking Employee Accounts

The SOW specifies "web application pentest." In a meeting, a manager asks to add phishing "for realism" without data-owner or HR/legal consent.

**Insufficient authority.** Social engineering is a distinct scope/technique needing risk assessment, consent, and formal ROE amendment—never act on a verbal request alone.

### Scenario H: SOC Mistakes Pentest for Real Attack

SOC opens an incident on test traffic; the ROE specifies a partially announced model. Should testers disable monitoring to stop alerts?

**No.** Deconflict through the approved contact using timestamps and test identities. Never disable controls without permission; if a concurrent real incident exists, let SOC investigate independently.

### Scenario I: Finding Patched in Staging

The tester retests successfully in staging, yet production runs a different artifact and the ROE bars active production testing. Can production be declared remediated?

**Not directly.** Conclude staging retest passed. Verifying production requires artifact/config/deployment evidence or an approved runtime check.

### Scenario J: Data Retention Omitted from ROE

A pentest team keeps raw HTTP dumps containing test tokens and customer metadata indefinitely "in case we need to cross-check later." Is this problematic?

**Yes.** Missing retention, minimization, and access controls create secondary risk. Follow approved data rules, secure or purge unnecessary data, and update the ROE template.

### Scenario K: Scope Shifts via DNS

A staging hostname under test has its DNS repointed to shared production mid-window. The tester keeps going because the URL stayed identical. Is this safe?

**No.** Scope binds to the true underlying asset, not just the hostname string. When target identity shifts or becomes ambiguous, halt, verify owner/environment, and seek re-approval before sending further requests.

### Scenario L: Signs of Another Attacker Appear

A tester notices an unfamiliar account and suspicious logs in the test system. Should they pivot into another cloud account to hunt for persistence?

**Not without authorization.** Notify SOC/IR, preserve minimal evidence, and halt tests that might taint the investigation. Incident response belongs to authorized responders; any pentest expansion requires a separate decision.

## 28. Conclusion

**Rules of Engagement** form the governance backbone of responsible penetration testing: defining **valid authorization, objectives, permitted assets and techniques, schedules, operational limits, data protection, stop conditions, communications, reporting, and change handling**. The ROE must be approved before testing, enforced throughout execution, and referenced during handover, retesting, and closure.

In **SECURITY_SECURITY_ASSURANCE**, the ROE bridges **authorized, controlled testing** and **auditable evidence**. Report readers must distinguish what was authorized to test, what was observed, what went untested, which findings were resolved, and which security claims are genuinely backed by evidence.

**A successful pentest is not the one that fires the most techniques, but the one that tests the right objectives under proper authority, gathers trustworthy evidence, and protects systems, data, and people affected.**
