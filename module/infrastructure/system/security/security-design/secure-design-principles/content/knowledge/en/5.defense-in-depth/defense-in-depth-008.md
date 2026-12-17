# Evaluating Coverage of Each Layer

## Learning Objectives

After this lesson, you will be able to:

- Explain **coverage** (control coverage scope) in **defense in depth** and distinguish it from the number of deployed security tools.
- Identify the assets, attack paths, trust boundaries, and failure scenarios each defense layer must handle.
- Build a **threat–control matrix** to identify which layer prevents, detects, contains impact, responds, or aids recovery for a given scenario.
- Evaluate **effectiveness**, **test evidence**, **bypassability**, and **shared dependencies** across layers.
- Prioritize closing coverage gaps, identify residual risks, and write verification criteria before moving an architecture into operations.

## 1. What Is Coverage in Defense in Depth?

**Defense in depth** is the practice of designing multiple protection measures across different locations and scopes so that when one measure fails to stop an incident, remaining measures still have opportunities to block, contain, detect, or aid recovery. A system may deploy defense layers at network ingress, application, identity, data, infrastructure, and operations.

**Coverage of a layer** is the extent to which that layer **actually applies to and can address the target threat scenarios** for defined assets, access paths, principals, and environments. Coverage must be evaluated based on **scope of application and evidence of effectiveness**. Enabling a tool or declaring a policy does not prove it operates across every critical attack path.

For example, consider a system with a WAF, TLS, login mechanism, authorization, and storage encryption:

- A WAF can reduce certain classes of malicious HTTP requests it observes; a WAF does not inherently know who owns each document.
- TLS protects data in transit between properly configured endpoints; it does not stop a logged-in user from requesting unauthorized data.
- Authentication answers **who the caller is**; only object-level authorization answers **what that user may do with this document**.
- Storage encryption helps protect data in relevant scenarios, yet does not stop an API with valid permissions from reading and disclosing data.
- Logs and alerts can aid detection and investigation; they do not prevent an unauthorized read that has already completed.

Thus, **multiple layers do not automatically equal good coverage**. Ask: *Which threat does this layer address? Is the layer placed on the right path? Whom does the control apply to? If the layer fails, which layer remains effective? What is the evidence?*

### Two Perspectives Not to Confuse

| Presence Inventory | Actual Coverage Evaluation |
| --- | --- |
| "We have a WAF." | Which **endpoints** sit behind the WAF, which traffic types does it inspect, are there bypass paths, and which cases were tested? |
| "IAM is enabled." | Which identities are constrained, which resources and actions are limited, and are there overly broad rights or exceptions? |
| "We have logs." | Which suspicious behaviors are recorded with enough data, how fast are they detected, and does anyone handle alerts? |
| "We have backups." | Which assets are backed up, to what point in time can they recover, who protects the copies, and has restoration been tested? |

Coverage is a **per-scenario and per-scope** property, not a blanket "secured" label applied to the entire system.

## 2. Dimensions to Consider When Evaluating a Layer

To claim a layer covers a risk, specify all of the following dimensions:

| Evaluation Dimension | Inspection Question | Example |
| --- | --- | --- |
| **Asset** | Which data, function, or availability does the measure protect? | Document contents, tokens, admin rights, data recoverability |
| **Threat scenario** | Which specific actor and harmful behavior does it counter? | Cross-tenant reads, malicious file uploads, token theft, resource exhaustion |
| **Entry points / paths** | Does it catch every path leading to the protected asset? | Public API, signed URLs, background workers, admin APIs, internal connections |
| **Trust boundary** | At which boundary crossing is the check enforced? | Client → API; API → storage; queue → worker |
| **Subject and privilege scope** | Which users, service accounts, tenants, resources, and actions does it cover? | User A reads only A's files; worker reads only the scan-pending area |
| **Effect type** | Preventive, detective, containment, responsive, or recovery? | AuthZ guard prevents reads; audit detects; backups aid recovery |
| **Operating conditions** | Does it hold under overload, timeouts, new deploys, config changes, or lost dependencies? | Policy service timeout still grants no permissions |
| **Evidence** | Proven by which tests, monitoring, config checks, or drills? | Unauthorized read negative tests, live IAM tests, recovery drills |

