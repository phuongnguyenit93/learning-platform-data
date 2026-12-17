# Relationship with Attack Surface and Threat Modeling

## Learning Objectives

After this lesson, you will be able to:

- Explain how **attack surface** and **threat modeling** differ and complement each other.
- Identify entry points, data flows, assets, privileges, and trust boundaries in a system design.
- Use threat modeling questions to turn an attack surface inventory into concrete attack scenarios.
- Propose design decisions aligned with **least privilege**, **secure by default**, **defense in depth**, and **failing securely**.
- Write test criteria to confirm that risk mitigations actually work.

## 1. Two Concepts Answering Two Related Questions

In secure design, protecting a system must begin **before writing and deploying most of the source code**. Architecture determines what is reachable, who can do what, where data flows, and how much damage a compromised component can cause.

**Attack surface** is the set of points and paths through which an actor can interact with a system or affect its state, data, or privileges. It includes both public and internal interfaces, APIs, file uploads, webhooks, queues, configurations, service identities, access permissions, and dependencies. A point **not directly exposed to the Internet** can still belong to the attack surface if an actor compromises an internal network or controls an integrated system.

**Threat modeling** is the structured activity of answering: what must the system protect, how does it operate, who could cause harm, what could go wrong, what are the consequences, and what design controls are needed? The output is not just a diagram or a list of bugs—it consists of **threat scenarios, control decisions, and corresponding verification**.

| Perspective | Attack Surface | Threat Modeling |
| --- | --- | --- |
| Core Question | *Where and through which paths can the system be acted upon?* | *Who can exploit that path, how, and what harm does it cause?* |
| Typical Inputs | Interfaces, assets, entry points, identities, configs, dependencies, data flows | Attack surface, architecture, trust boundaries, actors, assumptions, and protection goals |
| Typical Outputs | Attack surface inventory and exposure level | Threat scenarios, priority assessment, mitigations, residual risks, and test requirements |
| Question on Design Change | *Were any interaction paths added or removed?* | *Do the changed interaction paths create any new harm scenarios?* |

The two activities form a **feedback loop**: attack surface mapping feeds threat modeling; threat analysis uncovers missed entry points, paths, or privileges; protective decisions shrink or segment the attack surface; whenever the system changes, both are updated.

> **Important distinction:** Attack surface does not mean an existing vulnerability. A properly authorized endpoint is still part of the attack surface; a vulnerability is a specific weakness that allows a threat to materialize. A low endpoint count also does not prove a system is secure: one endpoint with administrative access over all data can be riskier than many endpoints reading only public data.

## 2. Viewing Attack Surface Through Flows, Privileges, and Boundaries

To inventory the attack surface thoroughly, do not merely count network ports or HTTP paths. Trace **data, behavior, and privileges** from outside the system into internal components.

| Surface Category | Examples to Examine | Design Questions |
| --- | --- | --- |
| Direct entry points | Login pages, REST/GraphQL APIs, admin portals, RPC, network protocols | Who can call them, is authentication required, and are operations constrained? |
| Untrusted input and content | JSON, URL parameters, uploaded files, partner imports, webhooks | Where is data validated, size-limited, authorized, and processed? |
| Internal and async flows | Message queues, background jobs, event buses, caches, inter-service calls | Who publishes messages, who consumes them, and is data re-verified? |
| Storage and data | Databases, object storage, backups, logs, data copies | Which identities can read/write, and are there unintended access paths? |
| Administration and ops | CI/CD, metrics ports, debug endpoints, secrets, machine accounts | Are privileges separated, networks restricted, and changes logged? |
| Dependencies and egress | SDKs, libraries, third-party services, outbound HTTP, DNS | If external parties fail or are controlled by attackers, how is the system impacted? |

Concepts used when sketching architecture:

- **Asset:** what must be protected, such as private documents, access keys, balance integrity, service availability.
- **Actor:** users, administrators, legitimate services, or malicious parties. Never assume an authenticated actor is trusted for every operation.
- **Entry point:** where a request or input arrives, such as `POST /documents`, a queue message, or a file parser.
- **Data flow:** how data moves between components, including requests, responses, files, messages, and processing outputs.
- **Trust boundary:** where data or privileges cross from a domain with one set of trust assumptions to another—e.g., browser → API, API → storage, service → external provider. Crossing requires appropriate authentication, validation, and authorization.
- **Privilege:** capability to perform actions; must be evaluated for both users and service identities, not just in the UI.

### Attack Surface Changes with Design