A layer can have **partial coverage**: a permission check works on `GET /documents/{id}` yet is missing on the preview API or direct storage download path. That layer must not be recorded as "covering all document access."

### Distinguishing Defense Layer Roles

- **Prevent:** block an action before harm occurs, e.g., denying unauthorized access.
- **Detect:** observe sufficiently to spot potentially harmful behavior, e.g., alerting on anomalous data downloads.
- **Contain:** narrow the blast radius, e.g., a service account reading only objects within its job scope.
- **Respond:** isolate compromised identities, revoke tokens, close ports, or throttle a harmful flow.
- **Recover:** restore data, configurations, and service availability from a verified state.

Do not lump these five roles into one identical checkmark. A layer that only **detects** may be vital yet insufficient to say an unauthorized read path is **prevented**.

## 3. Starting from Architecture and Attack Paths

Suppose a SaaS system lets employees from multiple organizations upload, store, and share documents. A public API receives requests, authenticates identity, and evaluates permissions; documents reside in object storage; file-scanning jobs travel via a queue to workers; observability collects logs/alerts.

```mermaid
flowchart LR
    U["Client / User"] -->|"HTTPS"| G["Gateway / WAF"]
    G --> A["Document API"]
    A -->|"Permission check"| P["Policy / Authorization"]
    A -->|"Metadata"| D[("Metadata DB")]
    A -->|"Read/write files"| S[("Private Object Storage")]
    A -->|"Scan job"| Q["Queue"]
    Q --> W["File-Scanning Worker"]
    W --> S
    A -.-> L["Logs / Monitoring"]
    P -.-> L
    W -.-> L
```

Boundaries to mark on the diagram are **client → gateway/API**, **API → policy**, **API/worker → storage**, **queue → worker**, and **operational flows**. The WAF only sees flows traversing the gateway; if internal endpoints or direct storage read paths exist, evaluate protections right on those paths.

### Define Scenarios Before Counting Layers

The design team agrees on several priority scenarios:

| ID | Threat Scenario | Affected Asset | Exploitable Path |
| --- | --- | --- | --- |
| **T1** | Logged-in user A reads tenant B's document via valid ID | Document confidentiality | Client → view/download API → storage |
| **T2** | Uploaded file contains malicious content compromising worker or spreading to file-serving flow | File-handling safety, availability, data | Client → upload API → queue → worker/storage |
| **T3** | API machine identity compromised and used to read many documents | Multi-tenant data | API identity → storage/DB or internal services |
| **T4** | Anomalous traffic exhausts API, policy, and worker resources | Service availability | Client/partner → gateway/API/queue |
| **T5** | A mistake or privileged account bulk-deletes data | Integrity and recoverability | Admin/API/worker → storage and backups |

These scenarios are the **units for measuring coverage**. Protection measures are evaluated by how they reduce the likelihood or impact of each scenario, rather than earning points simply for existing together.

## 4. Inventorying Control Layers with Real Scope

For each layer, clearly document **enforcement point, objective, covered paths, exceptions, owner, and evidence**. Example:

| Layer | Primary Role | Intended Scope | Key Limitations |
| --- | --- | --- | --- |
| Gateway/WAF and rate limiting | Filter/limit certain traffic; prevent overload | Public HTTP endpoints through gateway | Does not block business authorization bugs; misses bypass flows |
| Session / token authentication | Verify identity, session, or request origin | APIs requiring login | Valid identity does not prove document permission |
| Object-level authorization at API | Stop wrong subject/action/resource access | Read, edit, delete, share flows | May be omitted on new endpoints, background jobs, or signed URLs |
| IAM and network policies to storage | Restrict service identity scope | Internal API/worker read/write paths | An API granted whole-bucket read can still be abused |
| File inspection and worker isolation | Mitigate risks from uploaded content | Scanned files, file parsers | Missed file types/serving paths; serving despite scan error creates a flaw |
| Logs, audits, and alerts | Detect and aid investigation | Sensitive actions and anomaly signs | Does not block immediately; depends on log completeness and response |
| Separate backups and tested recovery | Restore after data loss/corruption | Scheduled backup datasets | Does not protect unbacked-up data; backups can share faults or be deleted |

**The output of inventorying** must answer: "If this layer stops working or is bypassed, what other layer protects the exact asset on the same attack path?" This is required for genuine defense in depth.

## 5. Building a Per-Scenario Coverage Matrix

For readability, use symbols: **P** = prevent; **D** = detect; **C** = contain; **R** = recover; **—** = does not directly target scenario; **?** = lacks evidence. Only place a symbol after stating **conditions and evidence**; a marked cell does not imply the control always works.

The illustrative matrix below is a **preliminary assessment of a hypothetical system**, not real test results:

| Scenario | Gateway/WAF | AuthN + App Permissions | IAM/Storage + Isolation | Observability/Audit | Backup/Recovery |
| --- | --- | --- | --- | --- | --- |
| **T1** Cross-tenant document read | — | **P** if per-object checks exist on all read paths | **C?** if machine permissions restrict by tenant | **D** when read events and detection rules exist | — |
| **T2** Malicious file | **P?** size and rate limits, no substitute for content scan | **P** type/size checks, pending state | **P/C** worker isolation, resource and permission limits | **D** scan error alerts, worker anomalies | **R** if backed-up data is corrupted |
| **T3** API identity compromise | — | **P?** credential protection, insufficient if host compromised | **C** machine permissions, network/egress segmentation | **D** anomalous access or bulk export behavior | — |
| **T4** Resource exhaustion | **P** rate limit/quota | **P?** request limits and expensive-op caps | **C** quotas, job isolation, concurrency limits | **D** overload alerts | **R?** service recovery plan |
| **T5** Bulk data deletion | — | **P** delete authorization/appropriate approval workflows | **C** delete limits, separate identities and rights | **D** bulk delete audits/alerts | **R** independent backups, tested recovery |

The matrix exposes three common gaps:

1. **Missing path protection:** T1 might travel through the preview API, direct download URLs, or workers without sharing the same permission check.
2. **Missing protective function:** T3 has logs/alerts yet lacks permission limits or response mechanisms; detection may happen after data leaked.
3. **Missing evidence:** A measure claims "IAM enabled" without testing actual permissions or verifying the machine identity cannot read out-of-scope.

### Do Not Add Scores from Dependent Cells

A row with three **P**s does not mean "three independent defense layers." For example, gateway, API, and policy service may all depend on one identity service. When identity fails and all components default to allow, all three layers fail from **one common cause**. Coverage must examine dependencies and failure modes, not just the number of marked cells.

## 6. Checking Depth via Attack Paths and Failure Conditions

For each priority scenario, trace through layers along the real attack path. Suppose T1: logged-in person A knows the ID of B's document and calls `GET /documents/{id}`.

```mermaid
flowchart TD
    U["A calls API with B's document ID"] --> W["Gateway allows valid request"]
    W --> H["Authentication: A holds valid token"]
    H --> Z{"Does API check permission for B's specific doc?"}
    Z -->|"Yes: DENY"| N["Blocked at API"]
    Z -->|"Missing or bypassed"| S{"Does Storage IAM still limit right tenant?"}
    S -->|"Yes"| K["Storage denies out-of-scope operation"]
    S -->|"No: API can read"| L["Data leak; audit may detect later"]
```

Coverage observations:

- Gateway and authentication **do not block T1**: this is a protocol-valid request from a user with a valid identity.
- Object-level authorization is the **primary preventive layer**. It must exist on every access path: download, preview, export, share, and relevant async flows.
- Storage IAM can be a **containment layer**, yet effectiveness depends on object partitioning, service identities, and policies. If the API can read all tenants, this IAM cannot independently block T1.
- Logs can aid detection; logs do not recall secrets already read. Evaluate detection and response times, rather than citing audit presence as preventing T1.

### How to Check Fault Tolerance of Each Layer

For a critical control, answer these questions:

| Question | Sign of a Gap |
| --- | --- |
| If the gateway is bypassed via a new internal endpoint, does the API still check permissions? | Internal APIs implicitly trust every incoming request |
| If the policy service times out, what does the API do? | `catch` returns `allow` or skips middleware |
| If a worker is compromised, what permissions does it hold on storage and network? | Read/delete all buckets, connect to every service |
| If file scanning fails, in what state does the system serve the document? | Timeout turns the file into `clean` |
| If an operator accidentally deletes data, can it be restored? | Backups share account/delete rights, never tested restore |
| If the log collector stops running, do preventive controls stay in effect? | Design relies purely on detection, lacking data-path guards |

This type of check reveals **which layer is genuinely independent in security decisions**, which layers share a single failure source, and which layers only detect after harm occurs.

## 7. Evaluating Coverage Levels and Evidence Quality

To align discussions, teams can use the following **qualitative** scale for each *(scenario, control)* pair:

| Level | Interpretation | Required Evidence |
| --- | --- | --- |
| **0 — Not applicable** | Control does not target scenario or is absent from attack path | Diagram/path proving non-applicability |
| **1 — Intended** | Design or declared configuration exists, behavior unverified | Design docs, policy definitions, owner |
| **2 — Verified under normal conditions** | Tests show control works along the described path | Negative test results, scoped config/behavior checks |
| **3 — Verified under fault and change conditions** | Tested timeouts, bypasses, permission changes, and alternate flows | Fault drill results, integration tests, and post-change evidence |
| **? — Insufficient data** | Scope unclear or lacks reliable evidence | Open questions and verification plan recorded |

This is an **internal convention for practice**, not a universal scoring standard or prevention probability. Level 3 does not mean 100% secure. A test run only on endpoint A does not prove coverage for endpoint B. Evidence must record date, environment, policy/software version, accountable person, and scope limits.

Beyond verification depth, you can track the **percentage of verified cases** when a finite, clear catalog exists:

\[
\text{Verification coverage} = \frac{\text{Priority cases with valid test evidence}}{\text{Total priority cases in scope}} \times 100\%
\]

Example: 20 *(sensitive endpoint, role, action)* combinations are identified and 15 have valid negative tests; coverage rate **over the listed set** is 75%. This figure **is not the probability that the system blocks 75% of attacks**: the catalog may still miss paths, or cases may vary hugely in risk.

Therefore, report alongside **denominator, untested cases, priority levels, and evidence limits**. Never use a pretty metric to mask a severe gap such as an export endpoint lacking permission checks.

## 8. Coverage Assessment Workflow Usable in Architecture Reviews

### Step 1 — Select Scope and Risk Level

Pick a clear feature, environment, and asset: e.g., per-tenant document data in production, including read/download/share paths and processing workers. Define confidentiality, integrity, and availability requirements; align on actors and assumptions. If reviewing only public APIs, explicitly record that internal paths remain out of scope for follow-up review.

### Step 2 — Map Flows and Trust Boundaries

List entry points, APIs, background jobs, storage, service accounts, data return flows, outbound connections, admin ports, and dependencies. Mark flows executed **on failure**, not only the happy path. Check for paths bypassing layers placed at the gateway or UI.

### Step 3 — Catalog Scenarios

From assets and paths, state concrete scenarios using: **[actor] + [entry point/privilege] + [harmful action] + [asset/consequence]**. STRIDE can prompt ideas, yet business abuse cases and operational mistakes must be added. Prioritize paths with high impact, broad exposure, or major privileges.

### Step 4 — Map Every Control to Scenarios

Record enforcement point, active permissions/config, P/D/C/R role, scope, and exceptions. If evidence is missing, mark `?`; if the control does not target the scenario, mark `—`. Record the **owner** and most recent check time.

### Step 5 — Verify Effectiveness and Attempt Layer Bypasses

Run negative tests with cross-tenant users, unauthenticated cases, wrong permissions, unscanned files, out-of-scope workers, policy timeouts, and internal access paths. For detective/recovery controls, run drills generating events, checking alerts, and performing real restores.

### Step 6 — Find Gaps and Shared Dependencies