Consider a document-viewing feature. Option A lets browsers fetch directly from object storage via a public URL; Option B uses a private bucket and an API checking per-document permissions; Option C has the API issue a short-lived signed URL bound to the exact object and operation. All three have an attack surface, yet **access paths, control placement, and link-exposure risk** differ. A signed URL is also a temporary credential: anyone holding it can typically use it while valid, so lifetime, scope, log exposure, and storage policies all matter.

Attack surface reduction typically involves disabling unnecessary ports or features, keeping data stores private, isolating admin portals, separating service identities, narrowing object-level permissions, restricting egress, and reducing direct processing of risky inputs. **Closing an entry point** reduces exposure; **adding authorization** reduces exploitability across entry points that must remain open. These two decision types complement each other and are not interchangeable.

## 3. Workflow from Attack Surface to Threat Modeling

You can apply a short, iterative analysis cycle whenever adding features, altering data flows, or expanding permissions:

1. **Identify goals and assets.** State protected data/behaviors, confidentiality, integrity, and availability requirements, and environmental assumptions.
2. **Map architecture and data flows.** Show actors, processes, data stores, external systems, and trust boundaries. Mark background flows, error paths, and ops interfaces.
3. **Inventory the attack surface.** For each flow, identify inputs, who controls them, the receiving identity, privileges held by the process, and where side effects occur.
4. **Formulate threat scenarios.** Ask what happens if callers spoof identities, swap target objects, send malicious inputs, exhaust resources, cause dependency failures, or compromise a service identity.
5. **Assess and prioritize.** Consider likelihood based on exposure, exploitation difficulty, and existing controls; combine with asset impact and blast radius. Document assumptions rather than assigning baseless numeric scores.
6. **Make design decisions and create evidence.** Choose how to eliminate, reduce, isolate, or control attack paths; assign owners and write test criteria. Record residual risks if not yet mitigated.
7. **Update as the system evolves.** New APIs, new permission scopes, third-party integrations, or infrastructure changes can invalidate the initial model.

One prompting technique is **STRIDE**. It is a set of guiding questions, not an exhaustive checklist covering every risk:

| STRIDE | Meaning | Questions to Ask |
| --- | --- | --- |
| **S — Spoofing** | Impersonating identity | Can an attacker use forged tokens, messages, or service identities to gain trust? |
| **T — Tampering** | Unauthorized data modification | Can file contents, owner parameters, job state, or scan results be altered? |
| **R — Repudiation** | Denying actions | Do we lack reliable audit trails to investigate a read, deletion, or permission grant? |
| **I — Information disclosure** | Exposing information | Can someone read others' data, leak secrets in logs, or expose access URLs? |
| **D — Denial of service** | Disrupting service | Can CPU, memory, storage, queues, quotas, or downstream capacity be exhausted? |
| **E — Elevation of privilege** | Gaining higher privileges | Can a lower-privileged component perform actions of a higher-privileged role or service? |

Apply STRIDE to **each critical component, flow, and boundary**, supplemented by business-specific abuse cases. For instance, a money-transfer API must consider transaction limits and business fraud even if generic STRIDE prompts do not surface them fully.

## 4. End-to-End Example: Designing a Document Storage Service

Suppose an application lets users upload and view their documents. The API writes metadata to a database, files to private object storage, and enqueues a job for a worker to scan content before allowing downloads.

```mermaid
flowchart LR
    U["User / browser"] -->|"HTTPS: upload, view document"| A["Document API"]
    A -->|"SQL: metadata, owner, status"| D[("Metadata DB")]
    A -->|"SDK: write/read objects"| O[("Private object storage")]
    A -->|"Job: object ID to scan"| Q["Queue"]
    Q -->|"Job"| W["Scanning worker"]
    W -->|"Read object"| O
    W -->|"Scan result"| D
    A -->|"Authorized content"| U
```

**Assets:** document content, document–owner relationships, scan status, access tokens, API and worker availability.

**Notable boundaries:** (1) untrusted browser → API; (2) API → DB and storage via service identity; (3) API → queue → worker, where untrusted data is parsed by potentially vulnerable tools; (4) worker → object storage and DB. An internal network never removes the need for authentication, authorization, and data validation.

**Initial attack surface inventory:** upload endpoint, download/delete endpoints taking `documentId`, file-type and metadata parsing, session tokens, queue messages, file parsing libraries, service account identities, bucket policies, admin ports, and logs containing IDs or access URLs.

### From Entry Points to Actionable Scenarios