Identify scenarios protected by only one preventive control, or multiple measures failing together when one dependency breaks. Evaluate blast radius if a machine identity is compromised. Explicitly note undefended paths, untested paths, and detection-only paths.

### Step 7 — Decide Remediation and Track

Prioritize by impact, likelihood, exposure, and control gaps; do not rely solely on aggregate scores. Choose removing entry points, narrowing permissions, adding boundary guards, isolating components, or improving detection/recovery. Every action must have **an owner, test criteria, due date, and residual risk**. Update when design or permission scope changes.

## 9. Example Coverage Report and Remediation Backlog

After a review session, the team discovers the following issues in the hypothetical system's document reading paths. This is **illustrative data**, not test results of a real system:

| Finding | Evidence / Limitation | Impact | Priority Action | Definition of Done |
| --- | --- | --- | --- | --- |
| `GET /documents/{id}` checks permissions, yet `GET /documents/{id}/preview` lacks negative tests | Only original download path tested | T1 could pass through the preview endpoint | Add unified guard and per-tenant tests | A cannot preview B's files in any document state |
| Worker and API share a service account with read/delete across entire bucket | Broad IAM policy | One compromised process affects whole store | Separate identities, narrow task/resource rights | Worker cannot delete or read out-of-scope; live IAM tests |
| Worker times out yet file can become `available` | Error path untested | Unchecked files may be served | Fix state machine, block by default | Force scan timeout: every download path denies |
| Backups configured yet never tested restore | Only backup creation logs exist | Uncertain recovery when T5 occurs | Run restore drill in controlled environment | Successfully restore sample data, verify integrity and restore time |
| Anomalous read alerts lack recipients and runbooks | Logs exist without response path | T3 could persist without timely containment | Set alert rules, on-call rotation, and token isolation steps | Test generating alert, routing to right owner, and executing isolation runbook |

Teams should not try to "turn every cell green" by piling on similar tools. When missing a vital guard, **fixing at the permission enforcement point** usually yields far more value than adding a scanner incapable of understanding business logic.

### Recording Template for One Coverage Row

A record can be expressed concretely as follows:

```yaml
# Illustrative review data, not directly applicable config.
scenario: T1-cross-tenant-document-read
asset: tenant-private-documents
path: client -> gateway -> document-api -> object-storage
control: object-level-authorization
role: prevent
enforcement_point: document-api
scope:
  actions: [read, preview, download]
  identity: authenticated-user
evidence:
  type: negative-integration-test
  case: user-A-cannot-read-tenant-B-document
coverage_level: 2
known_gap: verify-direct-download-path
owner: document-service-team
next_action: test-and-constrain-direct-download
```

This template forces reviewers to specify **real scope** and **unverified paths**. Records should be updated when endpoints, roles, policies, or file-serving flows change, rather than sitting untouched since the initial review.

## 10. Verifying Coverage with Negative Tests and Intentional Faults

Tests must verify **asset outcomes** and **side effects**, not just response codes. For instance, an endpoint returning `403` that already generated a signed file URL before checking permissions still has a design flaw.

| Test | Layer / Boundary Verified | Expected Outcome |
| --- | --- | --- |
| A reads tenant B's `documentId` via read, preview, and download APIs | Object-level authorization across access paths | Returns no content, issues no valid URL, creates no unauthorized read job |
| Call internal API bypassing WAF with invalid identity | Service authentication and API guard | Bypassing gateway does not skip identity/permission checks |
| Force policy service timeout mid-check | Fail secure at API → policy boundary | Does not turn into `ALLOW`; emits no sensitive side effects |
| Worker tries reading out-of-scope object and deleting bucket | IAM and identity separation | Denied at storage layer, even if worker has a bug |
| File scan timeout, malformed file format | File state management and parser isolation | File never becomes available; resources remain bounded |
| Generate anomalous access pattern in test env | Detection/response | Alert triggers per rule, reaches assigned owner, enables investigation |
| Simulate loss of a dataset in isolated env | Backup/recovery | Restores exact data, verifies integrity and defined time targets |

Behavior-driven negative test examples:

```text
Given: Document B belongs to tenant B; user A belongs only to tenant A.
When: A calls GET /documents/{id-B}/preview.
Then: Returns no content and creates no valid download link.
And: System still denies when WAF is excluded from the test flow.

Given: Authorization evaluation service does not respond within deadline.
When: User requests sensitive data export.
Then: Creates no export and enqueues no job treated as permitted.
And: API records failure state for recovery; executes no allow fallback.

Given: File-processing worker is compromised in an isolated test env.
When: Worker attempts to delete objects outside its granted scope.
Then: Storage denies the operation per IAM.
```

When using *fault injection*, bound the environment, test data, and blast radius. For scenarios capable of data loss or disruption, verify in controlled environments or using approved safe methods. The lesson is not "how many tests passed," but **whether protection decisions stay valid when one layer stops working**.

## 11. Hands-on Practice: Reviewing Coverage Before Releasing a Sharing Feature

**Scenario:** The product team adds "share documents via time-limited link" to the SaaS system above. The owner creates a link; recipients without logging in can read that specific document via the link. The system already has a WAF, login tokens, API authorization guards, storage IAM, logs, and backups. Links are implemented as API-generated signed URLs.

Complete five tasks:

1. **Mark new flows and boundaries:** link creator → URL-issuing API; recipient → signed URL → storage. Identify which layers are absent from the direct download path.
2. **Write at least four scenarios:** unauthorized person generating a URL for another document; URL leaked; URL persisting after permission revocation; URL granting broader than read-only rights or living too long.
3. **Build a coverage matrix** for existing layers, marking P/D/C/R or `?`, and identify at least one prevention gap.
4. **Propose improvements:** object/action/expiration scoping, permission checks before issuing URLs, avoiding logging sensitive URLs, considering revocation mechanisms, narrowing signing and IAM privileges.
5. **Specify three negative tests**, including disallowing out-of-scope URL generation, disallowing downloads after expiration, and one test checking permission revocation expectations per design policy.

**Analysis guidance:** When browsers download directly from storage, the WAF and API guards may **not participate in the specific download**. Permission checking when **issuing the URL** becomes critical, while storage must verify signatures and scope per the chosen mechanism. A signed URL is a form of temporary bearer capability exercised during its lifetime; **revoking permissions of the owner or recipient does not necessarily invalidate already-issued URLs immediately**. If immediate revocation is required, the design needs suitable extra mechanisms rather than relying on long URL lifetimes. Adding a second WAF does not close this gap if it does not sit on the direct download path.

## 12. Pre-Deployment Coverage Review Checklist

- [ ] Priority assets and threat scenarios are identified, including wrong permissions, identity compromise, data-handling errors, and loss of recoverability.
- [ ] Diagram covers all public, internal, async, admin, and direct resource-serving paths; trust boundaries are marked.
- [ ] Each layer is tied to an enforcement point, effect type (prevent/detect/contain/respond/recover), clear scope, and exceptions.
- [ ] Coverage matrix examines **each scenario across each path**, without inferring purely from tool presence.
- [ ] Situations where a layer malfunctions (timeouts, bypasses, misconfigurations, identity compromise, stale caches) are analyzed.
- [ ] Detective or backup layers are never confused with layers preventing unauthorized access.
- [ ] Shared dependencies and risks of multiple layers failing together from one policy/identity/config bug are reviewed.
- [ ] Service permissions, IAM, and data partitioning are verified with live effective permissions to constrain blast radius.
- [ ] Critical coverage cells have test evidence, date/env/owner; unproven items are marked `?`.
- [ ] Scenarios lacking controls have remediation actions, completion criteria, owners, and documented residual risks.
- [ ] Matrix and tests are updated when APIs, data flows, roles, services, policies, or infrastructure change.

## Conclusion

**Evaluating coverage of each layer** connects protection measures to **concrete threat scenarios, exact trust boundaries, and operational evidence**. Defense in depth adds value when layers play complementary roles, limit damage, and still protect assets if one layer fails. Threat–control matrices, testing alternative access paths, assessing shared dependencies, and remediation plans help engineering teams make grounded architectural decisions before deployment while upholding secure defaults, least privilege, and fail-secure error handling.