| Surface / Boundary | Threat Scenario | Design Decision | How to Verify |
| --- | --- | --- | --- |
| `GET /documents/{id}`; browser → API | User A guesses user B's `id` and reads B's document (object-level authorization flaw) | Every read checks permissions on the **specific object** for the authenticated identity; deny by default | Test A reading B's ID must fail; apply same check to downloads, previews, and deletes |
| `POST /documents`; upload input | Oversized files, abnormal formats, or malicious files exhaust resources or exploit parsers | Size/type limits, quotas, timeouts; isolated processing; document stays pending until checks pass | Test oversized files, malformed content, scan failures, and concurrent requests |
| Queue → worker | Spoofed or altered message causes worker to scan/read out-of-scope objects | Only authorized publishers may write to queue; validate structure, job–object link, and worker scope | Messages with out-of-scope objects or invalid states are rejected |
| API/worker → object storage | Service identity compromise exposes whole bucket or deletes everyone's files | Private bucket, least-privilege service identity, separate read/write/delete rights and object scopes | Attempting out-of-scope actions with worker identity must fail |
| Metadata / scan status | Unscanned or failed-scan files still served to users | Explicit state machine: `pending` → `clean` or `blocked`; only `clean` downloadable; failures stay unservable | Simulate worker timeout, missing results, and failed scans; API serves no content |
| Logs, metrics, and admin paths | Logs capture tokens/signed URLs; debug ports expose internal details | Strip sensitive data from logs; restrict log access; keep admin UIs off public networks | Inspect sample logs, test access from untrusted network zones |

Take the first row as a full analysis example:

1. **Asset:** contents of user B's private document.
2. **Entry point:** document read API accepting a client-controlled `documentId` parameter.
3. **Boundary:** user A is authenticated but lacks permission to read B's document. Session authentication **does not** prove access to every object.
4. **Scenario:** A uses IDs collected from links, logs, or sequential guessing to request B's document. If the API only checks login, data can leak.
5. **Control:** evaluate permissions for the *(principal, documentId)* pair on the server, applied uniformly across all read modes and related APIs, never accepting client-supplied `ownerId` as authority.
6. **Evidence:** negative tests with two users across multiple endpoints and signed-URL download paths; must deny unauthorized access, return no data, and reveal no sensitive error details.

If the application switches to issuing **signed URLs** for direct browser downloads, downloads bypass the API at fetch time. The threat model must be updated: check permissions before issuing the URL, bind the exact object/action/expiration, keep the URL out of logs or unintended sharing, and evaluate revocation capabilities while the URL remains valid. This illustrates how one architectural shift **changes both the attack surface and control placement**.

## 5. Translating Threat Modeling Results into Secure Design Principles

**Least privilege.** Permissions for users, APIs, workers, deployment pipelines, and ops tools should match only necessary actions. For instance, the worker only needs to read pending scan objects and write scan outcomes; it should not automatically hold permissions to delete buckets or manage user accounts. If an identity is compromised, the blast radius stays contained.

**Secure by default / default deny.** Newly uploaded documents are private and not yet distributable. New accounts or services do not automatically gain access to all users' data. Only explicitly permitted actions and relationships pass; controls must be enforced server-side.

**Defense in depth.** Do not place all protection on one layer. Combine gateway size limits, API authentication and authorization, storage policies, worker isolation, monitoring, and auditing. Each layer addresses a different failure mode; never treat an extra layer as an excuse to skip authorization in the application layer.

**Fail secure.** When the authorization system, scanning service, or verification mechanism fails, never transition into granting access. For example, if the scanning worker times out or returns indeterminate output, the document remains blocked and the system returns an appropriate error rather than serving it as safe. Balance availability via controlled retries, dead-letter queues, and monitored recovery paths.

**Attack surface reduction.** Remove unused endpoints, disable production debug modes, segment networks, protect admin interfaces, and restrict outbound connections. For workers reading untrusted files, consider process isolation, resource caps, filesystem restrictions, and network limits. Effective attack surface reduction usually comes from **restructuring privileges and flows** in the architecture, not merely adding input string filters.

These decisions trace back along a single chain:

```text
Assets to protect
  -> Entry points / flows / trust boundaries
  -> Threat scenarios and impact
  -> Architectural decisions and controls
  -> Tests, monitoring, and residual risk
```

## 6. Prioritizing and Tracing Decisions

Not every surface carries equal priority. A useful design review weighs **exposure level** (Internet, partner, internal), **actor control over inputs**, **privileges of the processing component**, **asset sensitivity**, **blast radius**, and **existing controls**. Being internal or authenticated only changes attack assumptions—it does not eliminate risk.

Qualitative assessment example in the document system:

| Scenario | Possible Impact | Priority Rationale | Mitigation Direction |
| --- | --- | --- | --- |
| Reading others' documents via ID | Mass personal data exposure | User-controlled input, frequently called API, sensitive asset | Prioritize object-level authorization before release |
| Worker has permission to delete entire store | Widespread data loss if worker compromised | High privilege relative to task needs and wide blast radius | Narrow worker permissions, isolate, and test policies |
| Internal metrics interface exposes non-sensitive stats | Limited operational info leakage depending on content | Lower exposure, though verify no secrets or admin routes present | Inventory data, restrict network and permissions, revisit priority |

A minimal threat modeling record should capture: **scenario**, **asset**, **assumptions**, **priority with rationale**, **controls and owner**, **test criteria**, and **residual risk**. Unmitigated risks require sign-off from an authorized owner and a review date. Never treat a filled-out STRIDE table as proof that the system is secure.

### Verifiable Completion Criteria

Instead of writing "the API is secure," provide actionable criteria:

- Account A cannot view, download, modify, or delete B's documents via any endpoint; the backend checks object permissions on every relevant request.
- Documents in `pending`, `blocked`, or indeterminate scan states cannot be downloaded, even when the worker errors, lags, or jobs are replayed.
- The worker identity cannot list, delete, or read objects outside its granted scope.
- The upload endpoint rejects oversized files, enforces resource limits, and logs errors without putting sensitive data into logs.
- Adding endpoints, file types, integrations, or changing service permissions triggers updating the flow diagram and related threat scenarios.

Depending on the system, verification may include negative functional tests, integration tests against real IAM policies, configuration reviews, load-limit tests, log inspections, and failure drills. Running automated vulnerability scanners alone cannot verify business-level authorization requirements.

## 7. Common Misconceptions

| Misconception | Accurate View |
| --- | --- |
| "We already have a WAF, so we don't need threat modeling." | A WAF can mitigate some malicious traffic patterns but lacks context on per-document access rights or business logic flaws. |
| "Internal APIs are not part of the attack surface." | Internal APIs still accept inputs and can be called via a compromised service, misrouted connection, or misconfigured permissions. |
| "Successful authentication means access to every object." | Authentication identifies who is calling; authorization decides what that identity can do with a specific object. |
| "No CVEs means no threats." | Abuse of legitimate privileges, flawed business logic, public storage configs, or broken trust boundaries create risk without any CVE. |
| "Threat modeling is done once at project kickoff." | Changes to APIs, data, roles, SDKs, and infrastructure change entry points, assumptions, and scenarios. |
| "Fewer endpoints automatically means safer." | Consider privileges, data sensitivity, reachability, and control strength; raw endpoint count alone is inconclusive. |

## 8. Short Practice Exercise

**Scenario:** The development team wants to add "share document via link" to the service above. Recipients can open the link without logging in.

Perform four tasks:

1. List new or altered attack surfaces.
2. Pick at least three harm scenarios and identify affected assets.
3. Propose architectural controls, prioritizing secure defaults and privilege limits.
4. Write at least two negative tests to confirm access boundaries.

**Reference solution:** New surfaces include link creation/revocation endpoints, link tokens, anonymous access endpoints, logs/referrers that may leak links, and expiration checks. Scenarios include guessing or leaking tokens, access after owner revocation, generating links for someone else's document, and serving unscanned files. Design can require authorized owners to create links, high-entropy random tokens, explicit lifetimes and scopes, server-side revocation, serving only documents in approved states, rate limiting, and avoiding logging tokens. Negative tests: user B cannot create a link for A's document; revoked or expired links no longer work, even when called directly. If using stateless signed URLs independent of revocation state, identify and document revocation limitations before finalizing the design.

## 9. Checklist for Design Reviews

- **Assets:** Are critical data, functions, and protection goals listed?
- **Diagrams:** Are actors, flows, data stores, background jobs, external components, and trust boundaries shown?
- **Attack surface:** Have entry points, service account rights, admin paths, dependencies, and outbound connections all been examined?
- **Scenarios:** For each critical path, have you asked who can exploit it, what inputs they control, and what harm results?
- **Design:** Have unnecessary paths been removed, privileges restricted, default deny enforced, layered controls added, and fail-secure error handling defined?
- **Verification:** Does every high-priority risk have corresponding tests or configuration evidence?
- **Operations:** Are owners, residual risks, and triggers to update the model on system change documented?

**Key takeaway:** Attack surface analysis identifies **where a system can be acted upon**; threat modeling clarifies **attack scenarios, consequences, and control choices**. Combining both during design grounds architectural decisions in evidence, reduces unnecessary privileges and exposure, and turns security assumptions into testable conditions before deployment.
