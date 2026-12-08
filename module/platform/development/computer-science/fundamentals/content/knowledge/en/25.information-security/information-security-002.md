# Threat Modeling, Attack Surface, and Trust Boundaries

> **Chapter:** Information Security  
> **Focus:** Learn how to think systematically about what needs protection, who can influence the system, where data travels, and where the system must verify rather than trust. This lesson connects modeling thinking to programming, operating systems, networks, databases, and service design.

Suppose a library application lets users search books, create loan records, and view their borrowing history. The team enables HTTPS, adds a login page, and concludes: "The application is secure." However, a member can modify `loan_id` in the URL to try reading someone else's loan; a cover-image service accepts URLs pointing to internal resources; or an access token appears in logs and gets viewed by unauthorized staff.

None of these problems is solved merely by saying "we use HTTPS." To find such risks proactively, we need **threat modeling**, an **attack surface** map, and a list of **trust boundaries**.

**Threat modeling is not imagining every scary scenario.** It is a structured process to answer: What does the system do? What can go wrong under a defined adversary model? What controls already protect it? What is missing? How do we verify and update the model?

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **assets to protect, threat actors, threat sources, vulnerabilities, exploits, impacts, and risks**.
2. Explain confidentiality, integrity, availability (**CIA**), along with requirements like authentication, authorization, traceability, and privacy.
3. Draw a **data flow diagram (DFD)** covering external entities, processes, data stores, and data flows.
4. Mark **trust boundaries** based on control authority, identity, data trustworthiness, and administrative scope—not IP addresses alone.
5. Enumerate the **attack surface** across APIs, forms, file uploads, webhooks, queues, databases, operational accounts, and the supply chain.
6. Use **STRIDE** as a threat-prompting method rather than treating its letters as automatic findings.
7. Write scenarios structured as **actor → capability/entry point → weakness → asset impact → controls**.
8. Assess and prioritize risks by impact, likelihood, exposure, and detectability, stating assumptions explicitly.
9. Distinguish **preventive, detective, mitigative, and recovery** controls.
10. Recognize common boundary-crossing bugs such as **BOLA/IDOR, injection, CSRF, SSRF, secret leaks, broken data authorization, and blindly trusting proxy headers**.
11. Understand defense in depth, least privilege, fail-safe defaults, separation of duties, and why "internal" does not mean "trusted."
12. Apply threat modeling to a multi-service library system and create a risk-driven testing and response plan.
13. Update the model when adding features, changing topology, switching vendors, updating policies, or discovering a false assumption.

## 2. Three Central Concepts

| Concept | Core Question | Example in the Library System |
| --- | --- | --- |
| **Threat model** | What needs protection, against which scenarios, under what assumptions? | "Member A must not read Member B's loans even if A guesses the ID." |
| **Attack surface** | At which points can an attacker introduce input or influence? | `GET /loans/{id}` endpoint, file upload, login, webhooks, DB permissions. |
| **Trust boundary** | From which domain to which domain do data/privileges cross, and what must be verified? | Browser → API; API → DB; service → storage; operator → production. |

These three concepts are **related but not identical**. An endpoint list is only part of the attack surface; drawing a trust boundary line does not automatically identify a vulnerability; a solid threat model links them all to assets, actors, assumptions, and controls.

### 2.1. A Brief Example

Consider a request:

```http
GET /api/v1/loans/LN-104 HTTP/1.1
Host: library.example.com
Authorization: Bearer <access-token>
```

Here:

- **Asset:** member loan details.
- **Attack surface:** loan-reading API and every input affecting its output.
- **Boundary:** untrusted client sending a request to an API with DB read privileges.
- **Threat:** an authenticated caller attempts to read someone else's loan.
- **Control:** the server verifies identity and authorization for **specifically loan LN-104** at an authoritative data source.
- **Verification:** test the same endpoint with an owner and a non-owner; results disclose no unauthorized data.

Checking only "is a token present?" **does not answer** who is permitted to access a specific resource.

## 3. From Information Security to Assets and Protection Goals

You cannot protect "everything" under an abstract definition. First list **assets** and the invariants they must preserve.

### 3.1. The CIA Triad

| Goal | Meaning | Examples to Protect |
| --- | --- | --- |
| **Confidentiality** | Information reaches only authorized subjects. | Borrowing history, member emails, access tokens. |
| **Integrity** | Data and state change only per valid rules. | Non-negative inventory, accurate loan ownership, logs protected from unauthorized edits. |
| **Availability** | Services and data remain usable when needed per commitment. | API accepts requests; DB has a recovery path after failures. |

### 3.2. Related Properties

- **Authentication:** verifying which user or service principal is calling.
- **Authorization:** checking what actions that principal may perform on which resources.
- **Accountability and auditability:** reliably linking significant actions to subjects per policy and trustworthy evidence.
- **Privacy:** limiting collection, use, sharing, and retention of personal data to legitimate purposes.
- **Safety and resilience:** minimizing harm upon error or attack and maintaining sound recovery paths.

**Encryption does not replace authorization**: an API can use perfect TLS and still return Member B's details to Account A due to broken permission logic.

### 3.3. Assets Are More Than Data

An asset inventory may include:

1. Business data: loan records, catalogs, stock levels.
2. Personal data: names, emails, phone numbers, and history.
3. Identities and secrets: password hashes, secrets, tokens, encryption keys.
4. Control authority: admin roles, deploy privileges, schema/backup modification rights.
5. Infrastructure: services, DBs, message brokers, DNS, object storage, CI/CD.
6. Decision correctness: verifying loan eligibility, preventing over-borrowing past stock.
7. Serving capacity: quotas, connection pools, workers, operational budgets.
8. Evidence: audit logs, reconciliation outputs, backups, and recovery keys.

### 3.4. Rating Asset Criticality

An exposed public cover image has minor impact; an exposed admin token can compromise multiple services. Both are "byte sequences," yet protection value **differs** because granted privileges and consequences differ.

Avoid marking every asset "Critical" without justification; doing so destroys prioritization.

## 4. Distinguishing Threat, Vulnerability, Attack, Impact, and Risk

These terms are frequently misused interchangeably.

| Term | Analytical Meaning | Example |
| --- | --- | --- |
| **Threat source/actor** | Entity or condition capable of causing harm. | Malicious user, compromised account, buggy component. |
| **Threat scenario** | How an adverse event could unfold. | Authenticated user attempts to read loans they do not own. |
| **Vulnerability** | Weakness enabling a scenario to cause harm. | Handler queries loan by ID without checking ownership. |
| **Attack / abuse** | Act of exploiting or misusing within actor capabilities. | Sending requests to read unauthorized resources. |
| **Impact** | Consequences if the scenario occurs. | Disclosure of private information. |
| **Risk** | Assessment of likelihood and consequence in context. | Prioritizing the authz fix due to high exposure and impact. |
| **Control / mitigation** | Measure reducing probability or impact. | Checking permissions in API and DB queries; audits, negative tests. |

**A threat is not necessarily a confirmed vulnerability.** Threat modeling often precedes finished code; it surfaces questions to resolve, after which testing and code inspection determine actual status.

### 4.1. Being More Specific Than "The API Is Insecure"

Vague statement:

> "The API could get hacked."

Actionable statement:

> "An authenticated user could tamper with `loan_id` in a loan lookup request; if the server checks only token validity without checking loan ownership, other members' borrowing data could be exposed. Enforce resource scoping against the caller's verified identity and add cross-account access tests."

### 4.2. Not Every Failure Is Malicious

An operator deploying wrong object storage permissions, a developer accidentally logging a token, or a broken dependency can all cause harm. Threat models should cover **operational mistakes and accidental actions** within analysis scope.

## 5. Defining System and Model Scope

An unscoped model easily turns into an endless worry list; an overly narrow model misses dangerous paths outside the API.

### 5.1. Minimum Context to Capture

Write a brief description:

```text
System: Library API, planned architecture version
Users: members, library staff, administrators
Features: book lookup, loan creation, view/close loans, image upload
Components: browser, API, DB, object store, notification worker
Environment: production + related operational infrastructure
Sensitive data: user IDs, emails, history, credentials
Success conditions: everyone views only authorized data;
  inventory stays non-negative; confirmed loans survive restarts
Initially out of scope: individual members' personal devices,
  provider physical facilities, except explicitly noted assumptions
```

"Out of scope" does not make risks vanish. It transparently records **what has not yet been assessed** and when to expand the model.

### 5.2. Recording Testable Assumptions

Examples:

- "All requests to Loan API pass through a gateway enforcing rate limits."
- "DB is unreachable directly from the public Internet."
- "Backend trusts identity headers only from a managed gateway."
- "Loans commit before the API returns success."

Each assumption needs a verification check: network config, integration tests, IAM inspection, transaction tests, or deployment observation.

### 5.3. Versioning and Events That Outdate the Model

Update the model whenever:

- Adding endpoints or account types.
- Switching supporting services or vendors.
- Changing auth/token models.
- Adding a message broker or file upload.
- Changing databases, storage, networking, CDN, or backup policies.
- Discovering a previously unexamined trust boundary.

A threat model is a **living architectural document**, not a one-time checkbox signed and forgotten.

## 6. Actors and Capabilities: Which "Adversary" Are We Considering?

A threat actor description is useful when stating **what they control**, not merely labeling them "hacker."

### 6.1. Actor Categories

| Actor | Capabilities to Consider | What Not to Assume Automatically |
| --- | --- | --- |
| Unauthenticated visitor | Sends public HTTP requests, modifies inputs and rate within capacity. | Does not hold admin tokens by default. |
| Authenticated member | Holds own token, uses member features, alters ID/path/body. | Does not hold access to other members by default. |
| Operations staff | Holds role-scoped backend/tooling permissions. | Does not hold full DB/secret access by default. |
| Compromised service account | Exercises credentials/permissions granted to that account. | Does not automatically hold root on every host. |
| Third-party component | Sends webhooks, files, messages, or responses per contract. | Payloads are not trusted merely because TLS succeeded. |
| Misconfiguration / automation bug | Can delete, expose, or miswrite data within granted privileges. | Not every incident comes from malice. |

### 6.2. Different Capabilities and Goals

Two actors calling the same public endpoint may pursue different aims: one probes unauthorized records, another tries overloading the service. Each drives distinct controls: **authorization** for data access, **bounded resources** for exhaustion scenarios.

### 6.3. Avoid Imagining an Omnipotent Adversary

If you assume the adversary already holds root everywhere, every private key, and backup write access, architectural controls become hard to compare. Set **realistic capabilities matching exposed surfaces**, noting explicitly when analyzing stronger actors.

## 7. Data Flow Diagrams (DFD) to Understand the System Before Assessment

A **Data Flow Diagram (DFD)** depicts where data enters, which processes handle it, where it rests, and how it exits.

An initial model typically includes:

- **External entities:** browsers, partner services, operators.
- **Processes:** API gateway, Loan service, Notification worker.
- **Data stores:** loan tables, object storage, message queues.
- **Data flows:** requests, responses, records, events, files, or control signals.

### 7.1. DFD for the Library System

```mermaid
flowchart LR
    U["Member via browser"] -->|"F1: HTTPS request"| G["P1: Gateway / API"]
    G -->|"F2: request with identity context"| L["P2: Loan service"]
    L -->|"F3: query / transaction"| DB[("D1: Loan database")]
    L -->|"F4: book lookup"| C["P3: Catalog service"]
    C -->|"F5: access images/metadata"| OS[("D2: Object storage")]
    L -->|"F6: post-commit event"| Q[("D3: Broker / outbox")]
    Q -->|"F7: notification"| N["P4: Notification worker"]
    N -->|"F8: notification API"| E["External email service"]
```

Labels P, D, and F are reference identifiers for analysis, not mandatory syntax across every DFD.

### 7.2. Flow Labels Must Name Concrete Data

Writing "API ↔ DB" is not enough. Ask:

| Flow | Notable Data | Protection Requirements |
| --- | --- | --- |
| F1 | Session cookie/token, book ID, loan read request. | TLS, auth, input limits, CSRF where applicable. |
| F2 | Identity context, request ID, business payload. | Trust only fields verified at the proper boundary. |
| F3 | Loan records, status, queries. | Least-privilege DB rights, transactions, audit, protection at rest. |
| F4 | Book ID, inventory details. | Verify response comes from authentic source and stays fresh enough. |
| F5 | Object key, image bytes. | Object permissions, type/size limits, no private bucket exposure. |
| F6–F7 | Event ID, loan ID, notification content. | Deduplication, producer/consumer auth, retention. |
| F8 | Email address and policy-permitted content. | Data protection, avoid leaking tokens, vendor management. |

### 7.3. DFDs Are Not Detailed Deployment Diagrams

DFDs capture **data and processing**, whereas deployment diagrams show hosts, zones, containers, and infrastructure. Use both when locating network/IAM controls without cramming every infrastructure detail onto one diagram.

### 7.4. Return Paths Matter Too

Validating an incoming request does not guarantee responses leak nothing. Inspect:

- Response bodies.
- Error messages.
- HTTP headers and cache policies.
- Emitted logs, traces, and metrics.
- Download URLs and redirects.

For example, an API returning `403` correctly while dumping the denied record's entire profile into unprotected logs still creates confidentiality risk.

## 8. Trust Boundaries: Where Assumptions About Data and Privilege Change

A **trust boundary** separates two zones or components with **different trust levels, control authority, or authentication policies**. Crossing it requires corresponding verification checks.

### 8.1. Example Zoning

```text
┌────────────────────────────────────────────────────────────┐
│ Zone A — User device/context                               │
│   Browser, cookie storage, user inputs                     │
└─────────────────────────┬──────────────────────────────────┘
                          │ B1 — across public network
┌─────────────────────────▼──────────────────────────────────┐
│ Zone B — Edge / Gateway                                    │
│   TLS termination, routing, rate limiting, configured auth │
└─────────────────────────┬──────────────────────────────────┘
                          │ B2 — gateway → application service
┌─────────────────────────▼──────────────────────────────────┐
│ Zone C — Application services                              │
│   Loan service, Catalog service, Notification worker       │
└──────────────┬────────────────────────────┬────────────────┘
               │ B3 — service → DB          │ B4 — external egress
┌──────────────▼─────────────────┐  ┌───────▼─────────────────┐
│ Zone D — Privileged data tier  │  │ Zone E — Email provider │
│   DB, object store, secrets    │  │ and external partners   │
└────────────────────────────────┘  └─────────────────────────┘
```

This diagram shows **logical partitioning**. One VPC or Kubernetes cluster can still contain multiple trust boundaries; two processes on the same node do not automatically share privileges.

### 8.2. Questions to Ask at Every Boundary Crossing

1. **Who is the caller?** Where was identity verified?
2. **What data crosses?** Which fields are externally controlled?
3. **What may the caller do?** Permissions by role, object, state, and tenant?
4. **Is the channel protected?** TLS, service identity, network segmentation?
5. **Is content checked?** Schema, encoding, size, business invariants?
6. **Can replay/duplication happen?** Idempotency, nonces, timestamps per protocol?
7. **What happens on failure?** Fail closed/open per policy, rollback/compensation, audit?
8. **What can outputs reveal?** Error bodies, logs, caches, redirects, and metadata?

### 8.3. B1: Browser → Gateway

The browser is user-controlled:

- Users can alter URLs, query strings, JSON payloads, and many headers.
- Users can replay requests.
- Users can swap the browser for custom clients.
- Users can probe IDs they do not own.

Thus, JavaScript UI validation improves UX only; **the server must re-check** security and business rules.

### 8.4. B2: Gateway → Loan Service

The gateway may validate tokens and attach user context. Loan service must know **why that context is trustworthy**: authenticated channel, authorized proxy, untrusted client headers stripped/overwritten, and consistent policy.

If clients can hit Loan service directly and send `X-User-Id: admin`, "gateway authentication" fails to protect that bypass path.

### 8.5. B3: Service → Database

Loan service holds credentials reading/writing tables. This is a major authority boundary:

- Queries require parameter binding.
- DB accounts carry only needed privileges.
- Records are selected/updated scoped by user/tenant and invariants.
- Transactions wrap coupled updates.
- Secrets and connection strings follow rotation and management policy.

### 8.6. B4: Service → External Partners

Sending emails/webhooks or calling vendor APIs moves data outside organization-managed infrastructure. Govern sharing purpose, outbound fields, vendor permissions, TLS, secrets, retries, rate limits, logs, and incident handling.

### 8.7. Boundaries Are Not Just Network Cables

Other examples:

- An app reading and parsing user-uploaded files.
- A third-party plugin loaded inside a privileged process.
- A CI workflow running pull requests from untrusted contributors.
- A process reading configs/secrets from environment variables.
- An engineer temporarily escalating privileges to fix production.

All can be **trust boundaries** even when traffic never touches the public Internet.

### 8.8. Trust Boundaries Are Not Absolute Walls

Network segmentation, sandboxes, and RBAC limit blast radius, yet never prove a boundary is unbreachable. Document **assumed controls**, verification methods, and residual risk.

## 9. Attack Surface: Looking at What Can Be Influenced

The **attack surface** spans every point accepting inputs, actions, data, or interactions from actors per their capabilities—including indirect paths through dependencies and admin workflows.

### 9.1. External Attack Surface

- Public HTTP/HTTPS endpoints.
- Login, account recovery, and upload forms.
- Redirect URLs, callbacks, webhook receivers.
- DNS/TLS/proxy configs.
- Exposed API docs and unprotected endpoints.
- Public file/object download URLs.

### 9.2. Internal Attack Surface

- Internal RPC/HTTP APIs.
- Database users and app-generated SQL.
- Message queue topics and consumer handlers.
- Caches, search indices, and job schedulers.
- Admin dashboards, metrics/debug endpoints.
- Filesystems, Unix sockets, IPC, and secret mounts.

### 9.3. Build and Deployment Surface

- Source repositories and merge permissions.
- CI/CD pipelines, build runners, artifact registries.
- Dependencies, package managers, base container images.
- Infrastructure-as-code and deployment permissions.
- Secrets in environments, logs, or workflows.
- Backup/restore tooling and operational accounts.

A service exposing zero public TCP ports can still be impacted via **compromised dependencies, webhooks, files, or privileged accounts**.

### 9.4. Entry Point Differs from the Full Attack Path

`POST /upload` is an **entry point**. Yet a scenario can flow along:

```text
Upload file -> parser -> object storage -> public download -> another user's browser
```

Missing controls at any stage create consequences outside the upload handler itself. Model the **full downstream data path**, not only the HTTP door.

### 9.5. Fewer Endpoints Do Not Automatically Mean Less Risk

Merging ten actions into one `POST /execute` endpoint eliminates neither those ten capabilities nor their side effects. What matters is **exposed capabilities and controls**, not URL counts.

### 9.6. Attack Surface Inventory Table

| Touchpoint | Who Can Reach It? | Involved Data / Privileges | Expected Controls |
| --- | --- | --- | --- |
| `POST /login` | Unauthenticated users. | Credentials, sessions. | Anti-enumeration, attempt limits, auth/monitoring. |
| `GET /loans/{id}` | Authenticated members. | Loan history. | BOLA / object-level authorization. |
| `POST /upload-cover` | Authorized staff. | Files, storage, parsers. | Type/size checks, policy scanning, isolated parsing, object permissions. |
| `POST /webhooks/provider` | Partners sending callbacks. | Events and order state. | Signature/identity verification, anti-replay, deduplication. |
| Internal member API | Selected services. | Member profiles. | Service auth, authz, network policy, schema checks. |
| DB connection | Loan service, admin jobs. | All permitted tables. | Least-privilege DB roles, audit, credential rotation. |
| CI deploy workflow | Contributors/build runners. | Artifacts and production access. | Reviews, permission separation, secret boundaries, provenance. |
| Backup storage | Backup service, recovery staff. | Sensitive data copies. | Encryption/key management, immutability/policy, access reviews. |

### 9.7. Attack Surfaces Shift Over Time

Temporarily enabling a debug route, flipping a bucket public, or routing an internal API through a new ingress changes the attack surface. Maintain an **asset/endpoint inventory and change reviews**, not just a one-time launch audit.

## 10. Data Flows and "Taint": What Is Still Untrusted?

Client-supplied input stays **caller-controlled data** until validated for its intended use. This applies equally to:

- A `book_id` string.
- `loan_id` in the URL.
- Upload filenames or metadata.
- HTTP headers.
- JSON from partner APIs.
- Messages sitting in a broker.
- Data read back from a DB that originated from users.

### 10.1. Type and Context Validation

Example:

```python
import re


BOOK_ID_PATTERN = re.compile(r"BK-[0-9]{1,8}\Z")


def validate_book_id(value: object) -> str:
    if not isinstance(value, str) or BOOK_ID_PATTERN.fullmatch(value) is None:
        raise ValueError("Invalid book_id")
    return value


assert validate_book_id("BK-127") == "BK-127"
```

This illustrates **format rules** for an ID in a hypothetical system. It does not check borrowing permission, whether the book exists, or whether any other input is safe.

### 10.2. Validation Does Not Mean Stripping All Special Characters

People's names and book titles validly include Vietnamese diacritics, apostrophes, or Unicode. Deleting every quote mark to "stop SQL injection" corrupts valid data while failing to replace **SQL parameterization**.

### 10.3. Encode at the Output Sink

The same string may enter HTML, SQL, shells, URLs, JSON, or logs. Each context has **distinct syntax rules**; apply controls matching the destination:

- SQL: parameter binding and DB permissions.
- HTML: context-aware output encoding/sanitization.
- Shell: avoid string-concatenated commands; use argument-array APIs properly.
- URL: component-wise parsing/encoding and egress allowlists when server fetches URLs.
- Log: structured logging/escaping and minimizing sensitive data.

**No universal `sanitize()` function makes every context safe.**

### 10.4. Data Stored in the DB Can Still Carry Untrusted Payloads

If a user-submitted book title is saved in the DB and later rendered in HTML, it still requires **HTML-context encoding**. Passing through the DB does not automatically make data trusted.

### 10.5. Data Provenance

When a backend receives `member_id`:

- Was it derived from a verified token?
- Read from a gateway-signed/verified header?
- Or supplied by the caller in the body?

Two identically named fields can carry **different origins and trust levels**. Trust boundary diagrams should document **provenance** and verification rules.

## 11. Adding Permission and Secret Boundaries to Diagrams

A technical DFD is incomplete without marking **who is allowed to do what**.

### 11.1. Responsibility Matrix

| Subject | Read book metadata | Read own loans | Read all loans | Create loan | Change DB schema |
| --- | --- | --- | --- | --- | --- |
| Unauthenticated visitor | Yes, public data. | No. | No. | No. | No. |
| Member | Yes. | Yes, by owner. | No. | Conditionally. | No. |
| Library staff | Yes. | Per work policy. | Within delegated scope. | Per policy. | Not by default. |
| Loan service identity | As needed. | Per service contract. | Per designed business role. | Via proper transaction. | No. |
| DB migration job | Not via web API. | Not by default. | Task-dependent. | Not by default. | Yes, during authorized maintenance. |

This matrix is an **example policy**, tailored to application needs. Roles must never inherit every right just for being "internal."

### 11.2. DB Accounts Must Not Be Superuser

Loan service reads/writes loan tables, yet needs neither `DROP DATABASE`, role management, nor secret-table reads. Narrowing DB rights limits blast radius if the API leaks credentials or breaks authorization.

### 11.3. Which Boundaries Do Secrets Cross?

```text
Secret manager -> Workload identity -> Application -> DB/API connections
```

Ask: can secrets land in source code, build logs, crash dumps, environment variables, debug endpoints, or backups? Which **process/service identities** may read them, and can rotation and revocation execute cleanly?

### 11.4. Admin Paths Are High-Impact Attack Surfaces

An internal admin console may edit thousands of records. Even with few users, compromise carries massive impact. Consider **strict authorization, phishing-resistant MFA, session controls, auditing, and four-eyes approval** proportional to risk.

### 11.5. Marking Boundaries Where Authority Changes

For example, when Loan service inserts a DB row:

```text
Request payload (caller-controlled)
    |
    v
Schema validation
    |
    v
Authenticated identity + object-level authorization
    |
    v
Business invariant / transaction
    |
    v
Database write with scoped role
```

This is a **responsibility chain**; real code may combine or re-verify steps per transaction. The core principle is never forwarding unverified data or privileges directly into privileged actions.

## 12. STRIDE: Six Categories of Threat Questions

**STRIDE** prompts targeted questions when inspecting DFD components and flows:

| Letter | Threat Category | Guiding Question |
| --- | --- | --- |
| **S — Spoofing** | Identity impersonation. | Can a caller make the system believe they are another user or service? |
| **T — Tampering** | Unauthorized modification. | Can data, requests, or records be altered outside authorized rules? |
| **R — Repudiation** | Denying actions. | Is there trustworthy evidence tying critical actions to an actor? |
| **I — Information disclosure** | Data exposure. | Can private data reach an unauthorized party? |
| **D — Denial of service** | Service disruption. | Can an actor exhaust or block resources so legitimate users cannot use them? |
| **E — Elevation of privilege** | Privilege escalation. | Can an account/process perform actions beyond granted privileges? |

### 12.1. STRIDE Is Not Six Guaranteed Vulnerabilities

Asking Spoofing against an API with strong authentication and token checks may yield **"appropriate control already present."** The goal is testing assumptions and risks, not checking off all six STRIDE labels on every endpoint.

### 12.2. Spoofing — Impersonating Identity

Examples:

- Client sends `X-User-Id: admin` and the server trusts it unverified.
- Service A calls Service B using a token missing strict audience checks.
- A service connects to a spoofed endpoint without validating TLS hostnames.

**Controls:** user and service authentication, issuer/audience/expiry token validation, policy-driven TLS/mTLS, and never trusting self-asserted request identities.

### 12.3. Tampering — Altering Data

Examples:

- User alters `book_id`, `loan_id`, or `borrower_id` to act outside rights.
- Over-privileged actor reverts `RETURNED` status back to `OPEN` improperly.
- Message events replayed/altered across an unprotected component.

**Controls:** object-level authorization, schema validation, transactions/constraints, integrity protection, DB permission policies, and event provenance checks.

### 12.4. Repudiation — Missing Action Evidence

Example: a staff member deletes a loan and denies it while logs lack reliable identity, timestamps, or action IDs.

**Controls:** minimum required audit events, verified actor identity, tamper-resistant logging, and review processes. Audits aid investigation yet **cannot guarantee every conclusion** if logs omit fields or identity sources were flawed.

### 12.5. Information Disclosure — Data Leaks

Examples:

- Returning Member B's profile to Member A.
- Printing bearer tokens in error responses or logs.
- Making a bucket with private reports public.
- Shared cache serving one user's private payload to another.

**Controls:** authorization, data classification, minimal responses, secret redaction, IAM, cache isolation, and public-exposure checks.

### 12.6. Denial of Service — Availability Loss

Examples:

- Unbounded file uploads exhausting RAM or disk.
- Repeatedly triggering expensive CPU/DB queries.
- Retry storms pushing a slow dependency into collapse.

**Controls:** quotas, rate limits, bounded queues, resource budgets, timeouts, backpressure, circuit breakers, capacity planning, and monitoring. A WAF helps at the edge but never replaces backend limits.

### 12.7. Elevation of Privilege — Exceeding Granted Rights

Examples:

- Regular member invokes an admin API because the handler only checks login status.
- Compromised service uses DB credentials with `DROP TABLE` rights.
- CI script executes untrusted input with production deploy tokens.

**Controls:** least privilege, role separation, server-side authorization, IAM reviews, environment isolation, and restricted pipeline credentials.

### 12.8. Asking STRIDE Across DFD Elements

| Element | Priority Questions |
| --- | --- |
| External entity/client | Can identity be spoofed or malicious input injected? |
| Process/API | Can privileges be bypassed, logic abused, or resources exhausted? |
| Data flow | Can traffic be altered, read, replayed, forged, or dropped in transit? |
| Data store | Who can read/edit/delete, and do integrity and availability hold? |
| Trust boundary | What must be verified when data or authority crosses domains? |

STRIDE generates **structured questions**; confirming vulnerabilities requires inspecting architecture, configs, code, or running tests.

## 13. Walking the DFD Component by Component, Not Just Vulnerability Names

A practical method walks each DFD element with targeted STRIDE questions.

### 13.1. Example: Browser → API Flow

| Category | Targeted Question | Evidence to Look For |
| --- | --- | --- |
| S | Are token issuer, audience, expiry, and signature strictly verified? | Auth middleware config and negative tests. |
| T | Can clients alter borrower fields or loan status directly? | Handler code, schemas, transactions, permission tests. |
| R | Are loan creations/deletions captured in audit events? | Audit schema, log write protections, trace tests. |
| I | Can responses, errors, or caches leak unauthorized data? | Cross-user tests, cache keys/headers. |
| D | Are payload size, request rates, and processing duration capped? | Rate limits, quotas, load tests. |
| E | Can a member token call staff-only functions? | RBAC/ABAC policies, route authorization tests. |

### 13.2. Example: Loan API → DB Flow

Go beyond asking "does the DB have a password?":

- What privileges does the Loan service DB role hold?
- Are SQL queries parameterized?
- Do queries filter by owner/tenant wherever required?
- Do coupled updates run inside transactions?
- How do DB secrets travel, and are they kept out of logs?
- Do backups, exports, and replicas share equivalent protections?
- Does the DB limit connections, CPU, disk, and long-running queries?

### 13.3. Example: Broker → Consumer

- Are producer identities authenticated and authorized per topic?
- Can messages be replayed or delivered twice?
- Does the consumer verify schema, version, and authorization?
- Do events carry unnecessary personal data?
- What are message retention and dead-letter policies?
- How does the consumer handle broker overload and recover?

### 13.4. Example: CI → Production

- Who can edit pipeline definitions?
- Can external pull requests execute code with access to production secrets?
- Are deployed artifacts traced to reviewed commits/builds?
- Do users permitted to run tests automatically hold deploy rights?
- Are audits and post-incident token revocation in place?

A threat model covering **HTTP endpoints only** misses deployment boundaries whose blast radius can surpass public APIs.

## 14. Writing Threat Scenarios Consistently

A review-ready **threat scenario** should capture:

```text
ID:
Asset:
Actor / capability:
Entry point:
Boundary crossed:
Assumption or weakness:
Impact path:
Consequence:
Existing controls:
Proposed treatment:
Verification method:
Residual risk / owner:
```

### 14.1. Example T-01 — Unauthorized Loan Lookup

**Asset:** private borrowing history. **Actor:** valid member who does not own the loan. **Entry point:** `GET /api/v1/loans/{loan_id}`. **Boundary:** client request entering API with DB query rights.

**Assumed weakness:** handler verifies only token validity, then fetches the record by `loan_id` without checking owner/tenant. **Consequence:** exposure of another member's loan.

**Proposed controls:** extract identity from verified auth results, enforce object-level policy, and query by `loan_id` plus owner/tenant at the authoritative store; add negative two-user tests.

### 14.2. Example T-02 — Resource-Exhausting Uploads

**Asset:** API availability and storage capacity. **Actor:** anyone reaching the upload endpoint. **Entry point:** upload body/file.

**Assumed weakness:** service accepts unbounded payloads, buffering everything into RAM or decompressing without quotas. **Consequence:** RAM/disk exhaustion degrading service for legitimate users.

**Proposed controls:** enforce size limits before/during streaming, streaming quotas, time/resource bounds, policy-driven file checks, isolated workers, and error-rate monitoring.

### 14.3. Example T-03 — Credentials Leaked in Logs

**Asset:** user access tokens. **Actor:** log viewers lacking access to user data, or misconfigured log consumers.

**Assumed weakness:** application dumps the raw `Authorization` header on errors. **Consequence:** tokens can be replayed while still valid.

**Proposed controls:** never log credentials, allowlist/redact log fields, restrict log access, enforce short TTLs, add revoke/rotate flows, and test log fixtures to verify tokens never appear.

### 14.4. Example T-04 — Spoofed Event Source

**Asset:** notification state and audits. **Actor:** a service holding broader broker privileges than needed.

**Assumed weakness:** any producer can publish `LoanReturned` to a sensitive topic; consumers skip producer/schema checks. **Consequence:** downstream trusts falsified data.

**Proposed controls:** per-topic producer permissions, service auth, schema validation, source/event-type authorization, and contract deduplication/sequencing.

### 14.5. Scenarios Must State Testable Conditions

"Attackers can access the database" is too vague. "Loan service's DB account can `SELECT` from `staff_secrets` despite no business need" points to concrete evidence: **IAM/GRANT/role definitions** you can verify and fix.

## 15. Assessing and Prioritizing Risks Without Feigning Precision

Good modeling surfaces many scenarios. Not all share the same fix order. Use an assessment method with **explicit criteria and assumptions**.

### 15.1. Simple Matrix

An introductory approach:

- **Impact:** severity of consequence if realized.
- **Likelihood:** plausibility considering exploitability, exposure, and prerequisites.

```text
                   Likelihood
                Low    Medium    High
Impact High     Med    High      Very High
       Medium   Low    Med       High
       Low      Low    Low       Med
```

This is a **reference matrix**, not an exact probability formula or substitute for formal risk assessment. Organizations must align on what "high," "medium," and "low" mean.

### 15.2. Factors Influencing Likelihood

- Is the surface exposed on the public Internet?
- Does it require an account and elevated roles?
- Does evidence confirm the weakness exists?
- Are multiple independent controls in place?
- Are preconditions rare or easily satisfied?
- Can it be detected/halted before major harm?
- Has similar abuse been seen in comparable systems or reliable logs?

Do not rate likelihood low merely because "no attack was seen yet" if logging/monitoring lacks visibility.

### 15.3. Factors Influencing Impact

- Sensitivity and record volume.
- Business, financial, or legal consequences in context.
- Scope of privileges obtainable.
- Outage severity or recovery cost.
- Potential lateral spread to other systems.
- Ability to purge/recover data and revoke credentials.

A production token with deploy privileges may carry higher impact than a defaced public image due to its broader reach.

### 15.4. Risk ≠ Raw CVE Severity

A library carrying a High-severity CVE does not automatically mean **your application** faces identical live risk: weigh library version, reachable code paths, exposure, exploit prerequisites, and compensating controls.

Conversely, a **custom authorization bug** written in-house can be critical even with no CVE ID.

### 15.5. Prioritizing by Risk Reduction Effectiveness

Example order:

1. Fix missing ownership checks on a public endpoint leaking profiles.
2. Revoke a high-privilege token exposed in logs.
3. Bound upload sizes exhausting RAM.
4. Enrich audit completeness for a rarely executed action.

Real ordering demands live evidence; this illustrates prioritizing **actual risk**, not a rigid fixed ranking.

### 15.6. Risk Register

| ID | Scenario | Impact | Assumed Likelihood | Action / Owner | Status |
| --- | --- | --- | --- | --- | --- |
| T-01 | Reading unauthorized loans. | High | Medium | Loan team: owner check + tests. | Needs verification. |
| T-02 | Unbounded upload exhausting RAM. | High | Medium | API team: quotas/streaming. | Needs config check. |
| T-03 | Token appearing in logs. | High | Low–Medium | Platform: redaction + revoke plan. | Needs audit. |
| T-04 | Spoofed event via broker. | Medium–High | Low–Medium | Messaging: producer ACL + validation. | Needs review. |

Table ratings are **hypothetical for this exercise**, not findings about any real system.

### 15.7. Residual Risk

Even after controls, some risk remains. Rate limiting lowers common floods without stopping every DDoS scale. Record:

- Which controls are deployed and verified.
- Which scenarios can still occur.
- Who holds authority to accept/adjust remaining risk.
- When to re-evaluate.

Never cite "we have a WAF" or "it's encrypted" as proof residual risk equals zero.

## 16. Control Categories and Defense in Depth

**Defense in depth** layers controls so a single failure does not automatically yield maximum impact. Layers should **provide genuinely independent protection**, not duplicate the same flawed assumption.

### 16.1. Preventive

- Authentication and authorization.
- Context-aware input validation and output encoding.
- TLS, secrets management, and scoped credentials.
- Least privilege / IAM / network policies.
- Transactions and constraints enforcing invariants.
- Rate limits, bounded queues, and resource quotas.

### 16.2. Detective

- Protected audit logs with appropriate retention.
- Metrics on auth errors, denied requests, and abnormal load.
- Alerts on privilege changes, public storage, and secret reads.
- Security testing and dependency scanning with triage workflows.
- Integrity monitoring where needed.

### 16.3. Responsive and Recovery

- Revoking/rotating leaked secrets.
- Temporarily blocking/restricting compromised routes or accounts per policy.
- Restoring data from tested backups.
- Isolating services and investigating via logs.
- Rolling back deployments or running controlled data-repair migrations.

### 16.4. Three-Layer Example for Reading a Loan

```text
Client holding access token
    |
    v
Gateway validates token / rate limits
    |
    v
Loan API checks authorization for loan_id
    |
    v
DB query scopes by owner/tenant
    |
    v
Response returns permitted fields only
    |
    v
Audit access per policy
```

If the gateway misses a condition, resource authorization still holds at Loan API. If a handler errs when selecting rows, DB-level policies or scoped queries **can reduce impact** when properly designed and verified. Audits aid detection without **replacing access blocking**.

### 16.5. Fail-Safe Defaults

If the app cannot verify loan permissions due to an identity outage, default behavior must follow **defined safety policy**, normally denying access to sensitive records.

Not every failure requires halting the whole site: public book metadata pages can remain available during a login outage. Policy must specify where to **fail closed** versus gracefully degrade.

### 16.6. Every Control Needs an Owner and Verification

Writing "will add rate limiting" is not enough. Specify:

- Applied at gateway, service, or both?
- Keyed by IP, account, token, tenant, or resource key?
- Separate caps for upload sizes and heavy queries?
- What response is returned when tripped, and are metrics/logs emitted?
- Can internal routes bypass it?

Never assign controls to an **imaginary layer** lacking clear ownership and test proof.

## 17. Authentication and Authorization Are Two Separate Gates

**Authentication** answers "Who is calling?" **Authorization** answers "What actions may that identity perform on which resources under what conditions?"

### 17.1. Valid Login Does Not Grant Access to Every Loan

An unguarded API:

```python
def get_loan_unsafe(db, loan_id: str, current_user):
    # current_user only proves the caller authenticated.
    return db.find_loan_by_id(loan_id)  # Missing ownership check!
```

This function **illustrates the flaw**, not recommended code. If records hold private details, any logged-in caller can supply another ID and receive unauthorized data.

A stronger design:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Principal:
    user_id: str
    tenant_id: str


def get_own_loan(conn, principal: Principal, loan_id: str):
    # principal must come from trusted AUTH verification, never request body.
    return conn.execute(
        """
        SELECT loan_id, book_id, status
        FROM loans
        WHERE loan_id = ? AND borrower_id = ? AND tenant_id = ?
        """,
        (loan_id, principal.user_id, principal.tenant_id),
    ).fetchone()
```

This example:

- Uses parameterized SQL instead of concatenating input into SQL.
- Scopes records by **loan_id, borrower, and tenant** in the query.
- Returns only contract-permitted fields.
- Refuses client-supplied user IDs for `principal`.

Production use also needs consistent not-found/forbidden responses, matching DB schemas, staff role checks, auditing, and covering all alternate read paths.

### 17.2. BOLA/IDOR

**Broken Object Level Authorization (BOLA)** describes APIs failing to verify permission on **specific objects**. **Insecure Direct Object Reference (IDOR)** refers similarly to unprotected direct object references.

An unguessable ID **does not replace object-level authorization**. UUIDs must never substitute for access control merely because they are long and hard to guess.

### 17.3. Function-Level vs. Object-Level

Two distinct checks:

- **Function-level:** may a normal member call `DELETE /admin/users/{id}`?
- **Object-level:** may Member A read `/loans/LN-104` when it belongs to Member B?

Checking only the "member" role in controllers misses per-record ownership; checking only DB ownership does not block members from calling admin endpoints.

### 17.4. Multi-Tenant Boundaries

Systems serving multiple libraries/branches as isolated tenants must enforce tenant boundaries across **every isolated data access**. Filtering only by `loan_id` without tenant can leak records across organizations.

Depending on the DB, row-level security or separate databases may help, though policy tests and migration/admin governance remain essential.

### 17.5. Permission Drift

A user authorized yesterday may have been revoked today. Access tokens, permission caches, and sessions expire on different schedules. Models must define **required permission freshness**, revocation paths, and whether sensitive actions require re-verification.

### 17.6. Least Privilege

A book-browsing app needs no permission to edit production IAM configs. A notification worker may read names and emails to deliver alerts without needing full borrowing histories or payment tables.

Wider privileges yield larger **blast radius** if credentials leak.

### 17.7. Authorization Must Run at the Authoritative Source

Hiding a "Delete" button in the UI only hides UI controls. If the server still allows calling the delete endpoint directly, permissions remain unprotected. Enforce policy at the server/API/DB executing side effects.

## 18. Injection: Data Entering a Command Language

A dangerous boundary appears when **caller-controlled data** enters a parser expecting **command syntax**: SQL, shell, templates, HTML, query languages.

### 18.1. SQL Injection Is a Data-vs.-Syntax Boundary Failure

Risky pattern:

```python
def query_by_book_unsafe(conn, book_id: str):
    # DO NOT use: input concatenated directly into SQL syntax.
    sql = "SELECT * FROM books WHERE book_id = '" + book_id + "'"
    return conn.execute(sql).fetchall()
```

Safer pattern:

```python
def query_by_book(conn, book_id: str):
    return conn.execute(
        "SELECT book_id, title FROM books WHERE book_id = ?",
        (book_id,),
    ).fetchall()
```

**Parameter binding** places input strictly in value positions so parsers never interpret it as SQL syntax. Still verify DB roles, schemas, query bounds, and authorization logic.

### 18.2. Parameter Binding Does Not Replace All Validation

A 100 MB `book_id` string won't trigger SQL injection when bound as a parameter, yet still consumes needless resources. Enforce length, type, and domain checks.

### 18.3. SQL Identifiers Differ from SQL Values

Placeholders work for **values**, not arbitrarily substituting table names, column names, or SQL keywords.

If an API allows sorting, map the caller's choice through an **allowlist of valid columns** in code rather than interpolating an unchecked `sort` string into SQL.

### 18.4. Command Injection

When invoking external programs, avoid concatenating inputs into shell commands. Prefer high-level libraries when available; if spawning subprocesses, pass **argument arrays** via safe APIs without invoking shells, running under least privilege.

### 18.5. Templates and HTML Output

A string from the DB may hold HTML-significant characters. When rendering it, apply escaping/encoding suited to the **HTML context** and framework; never treat user-supplied strings as trusted HTML.

Avoid custom "strip `<` filters" pretending to cover URLs, CSS, JavaScript, and HTML attributes uniformly.

### 18.6. Source-to-Sink Reference Table

| Source | Sink | Appropriate Controls |
| --- | --- | --- |
| `book_id` from query/body | SQL query values | Parameter binding + validation + authz. |
| `sort_by` from URL | Column name / order clause | Code-defined allowlist mapping. |
| Upload filename | Filesystem path | Server-generated ID, path normalization/confinement. |
| User-entered book title | HTML template | Context-specific output encoding. |
| User-supplied option | Shell command | Avoid shells; use argument arrays and allowlists. |
| Webhook data | DB update | Source auth, schema checks, event permissions, idempotency. |

### 18.7. Taint Tracking as a Questioning Habit

Ask "Which data does the caller control?" then trace "Where is it consumed with higher privilege?" This applies **source → transformation → sink** thinking.

Validation at one stage never guarantees safety at another sink. A valid book ID string can still be unsafe inside a file path, HTML block, or shell call.

## 19. Browser-Specific Boundaries: XSS, CSRF, and CORS

Browsers enforce their own security model, so web threat modeling must separate **page origins**, **cookies**, **script execution**, and **server authority**.

### 19.1. XSS: Untrusted Code Running in Browser Context

If an app inserts user-submitted book descriptions into HTML as trusted markup, browsers may interpret parts of the payload as executable code or markup.

Context-appropriate controls:

- Auto-escaping template engines for plain text.
- Never feeding user input into dangerous HTML/JS/CSS sinks.
- Sanitizing rich HTML using well-maintained libraries and strict policies.
- Content Security Policy (CSP) as defense in depth.
- Checking access rules and keeping sensitive tokens out of places JavaScript shouldn't read.

**CSP does not replace fixing encoding or sanitization bugs.**

### 19.2. CSRF: Browsers Automatically Attaching Credentials Under Certain Conditions

When a legitimate site relies on session cookies automatically sent by the browser, a third-party site may trick the browser into firing state-changing requests toward the legitimate site under certain conditions.

Controls include:

- Session/request-bound CSRF tokens.
- SameSite cookie attributes suited to policy and edge cases.
- Validating `Origin`/`Referer` where appropriate.
- Never using GET for important state changes.
- Server-side authentication and authorization.

Never claim "we use HTTPS so CSRF is impossible." HTTPS secures transport, not whether a state-changing request came from user intent within the session.

### 19.3. CORS Is Not a Server Authorization Mechanism

**Cross-Origin Resource Sharing (CORS)** governs which web origins the browser allows to **read responses** from cross-origin requests under browser rules.

CORS is not a firewall blocking non-browser clients from hitting your API. Even with strict CORS headers, APIs still must enforce authentication, authorization, CSRF (where applicable), and input checks.

### 19.4. Cookie Flags Solve Different Problems

| Flag / Policy | Primary Effect |
| --- | --- |
| `Secure` | Restricts cookies to secure channels per browser semantics. |
| `HttpOnly` | Restricts JavaScript cookie access via APIs like `document.cookie`. |
| `SameSite` | Controls cross-site vs. same-site cookie sending, subject to each mode's limits. |
| `Path`/`Domain` | Scopes cookie delivery by URL/domain; **not a security boundary replacing authorization**. |

Cookie flags add defense in depth, not total immunity against XSS, CSRF, or session misuse.

### 19.5. Browser State vs. Server State

`localStorage` and JavaScript variables reside on the client, modifiable by the user and exposed to same-origin script risks. Never accept `"role=admin stored in browser"` as authorization proof.

The server must verify identity and permissions from authoritative policy stores.

### 19.6. Session Fixation and Session Lifecycle

Login threat models should ask:

- Are session IDs freshly generated and rotated across privilege transitions?
- Do logout and revocation reliably invalidate continued use?
- Do sessions enforce idle and absolute timeouts?
- Are tokens or session IDs ever written to logs or URLs?

Session security spans the full **identity lifecycle**, not only the login form.

## 20. SSRF: Server Using Its Network Authority to Fetch Untrusted URLs

**Server-Side Request Forgery (SSRF)** arises when a server component issues requests to endpoints influenced by untrusted input, potentially crossing into internal networks or resources unreachable to external clients.

### 20.1. Business Scenario Example

The app lets staff paste a cover image URL. The backend downloads the content and saves it into object storage.

```text
User supplies URL
        |
        v
Backend URL fetcher
        |
        +--> Legitimate public image site
        |
        +--> Internal / loopback / link-local target if unblocked
```

**Boundary crossed:** the caller lacks permission to reach internal network targets, yet the server holds broader network routing and credentials.

### 20.2. Controls by Design

A defensive policy can include:

1. Allow only required schemes such as HTTPS.
2. Validate hostname/port and **resolved destination IP** against an egress allowlist/policy.
3. Block loopback, private/link-local, metadata, and internal endpoints unless explicitly authorized.
4. Control redirects; redirects can shift targets across trust boundaries.
5. Eliminate **DNS check-to-connect** gaps by pinning connections to the validated IP in libraries/architecture.
6. Bound response size, content type, timeouts, redirect hops, and resources.
7. Enforce network egress rules independently of the app wherever possible.
8. Run fetchers with minimal identity/privileges and zero access to unrelated secrets.

### 20.3. Suffix String Matching on Domains Is Insufficient

A check saying "URL must contain `example.com`" does not reliably verify which host parsers extract and connect to. Parse URLs using standard libraries and apply policy to the **canonicalized host** and resolved IP, never raw string substrings.

### 20.4. Check-Then-Connect Gaps

If the app resolves DNS once to inspect the IP, and the HTTP client resolves DNS again when connecting, the two lookups can differ. Threat models must ask **whether the validated IP is strictly the connected IP**.

### 20.5. Not Only HTTP URLs

Some fetchers support extra schemes, redirects, or handler plugins. Restrict protocols and network permissions strictly to business needs so general-purpose fetchers cannot probe unintended internal resources.

### 20.6. Safe Verification Testing

In authorized lab environments, spin up a mock internal/metadata endpoint and verify the fetcher **rejects it per policy**, never probing live production infrastructure or real cloud provider metadata addresses.

Testing aims to confirm **egress enforcement**, not to access unauthorized internal targets.

## 21. File Uploads, Parsers, and Untrusted Content Paths

"Upload a cover image" sounds simple yet spans many control points:

```text
Browser -> Upload API -> Temporary storage
                       -> File validator / decoder
                       -> Image processing worker
                       -> Object storage
                       -> Download endpoint / another browser
```

### 21.1. Client Input Attributes Never to Trust Blindly

- Client-supplied filename.
- HTTP `Content-Type` header and file extension.
- Declared size header.
- Number of files in one request.
- Raw file bytes.
- Embedded metadata such as geolocation.
- Storage path, object key, and sharing ACLs.

A filename `cover.jpg` and header `image/jpeg` never prove the bytes are valid JPEG safe for decoders.

### 21.2. Step-by-Step Controls

| Step | Typical Risk | Suitable Controls |
| --- | --- | --- |
| Receive request | Unbounded upload exhausts bandwidth/RAM. | Size limits, streaming quotas, auth/rate limits. |
| Temp write | Path traversal or overwriting files. | Server-generated IDs, dedicated dir, minimal OS rights. |
| File parsing | Parser bugs or resource-exhaustion payloads. | Patched parsers, isolated workers/sandboxes, resource caps. |
| Image processing | Decompression bombs exhausting RAM/CPU. | Pixel bounds, duration, concurrency, timeouts. |
| Object storage | Bucket/key/ACL misconfigured public. | Private by default, explicit policy, server-assigned keys. |
| Delivery | Browser executes risky file contents. | Safe content types, download disposition, CSP/output headers. |
| Cleanup | Orphaned temp files / failed uploads pile up. | Retention policies and cleanup jobs. |

### 21.3. Never Trust Filenames as Storage Paths

Assign a server-generated `object_id`, store bytes under an app-managed namespace, and keep the original filename only as sanitized display metadata.

Never join browser-supplied filenames directly into privileged paths and assume they stay inside the intended directory.

### 21.4. Scanning Files Has Limits

Malware/content scanning reduces risk yet **never proves a file is completely harmless**. Parser bugs, novel payloads, and future re-downloads still require layered defenses.

### 21.5. Upload Lifecycle Management

Canceled or partial multipart uploads can leave orphaned storage bloat. Implement cleanup/TTL rules, quotas, and reconciliation against business records.

### 21.6. EXIF Metadata and Privacy

Images often embed GPS coordinates, timestamps, and device details. Before publishing images externally, verify whether policy requires stripping sensitive metadata.

## 22. Operating System, Process, and Network Boundaries

OS fundamentals explain what **real privileges** a process wields if an application flaw is exploited.

### 22.1. Process Identity

Which files can the server OS user read? Which folders can it write? Which sockets or child processes can it spawn? Running processes with excessive rights widens impact upon compromise.

Apply **least privilege** to OS users/groups, filesystem ACLs, capabilities, sandboxes, and secret mounts.

### 22.2. File Permissions Do Not Replace Business Authorization

Restricting DB files to the API's OS user stops direct file theft, yet an API BOLA bug lets that authorized process read rows and return them to the wrong user.

**Filesystem permissions protect raw files**, while APIs still must authorize every record.

### 22.3. Container Boundaries

Containers isolate selected namespaces, resources, and policies via kernel/runtime controls. They are **not VMs with absolute isolation under all configs**.

Check:

- Are base images and packages kept patched?
- Does the process run as a non-root user?
- Are host paths or container runtime sockets mounted inside?
- Are extra capabilities or privileged mode granted?
- Are CPU, RAM, PID limits, and egress restricted?
- Are secrets scoped cleanly to the right workload?

### 22.4. Network Segmentation

Having the DB listen only on private networks cuts Internet exposure, yet does not stop:

- A compromised workload in the same network.
- Leaked DB credentials.
- Misconfigured routes or firewall rules.
- Broken authorization in an app permitted to query the DB.

Pair network policies with authentication, authorization, and scoped DB roles.

### 22.5. Inbound and Outbound Traffic

Threat models focus heavily on **who can reach** APIs/DBs (ingress), yet services able to connect outbound freely (egress) can be abused to fetch risky payloads or exfiltrate sensitive data.

Assess **egress destinations, DNS/proxies, credentials, and traffic volume** against business needs.

### 22.6. Debug Endpoints

Metrics, profilers, and debug routes can expose internal state or privileged actions. Include them in the attack surface inventory, lock down access, and disable them where unnecessary.

### 22.7. Resource Limits

DoS need not mean massive packet floods. A syntactically valid request triggering an expensive query can exhaust CPU, RAM, DB pools, or disk. Budget by **actual operation cost**, not merely requests per second.

## 23. Databases, Caches, Object Storage, and Backups: Persistent Data Boundaries

Data outlives processes and spreads across copies. Threat models must track **who can read, modify, or delete each copy**.

### 23.1. Database Permissions

A service reading/writing loans needs no schema DDL or secret-table access. Separate DB roles for:

- Normal application traffic.
- Schema migrations.
- Backups and restores.
- Analytics / reporting reads.
- Break-glass administrative accounts.

Scope roles strictly to actual needs and review when features change.

### 23.2. Data Exists in Multiple Copies

```text
Database primary
    ├── Read replica
    ├── Backup snapshot
    ├── Search index
    ├── Analytics export
    └── Application cache
```

If a record holds private information, every secondary copy inherits data-policy scope. "Only the primary DB is encrypted/protected" fails if exports or backups are public.

### 23.3. Object Sharing Modes

Object stores govern access via IAM/bucket/object policies, signed URLs, and similar mechanisms. A temporary signed URL **grants download authority for its entire validity window** to anyone holding that URL; never treat signed URLs as harmless inside logs.

### 23.4. Integrity and Anti-Tampering

Transactions and constraints guard invariants inside the DB model. Yet if admins can freely edit both records and audit logs, forensics breaks down. Consider segregated write-protected audit logs, sensitive-action reviews, and versioned backups.

### 23.5. Backups Are High-Value Targets

A backup archive spans months of personal records, sometimes holding more cumulative sensitivity than a single live table snapshot. Verify:

- Only authorized services/staff can read, restore, or delete backups.
- Encryption and key isolation.
- Retention, storage regions, and fault-domain separation.
- Restore drills do not leak production PII into test environments.
- Access revocation when staff or vendors change.

### 23.6. Availability and Recovery

Ransomware, accidental deletes, or DB corruption threaten availability and integrity. Pair **RPO/RTO** targets with tested backups and isolation procedures.

Replication is not backup: accidental deletions propagate straight to replicas.

### 23.7. Retention and Deletion

Security also requires **not keeping personal data beyond valid need**. When retention ends, coordinate deletion across primary DBs, caches, logs, backups, exports, and object lifetimes per policy.

Never promise "deleting one row instantly erases every byte everywhere" when systems maintain immutable backups or replicas with separate lifecycles.

## 24. Trust Boundaries in Distributed Systems

Service-to-service communication introduces distinct failures and surfaces. Never treat internal networks as blanket trust zones.

### 24.1. Authenticating Service Identity

Loan service calls Member service. Member service needs to verify **workload identity** and operation permissions, not merely check that source IP matches a cluster subnet.

Use mTLS, scoped issuer/audience tokens, or managed workload identity—plus **explicit authorization**.

### 24.2. Event Brokers and Message Origin

A `LoanReturned` event arriving at Notification worker may pass JSON schema while originating from an unauthorized producer. Enforce topic-level producer ACLs, service identity, event-type allowlists, and consumer authorization.

### 24.3. Retries and Replay

Commands and webhooks get resent when ACKs or responses drop. If consumers re-apply side effects, state drifts without any classic "hack."

Enforce **idempotency keys, event IDs, deduplication, transactional boundaries, and ordering checks** per contract.

### 24.4. Passing Through a Broker Does Not Validate Business Content

If producer credentials leak or topic ACLs are too broad, a message can traverse the broker legitimately yet still be untrustworthy. Consumers must validate provenance, schema, and authorization—not merely "it arrived on the queue."

### 24.5. Circuit Breakers and Failover Are Availability Controls

If downstream stalls, infinite client retries amplify load. Deadlines, backoff, jitter, circuit breakers, and bounded queues help prevent self-inflicted DoS.

However, **skipping authorization checks when Member service times out** is rarely a safe fallback. Choose fail-open vs. fail-closed explicitly by action risk, impact, and authoritative state.

### 24.6. Sensitive Data in Trace Context

Distributed tracing carries trace/span IDs across services. Never inject passwords, access tokens, or personal payloads into baggage or span attributes for observability convenience.

Validate propagation headers arriving from untrusted clients and cap accepted fields/sizes.

### 24.7. Service Discovery

Services rotate IPs across deployments. Clients must verify **endpoint identity** per contract rather than trusting DNS/discovery answers alone.

DNS/service discovery answers "where to send," not whether an endpoint **authentically represents the service**.

### 24.8. Secret Management

If one service can read secrets belonging to every other service, one bug compromises all of them. Enforce **identity-scoped secret access**, rotation, audits, permission segmentation, and keep secrets out of env dumps and wide-access logs.

### 24.9. Never Use Correlation IDs as Credentials

`request_id` and `trace_id` aid log tracing, yet are not secrets. Never grant access to personal records simply because a caller knows a request ID without real authorization.

## 25. Software Supply Chain: Boundaries from Code to Production

A system with well-secured APIs and DBs can still be compromised along **building, testing, packaging, and deploying software**.

### 25.1. Components to Capture in the Model

```mermaid
flowchart LR
    D["Developer / contributor"] --> R["Source repository"]
    R --> CI["CI build / test"]
    P["Package registry / base image"] --> CI
    CI --> A["Artifact registry"]
    A --> CD["Deployment pipeline"]
    CD --> PROD["Production workload"]
    SM["Secret / identity provider"] --> CD
    SM --> PROD
```

### 25.2. Why Are These Trust Boundaries?

- Contributors can propose code without **holding deployment authority**.
- Packages from public registries are not trustworthy just for having familiar names.
- Build runners executing PR code must not read production secrets by default.
- Deployed artifacts must trace back to reviewed commits and verified builds.
- Rollout operators need privileges separate from log readers.

### 25.3. Dependency Risks

Key questions:

- Where do libraries and base images come from?
- Are versions pinned with checksums, signatures, or toolchain provenance?
- Are vulnerabilities monitored with upgrade plans?
- Do dependencies demand unneeded network/filesystem access?
- Did an update introduce unexpected transitive dependencies?

Recognizing a package name is never enough. **Third-party dependency flaws widen your attack surface beyond code you wrote.**

### 25.4. CI Secrets

If a workflow runs untrusted PR code with access to high-privilege production deploy tokens, contributors cross an extremely sensitive boundary.

Controls: isolate PR vs. release workflows, restrict secret scope, issue short-lived ephemeral credentials, require reviews on pipeline edits, enforce branch/release protections, and monitor permission grants.

### 25.5. Artifacts and Deployment Environments

Builds must bind strictly to reviewed source revisions; artifact signing and verification support integrity/provenance within a trust model, though never prove code **is bug-free**.

### 25.6. Infrastructure as Code

One configuration diff can flip a DB or bucket from private to public. Threat models should cover PRs editing network policies, IAM, encryption, and backups—not just app handlers.

### 25.7. Risks in Operational Tooling

A backup script reading every loan or a schema migration tool altering tables is a **high-privilege path**. Require reviews, audits, rollback plans, temporary elevated credentials, and environment guards before running them.

## 26. Privacy: Unexpected Data Disclosure Pathways

A threat model focused solely on encryption and remote exploits misses privacy duties in how data is collected, stored, and shared.

### 26.1. Data Minimization

If return-reminder emails need only `loan_id` and recipient email, should events carry full borrowing histories and government IDs? Normally **no**, absent explicit requirement.

Sending less data across brokers shrinks how many subsystems touch sensitive details.

### 26.2. Data Classification

Example:

| Tier | Data | Expected Restrictions |
| --- | --- | --- |
| Public | Book titles, public descriptions. | Protect integrity against defacement. |
| Internal | Editorial workflows, release schedules. | Role-based access. |
| Personal | Emails, member names, loan history. | Explicit permissions, retention, log minimization. |
| Secret | Tokens, password hashes, private keys. | Strict management, no logging, rotation/revocation workflows. |

Actual tiers must match **organizational policy and applicable law**; this table is illustrative.

### 26.3. Logs and Analytics Replicate Data

Tokens placed in request query strings enter browser histories, proxy logs, traces, and analytics. Avoid placing secrets in URLs wherever safer protocol placements exist.

### 26.4. Retention

Once borrowing records outlive legitimate retention needs, policy may require deletion or anonymization. Specify how copies in backups, caches, search indices, and third parties are handled.

### 26.5. Should Operators See Raw Production Data?

Support staff investigating API bugs rarely need full unmasked personal records. Use **role-scoped support views, masking, just-in-time access**, and policy audits.

### 26.6. Metadata Can Be Sensitive Too

Even with encrypted payloads, access timestamps, client IPs, hostnames, byte sizes, IDs, and service call graphs reveal behavioral patterns. Address metadata when protection levels warrant it.

### 26.7. Deletion and Verification

Running `DELETE` does not instantly purge every physical copy. Coordinate retention/destruction policies across DBs, archives, backups, and vendors, logging proof without hoarding extra personal data.

## 27. From Threat Model to Verifiable Evidence

A useful threat model is more than pretty diagrams. It must drive **action items with clear owners and verification criteria**.

### 27.1. Complete Threat Register Entry

```text
ID: SEC-LOAN-01
Asset: member-specific borrowing history
Entry point: GET /api/v1/loans/{id}
Trust boundary: browser -> Loan API -> Loan DB
Actor: authenticated member not owning the record
Scenario: API validates token without verifying ownership of loan_id
Impact: personal data disclosure
Existing controls: authentication middleware, TLS
Gap: object-level authorization unverified
Action: extract verified identity context + scope queries by owner/tenant
Owner: Loan service team
Verification: negative two-user tests, deny audits
Residual risk: remains dependent on export/admin/cache paths
Status: must verify before release
```

### 27.2. Tests Are Evidence Only When Scoped Right

A unit test on a permission helper checks isolated logic, yet misses:

- Does the gateway forward user identity accurately?
- Do alternate routes bypass middleware?
- Do exports omit the filter?
- Does a shared cache mix tenants?

Test **real integration paths**, plus IAM/config checks where boundaries reside in infrastructure.

### 27.3. Security Invariants

Turn vague goals into testable invariants:

- For distinct users, User A cannot read User B's loans absent explicit policy authority.
- A read-only role can never set a loan to `RETURNED`.
- Access tokens never appear in HTTP response logs.
- No upload drives worker memory past allocated test quotas.
- Notification consumers reject events from unauthorized producers per policy.

### 27.4. Negative Tests

Essential negative test cases:

- Missing token.
- Expired token or mismatched audience.
- Valid token lacking required permission.
- Existing ID owned by another user or tenant.
- Oversized payload, malformed schema, or missing required fields.
- Retrying the same idempotency key with altered payload.
- Webhook missing a valid signature.
- Upload with unsupported content bytes/type.

Run tests strictly in authorized environments with test data; never probe external systems.

### 27.5. Tracing from Control to Test

| Threat | Control | Test / Evidence |
| --- | --- | --- |
| BOLA reading loans | Owner/tenant scoping in API/DB. | Integration test across users A/B and tenants A/B. |
| Token leaked in logs | Structured logging allowlist/redaction. | Scan log fixtures after sending mock-token requests. |
| Exhaustion upload | Size/quota/streaming caps. | Upload over-quota fixture; assert 4xx and bounded memory. |
| Spoofed broker event | Producer ACL + auth/schema. | Publish event from unauthorized test identity; verify rejection. |
| Egress SSRF fetch | Destination policy + egress firewall. | Test against denied mock endpoint in lab. |
| CI secret exposure | Workflow/role isolation & secret limits. | Config audit and execution under least-privilege job identity. |

### 27.6. Checking Control Presence Alone Is Not Enough

Don't stop at "is auth middleware enabled?" Verify "does every route run it, check token audience, and enforce resource ownership?"

### 27.7. Recording Risk Acceptance Decisions

When deferring a fix, document who accepted the risk, rationale, interim mitigations, review expiration date, and re-evaluation triggers. Never leave high risks permanently in "acknowledged" limbo with no owner.

## 28. Capstone Scenario: Threat Model for the Library App

Hypothetical system:

1. Members sign in and view loan history.
2. Loan API records borrows and updates stock against an authoritative store.
3. Users view cover images; staff upload images.
4. Loan API emits `LoanCreated` events to a notification workflow sending post-commit emails.
5. Operations maintain backups and CI/CD delivery.

### 28.1. Step A — Assets and Invariants

| Asset | Invariant to Uphold |
| --- | --- |
| Loan records | Only authorized callers read/edit scoped records/tenants. |
| Stock | Borrowing never exceeds available copies per authoritative source. |
| Member identity | Never accept unverified self-asserted client user IDs. |
| Sessions/tokens | Never leak via logs, URLs, or unauthorized viewers. |
| Cover objects | Only permitted files; private/public ACLs per policy; bounded processing. |
| Outbox/events | Reject spoofed producers; prevent duplicate side effects. |
| Backups/restore | Recoverable within RPO/RTO without exposing copies. |
| CI/deploy identity | Only reviewed artifacts/authorized actors update production. |

### 28.2. Step B — DFD with Trust Boundaries

```text
             [Zone U: Untrusted Client]
              Browser / Member
                       |
                  B1: HTTPS
                       v
              [Zone E: Gateway]
               Gateway / Edge
                       |
          B2: identity + request contract
                       v
              [Zone S: App Services]
                  Loan service
                    /    |    \
                   /     |     \
     B3: service auth    |    B4: data role/transaction
                 /       |         \
            Member API   |          Loan DB
                         |
                    B5: broker ACL
                         v
                 Outbox / Broker
                         |
                    Notification
                         |
                 B6: vendor boundary
                         v
                    Email provider

    [Upload API] --B7--> [File parser] --B8--> [Object store]
    [CI pipeline] --B9--> [Production workloads / secrets]
```

B1–B9 flag review boundaries. Diagram zones show an **illustrative design**, not proof existing configs enforce every control.

### 28.3. Step C — Actor Set

- **Guest:** unauthenticated, accessing public features.
- **Member A:** holds valid own token, able to manipulate own payloads and IDs.
- **Staff:** holds role-scoped upload/loan management rights.
- **Compromised service account:** exercises IAM privileges assigned to that workload.
- **External webhook/event producer or sibling service:** sends messages under published contracts.
- **CI contributor:** alters code or build metadata within repo rights.
- **Operational mistake:** accidentally flips ACLs, deletes records, exhausts storage, or botches secret rotation.

### 28.4. Step D — Control-Mapped Threat Table

| ID | Scenario / Boundary | Primary Impact | Required Controls | Verification |
| --- | --- | --- | --- | --- |
| T1 | Member A reads B's loan across B1–B4. | PII leak. | Object/tenant authz at Loan API/DB. | Cross-user and cross-tenant negative tests. |
| T2 | Client sends `borrower_id=admin` across B1. | Impersonation/bad write. | Take identity from verified token/context. | Send body conflicting with token; verify ignored/rejected. |
| T3 | Concurrent borrows claim last copy at B4. | Integrity corruption. | Transaction/conditional update on stock owner. | Concurrency test; assert non-negative stock. |
| T4 | Oversized upload via B7. | DoS. | Quotas/streaming parser/resource budgets. | Oversized fixture test; monitor worker RAM. |
| T5 | Image URL targets blocked host across B8. | Network boundary bypass. | Egress policy + URL/resolved-IP validation. | Lab test against blocked mock endpoint. |
| T6 | Replayed webhook/event across B5/B6. | Duplicate alert/tx. | Event IDs, producer auth, consumer idempotency. | Replay same event ID; assert single side effect. |
| T7 | Tokens in logs/traces. | Confidentiality loss. | Redaction, log allowlist, access controls. | Assert mock tokens never appear in test logs. |
| T8 | Over-privileged service DB account across B4. | Escalation on secret leak. | Least-privilege DB roles, rotation, audits. | Audit GRANT/IAM; test denied excess queries. |
| T9 | Backup bucket misconfigured public. | Mass leak. | Private default, IAM alerts/encryption. | Audit bucket policies and unauth access tests. |
| T10 | Untrusted PR CI job accesses deploy secrets across B9. | Release takeover. | Workflow split, scoped credentials, reviews. | Audit CI rights; test unprivileged runner behavior. |
| T11 | Auth service timeout still lets Loan API lend. | Auth bypass. | Fail-safe policy, identity freshness. | Inject auth timeout; assert deny/pending. |
| T12 | Error bodies or cache expose another user's fields. | Info leak. | Minimal errors, user-scoped cache keys/policies. | Cross-user error/cache checks. |

Entries list **hypothetical risks**. Never mark "vulnerability confirmed" from this table alone without inspecting live code, configs, and test results.

### 28.5. Step E — Justified Prioritization

Example decision rationale:

- If T1 reproduces for normal accounts on an Internet endpoint, prioritize **fixing pre-release** due to live PII exposure.
- If T9 confirms a public backup bucket with PII, immediately **remediate exposure and trigger incident handling** proportional to impact.
- Mitigate T4 via streaming size bounds at both gateway and worker rather than a vague timeout alone.
- Assign T10 ownership to Platform/CI rather than expecting Loan API developers alone to solve runner boundaries.

Prioritize using **live system evidence**, impact, and team topology. Marking "everything High" fails to allocate engineering effort.

### 28.6. Step F — Example Acceptance Criterion

Example:

> Given two accounts `member_A` and `member_B` owning separate loans, requests using Token A to `GET /loans/{loan_B}` must not return Member B's private details. Only policy-authorized identities may retrieve the record.

Verify this end-to-end against real API routing and test DB fixtures, not merely a standalone predicate call.

### 28.7. Step G — Fix Beyond the Single Discovered Route

If an authz bug appears on `GET /loans/{id}`, check every sibling path reading the same records:

- CSV/PDF exports.
- Batch endpoints.
- Admin/search APIs.
- Notification templates.
- Cache keys and read replicas.
- Direct object storage URLs.

Apply **invariant-wide verification across the entire attack surface**, rather than patching one URL while sibling exports remain wide open.

### 28.8. Step H — Assessing Residual Risk

Even after adding owner scoping:

- Staff roles still hold broad visibility per policy; require audits and internal permissions.
- Export queries might skip filters; add dedicated tests.
- Backups still contain PII; require independent IAM/retention.
- A leaked service credential can access data within its scope; minimize blast radius.

Never declare "all vulnerabilities eliminated" just because one negative test passes.

### 28.9. Step I — Turning Output into Backlog Work

```text
SEC-01: Loan endpoint object authorization [owner: Loan] [block release]
SEC-02: Cross-tenant export checks         [owner: Reports]
SEC-03: Upload limits and parser sandbox   [owner: Media]
SEC-04: DB role least privilege            [owner: Platform/Data]
SEC-05: Broker producer ACL and dedup      [owner: Messaging]
SEC-06: Backup ACL review and restore      [owner: SRE]
SEC-07: CI secrets boundary                [owner: Build/Platform]
```

Each item needs verification criteria, priority, and status tracking. A team cannot "finish threat modeling" by setting every ticket to "acknowledged."

## 29. A Repeatable Team Threat Modeling Workflow

Structured review does not take days; what matters is **gathering people who understand the right boundaries to test assumptions**.

### 29.1. Step 1 — Scope the Change

Pick a concrete feature or boundary change: adding uploads, payments, public API exposure, switching email providers, or migrating DB to cloud.

Never try modeling the entire company in one blurry diagram.

### 29.2. Step 2 — List Assets, Permissions, and Invariants

Identify sensitive data, high-risk privileges, non-negotiable integrity invariants, and critical outage tolerances.

### 29.3. Step 3 — Sketch the DFD and Trust Zones

Map external entities, processes, stores, flows, secrets, admin paths, third parties, and trust boundaries.

**Never omit response flows, logs, or backups** when they carry sensitive fields.

### 29.4. Step 4 — Apply STRIDE and Abuse Cases

Inspect each boundary:

- Who can spoof identity?
- Can data be tampered outside rules?
- Could an actor deny actions if logs lack evidence?
- Could outputs or copies leak secrets?
- Can resources be exhausted?
- What paths allow privilege escalation?

Focus on specific, realistic conditions rather than boundless brainstorming.

### 29.5. Step 5 — Inventory Existing Controls

Separate **implemented and verified controls** from **planned ideas**. A box labeled "mTLS" on slides does not prove live traffic enforces mTLS.

### 29.6. Step 6 — Rate Risks and Decide Treatment

Use your team's shared assessment rubric. Capture assumptions, confidence, impact, likelihood, and action owners.

### 29.7. Step 7 — Build Verification Tests and Alerts

Every priority scenario needs at least one concrete verification check:

- Unit, integration, or contract tests.
- IAM, ingress, or network policy audits.
- Controlled fault injection in lab environments.
- Log and telemetry inspection.
- Restore drills or negative privilege tests.

### 29.8. Step 8 — Approve and Track Over Time

Re-review after code/config diffs; revisit whenever new endpoints, roles, dependencies, or data classes arrive. Open findings need owners and review deadlines per policy.

### 29.9. Who Should Participate

Helpful perspectives include:

- Domain/business owner knowing invariants.
- API/backend engineers.
- DB/storage administrators.
- Network/IAM/CI/CD operators.
- Privacy/compliance specialists where personal data applies.
- Security testing / QA engineers.

Separate job titles aren't required—what counts is **coverage of all drawn boundaries**.

## 30. Testing and Observability: Proving Assumptions Still Hold

### 30.1. Two-Identity Authorization Tests

A solid test covers at least:

```text
User A owns loan_A
User B owns loan_B

Case 1: token A -> loan_A : allowed
Case 2: token A -> loan_B : denied / no data leak
Case 3: token B -> loan_A : denied / no data leak
Case 4: missing/expired token : denied
```

Inspect response bodies, logs, and caching behavior per protection goals.

### 30.2. Resource Limit Tests

For a 10 MB upload contract cap, use **benign lab test fixtures** slightly over limit and verify:

- Request rejects cleanly per rule.
- RAM/disk usage does not climb unbounded.
- Temporary files clean up per policy.
- Other requests still meet latency/availability targets.

Never generate unauthorized live load or try breaking production systems.

### 30.3. Configuration Checks

Automate verification where rules are unambiguous:

- DB lacks unintended public ingress.
- Object and backup buckets stay non-public.
- App identities carry no unneeded admin policies.
- CI workflows isolate secrets from untrusted jobs.
- TLS clients verify server certificates/hostnames per contract.

Automation excels on objective rules; automated scanners never replace business-logic review.

### 30.4. Source Code Inspection

Priority checkpoints:

- Do any routes lack authz?
- Does any SQL concatenate user inputs?
- Where does the server fetch external URLs?
- Which parsers handle external files?
- Where do stored/user strings enter HTML?
- Can secrets land in exceptions or logs?
- Can any path bypass transactions or invariants?

Static analysis catches common patterns; semantic rules like "A cannot read B's loan" normally need **identity-and-data-aware tests**.

### 30.5. Fault Injection

Simulate safely in controlled environments:

- Auth provider timeouts.
- DB permission denials.
- Duplicate broker deliveries.
- Object store errors.
- Process crashes before/after transaction commits.

Observe whether the system **fails safely, avoids corrupt state, and recovers** per contract.

### 30.6. Operational Signals

| Signal | Possible Interpretation | Do Not Jump to Conclusion |
| --- | --- | --- |
| High 401/403 counts | Bad credentials, bot traffic, or client bug. | Confirmed active breach. |
| High 429 counts | Rate limiter engaged or client burst. | Every DoS vector prevented. |
| DB permission denied | Under-privileged role or probing. | Definitely malicious intent. |
| Upload size spikes | New usage pattern or abuse. | Files are definitely malware. |
| Tokens spotted in logs | Credential exposure risk. | Safe to ignore because logs are "internal." |
| Unexpected public bucket | Changed exposure surface. | Data definitely exfiltrated; investigate scope. |
| Rising duplicate retries/events | Network drops or broker retries. | Safe to skip idempotency. |

### 30.7. Responding When a Control Fails

If a token may have leaked:

1. Stop exposure at the emission/logging source.
2. Identify affected credentials and sessions.
3. Revoke/rotate cleanly per policy and availability constraints.
4. Audit authorized and unauthorized access traces.
5. Fix the root cause and add regression tests.

Never paste raw secret values into incident write-ups or shared chat channels.

### 30.8. Quick Mitigations Must Preserve Essential Behavior

For instance, blindly blocking all ICMPv6 to "harden the network" breaks Neighbor Discovery and IPv6; disabling auth when an identity provider blips opens wide bypasses. Test mitigations for **side effects and operational safety**.

### 30.9. Resilience Is a Security Control

Fault-isolated backups, restore drills, and recovery plans limit damage from accidental deletes or integrity incidents. Still, backups never undo confidentiality breaches—**prevention and detection** remain mandatory.

## 31. Common Pitfalls in Threat Modeling

| Pitfall | Accurate Perspective |
| --- | --- |
| "HTTPS makes the system secure." | TLS secures channels/endpoint auth per config; it doesn't fix BOLA or business logic. |
| "Logging in grants access to any record." | Authentication is not object-level authorization. |
| "Unguessable UUIDs remove need for authz." | Obscurity never substitutes for object-level access control. |
| "The client validated the form already." | Users control clients; servers must verify inputs and permissions. |
| "APIs inside a private VPC are automatically safe." | Internal workloads can still be compromised, misconfigured, or abused. |
| "Gateway auth means backend doesn't check anything." | Backends must verify identity propagation boundaries, bypass paths, and resource permissions. |
| "CORS stops external clients calling the API." | CORS only regulates cross-origin browser reads; it never replaces server auth. |
| "CSRF happens only without HTTPS." | CSRF exploits automatic browser cookies and request intent; TLS alone doesn't prevent it. |
| "Stripping `<` fixes XSS everywhere." | Use context-specific output encoding/sanitization; no universal filter works. |
| "CSP replaces proper HTML escaping." | CSP is defense in depth, not a substitute for safe output handling. |
| "Blocking quotes fixes SQL injection." | Parameter binding and DB least privilege are required. |
| "Placeholders bind every part of SQL." | Placeholders bind values; identifiers need code allowlists. |
| "Data from our own DB is trusted." | Stored user input still needs sink-appropriate output encoding. |
| "Files named `.jpg` are valid safe images." | Client extensions and headers do not verify bytes or decoder safety. |
| "Antivirus scans guarantee safe files." | Sandboxed parsers, resource caps, and storage ACLs remain necessary. |
| "A `.com` domain regex stops SSRF." | SSRF requires canonical scheme/host, post-DNS IP, redirect, and egress controls. |
| "Checking resolved IP upfront secures connect()." | DNS re-resolution/TOCTOU requires pinning the validated address or architectural isolation. |
| "MAC/IP/port proves user identity." | Network routing metadata is not user authentication. |
| "mTLS authorizes every service call." | mTLS authenticates identities; operation permissions remain separate. |
| "Broker delivery means events are trustworthy." | Enforce producer auth, schema, ownership, and deduplication. |
| "Messages deliver strictly once." | Retries/ACK loss yield duplicates under typical delivery semantics. |
| "Gateway rate limits prevent all DoS." | Backends need resource budgets, query quotas, and bypass protection. |
| "Few endpoints equal small attack surface." | One multiplexed endpoint can expose dozens of risky capabilities. |
| "No open public ports mean zero attack surface." | Files, CI/CD, dependencies, internal APIs, and admin rights still form surface. |
| "Auth middleware implies all routes enforce authz." | Audit route coverage and per-resource authorization explicitly. |
| "Auditing prevents attacks." | Audits support detection and forensics, not prevention. |
| "Backups can stay public for emergency speed." | Backups store sensitive history requiring IAM, encryption, and retention. |
| "Containers are impenetrable sandboxes." | Isolation hinges on runtime, mounts, capabilities, host, and configs. |
| "CI-built artifacts are guaranteed safe." | Pipeline separation, provenance, reviews, and dependency controls matter. |
| "CVE severity equals final system risk." | Weigh reachability, exposure, prerequisites, impact, and compensating controls. |
| "More High items in the risk register is better." | Lack of meaningful differentiation paralyzes resource allocation. |
| "Threat models must prove every bug exists." | Models surface assumptions, scenarios, and needed verification—not instant proof. |
| "STRIDE means six guaranteed vulnerabilities." | STRIDE is a question checklist, not scanner findings. |
| "Trust boundaries equal subnets." | Boundaries follow privilege and trust shifts, including within one host or subnet. |
| "UI-only permission checks suffice." | APIs and DBs executing side effects must enforce authorization. |
| "One passing unit test covers production." | Production involves IAM, routes, caches, proxies, deployment, and live data. |
| "Fixing one BOLA endpoint closes all leaks." | Check exports, batch jobs, caches, admin panels, and direct object URLs. |
| "Revoking a leaked token ends response work." | Investigate exposure window, accessed records, and root cause per runbook. |
| "Encrypted records can be kept indefinitely." | Retention, access rights, key lifecycle, and privacy obligations still apply. |
| "Signed-off threat models stay valid forever." | Update whenever features, privileges, data, or dependencies evolve. |

## 32. Practice Exercises with Answers

These scenarios apply strictly to **hypothetical systems and authorized test environments**. The aim is sharpening defensive modeling, never probing real third-party systems.

### Exercise 1 — Three Core Concepts

Match each description to the right concept:

- List of APIs, upload forms, and webhooks accepting external input.
- The Browser → Gateway crossing where untrusted callers send requests to privileged handlers.
- Document detailing assets, threats, controls, assumptions, and residual risk.

**Answer:** respectively **attack surface**, **trust boundary**, and **threat model**.

### Exercise 2 — Loan History CIA

A member views another member's loan record. Which CIA property is directly violated?

**Answer:** **Confidentiality**. If that member could also alter the loan improperly, Integrity breaks too; if the API crashes/blocks service, Availability is affected.

### Exercise 3 — Inventory CIA

Two borrowers simultaneously check out the last copy, driving stock to `-1`. Which property fails primarily?

**Answer:** Business state **Integrity**. Fix with transactions/conditional updates at the authoritative data store plus concurrency tests—not merely HTTPS.

### Exercise 4 — Threat vs. Vulnerability

"Member A wants to read Member B's loans" describes a goal/scenario. What is "the API skips checking loan ownership"?

**Answer:** The first describes a **threat scenario / actor goal**; the second is an **assumed or confirmed vulnerability** depending on code/test proof.

### Exercise 5 — Impact Does Not Equal Likelihood

A leaked deploy secret carries massive impact, yet obtaining it demands multiple rare preconditions. Can we say "High impact automatically means High likelihood"?

**Answer:** No. Assess **both dimensions independently** from exposure and preconditions rather than guessing.

### Exercise 6 — What Can the Adversary Do?

A standard member holds a valid token for their own account. In an introductory threat model, should we assume by default they possess the DB server's private key?

**Answer:** No. Model realistic capabilities: controlling their client, payloads, URLs, and replays; analyzing a compromised DB key belongs under a **distinct declared actor model**.

### Exercise 7 — DFD Elements

In our diagram, the user's browser is an external entity and Loan API is a process. What is the loans table?

**Answer:** A **data store**; HTTP requests/responses and SQL queries are **data flows** at DFD abstraction.

### Exercise 8 — Include Return Paths

Why is drawing only Browser → API while ignoring responses incomplete?

**Answer:** Response/error bodies, headers, caches, and logs can **disclose sensitive data**. Models must examine outbound data and derived copies.

### Exercise 9 — Boundaries Inside One VPC

Loan service and Database share one private subnet. Can a trust boundary still exist between them?

**Answer:** Yes. Service identities, DB roles, secrets, data read/write rights, and transaction rules form authority boundaries regardless of shared subnets.

### Exercise 10 — Gateway Header

Loan API trusts `X-User-Id` injected by the gateway. However, a direct network path to Loan API lets clients send that header themselves. Which control failed?

**Answer:** Unprotected **boundary identity propagation**. Block direct bypass paths, authenticate callers, and trust identity headers only from managed components that strip client-supplied copies.

### Exercise 11 — STRIDE Spoofing

A request presents a token whose issuer and audience go unchecked to impersonate another service. Which category applies?

**Answer:** **Spoofing**; enforce service authentication and strict token/trust validation.

### Exercise 12 — STRIDE Tampering

A read-only staff role can improperly edit loan `status`. Which category fits?

**Answer:** **Tampering**, likely paired with **Elevation of Privilege** if invoking unauthorized capabilities. Enforce authorization and scoped DB roles/transactions.

### Exercise 13 — STRIDE Repudiation

Staff deletes a record, yet audits record neither actor identity nor reliable proof of who performed it. Which category fits?

**Answer:** **Repudiation**. Require verified identities, tamper-resistant audit trails, and traceability processes.

### Exercise 14 — STRIDE Information Disclosure

An API leaks another member's email to an unauthorized member. Which category?

**Answer:** **Information Disclosure**; enforce object-level authorization, minimal responses, and safe caching.

### Exercise 15 — STRIDE Denial of Service

Unbounded uploads exhaust worker RAM. Which category?

**Answer:** **Denial of Service**; enforce resource limits, streaming quotas, concurrency caps, and timeouts.

### Exercise 16 — STRIDE Elevation of Privilege

An untrusted PR CI job gains read access to production deploy tokens. Key risk category?

**Answer:** **Elevation of Privilege** across the pipeline boundary (potentially alongside spoofing/tampering). Isolate workflows and restrict credentials by branch/source trust.

### Exercise 17 — Not Six Confirmed Bugs

A team stamps all six STRIDE letters on every endpoint and announces "we found six vulnerabilities." What is wrong?

**Answer:** STRIDE supplies **prompting questions**, not verified findings. Document assumptions, evidence, and test confirmations.

### Exercise 18 — BOLA

`GET /loans/LN-777` exposes B's loan to A's token. Can making loan IDs harder to guess fix this alone?

**Answer:** No. Enforce **record and tenant authorization**, never relying on unguessable IDs instead of access control.

### Exercise 19 — Function-Level Authorization

A normal member successfully runs `DELETE /admin/users/MB-009`. What check is likely missing?

**Answer:** **Function-level authorization** restricting admin capabilities (plus object scope checks if admin roles themselves are scoped).

### Exercise 20 — CORS

An API enables CORS for one trusted origin only. Can it drop bearer-token checks assuming no other client can call it?

**Answer:** No. CORS is not server-side authorization and does not block non-browser HTTP clients.

### Exercise 21 — CSRF

An app authenticates via browser-managed session cookies on state-changing routes. Does HTTPS alone stop CSRF?

**Answer:** No. Implement CSRF tokens, appropriate `SameSite` cookies, `Origin` checks, and server-side authz per contract; HTTPS protects transport only.

### Exercise 22 — XSS

User-submitted book descriptions get injected raw as HTML. Which controls are needed?

**Answer:** Context-appropriate HTML output encoding/sanitization, avoiding unsafe DOM/HTML sinks, and CSP as defense in depth. Never trust data merely because it came from the DB.

### Exercise 23 — SQL Injection

A developer concatenates `book_id` directly into a SQL string. Preferred fix?

**Answer:** **Parameter binding**, schema/length validation, least-privilege DB roles, and never interpolating raw input as identifiers.

### Exercise 24 — SQL Sort Identifier

An API accepts `sort_by` choosing a SQL column. Why don't value placeholders suffice?

**Answer:** Column names are **SQL identifiers** and cannot normally be bound as values. Map caller choices via a hardcoded allowlist of valid columns/directions.

### Exercise 25 — Client Validation

The UI hides `borrower_id`, yet clients craft raw JSON. Should the server trust body IDs as verified identity?

**Answer:** No. Use server-verified identity contexts and authorization; hidden UI fields create no trust boundary.

### Exercise 26 — File Extensions

Client uploads `cover.jpg` with `Content-Type: image/jpeg`. May the server skip inspecting bytes as a safe JPEG?

**Answer:** No. Client filenames and content headers prove nothing about actual bytes. Validate content, use hardened sandboxed decoders, cap resources, and lock storage ACLs.

### Exercise 27 — DoS via Valid Data

A syntactically valid image decompresses to huge dimensions, exhausting worker RAM. Is this a threat even without malware?

**Answer:** Yes. Enforce compressed byte caps, pixel bounds, timeouts, memory limits, and concurrency caps.

### Exercise 28 — Upload Paths and Filenames

The server uses the client's filename directly as a filesystem path in a writable directory. What should change?

**Answer:** Generate server-managed names/keys, sanitize/confine paths, restrict directory permissions, and keep the original filename solely as safely encoded display metadata.

### Exercise 29 — SSRF

A server fetches user-supplied URLs. Why is internal network reachability dangerous?

**Answer:** External callers can coerce the server into leveraging its **broader network access** to probe internal endpoints unreachable externally. Enforce scheme/host allowlists, post-DNS IP checks, redirect limits, egress rules, and minimal fetcher privileges.

### Exercise 30 — SSRF via Redirects

The app validates the initial URL's domain, yet the HTTP client follows redirects to different targets automatically. What is missing?

**Answer:** Validate **every redirect hop**, cap redirect count, and verify scheme, port, host/IP, and egress policy at each step.

### Exercise 31 — DNS Check vs. Connect

An app resolves DNS to verify IP, then the HTTP library resolves again before connecting. Why does risk remain?

**Answer:** Returned IPs can change between lookups. Bind connections directly to the verified IP or isolate fetchers behind strict network egress controls blocking forbidden ranges.

### Exercise 32 — Never Test Unauthorized Live Infrastructure

To verify SSRF controls, should engineers target real production cloud metadata endpoints outside authorized test scope?

**Answer:** No. Stand up **authorized lab mock endpoints** and inspect egress deny rules within approved test plans.

### Exercise 33 — DB Roles

Loan service only reads/writes `loans`, yet its DB credential can drop any table. Which principle is violated?

**Answer:** **Least privilege**; restrict roles strictly to needed tables/operations and isolate migration/admin credentials.

### Exercise 34 — Private Backups

Backups contain personal data, yet the bucket is left public "for quick restores." What risk arises?

**Answer:** **Information Disclosure** and policy breach. Require private defaults, scoped IAM, encryption/key protection, and continuous exposure monitoring.

### Exercise 35 — Replication vs. Backup

An admin accidentally drops a table and changes replicate immediately. Do three synchronous replicas guarantee recovery?

**Answer:** No. Point-in-time historical backups and tested restore plans are required; replication spreads logical deletions.

### Exercise 36 — Privileged Containers

A container runs a web process with unnecessary host mounts and elevated capabilities. How does this impact the threat model?

**Answer:** It expands **blast radius** upon compromise. Strip privileges, drop host mounts, enforce runtime profiles, run non-root, and isolate workloads.

### Exercise 37 — Internal Networks

Member service listens on private IPs only. Should service auth and authz be skipped because it isn't public?

**Answer:** No. Compromised neighbors or misrouted paths still exist; combine network policies, service identity, and operation-level authorization.

### Exercise 38 — mTLS and Authz

Loan service holds a valid mTLS cert yet tries deleting member records outside its duties. Should Member service allow it automatically?

**Answer:** No. mTLS authenticates service identity; **operation-level authorization** must still deny unauthorized calls.

### Exercise 39 — Replayed Events

Notification consumer receives duplicate `event_id` due to broker retries. Is sending two duplicate emails per event still idempotent?

**Answer:** No, if the contract specifies one logical notification per event. Implement deduplication/idempotency and side-effect reconciliation, accounting for email-provider semantics.

### Exercise 40 — Unauthorized Event Producers

An authenticated service lacks authority to emit `LoanReturned`. If it tries publishing anyway, what must defend against it?

**Answer:** Topic-level **producer ACLs**, service identity checks, and consumer provenance/event-type authorization—not JSON schema alone.

### Exercise 41 — CI/CD Boundary

An external contributor's pull request runs on a runner carrying production deploy tokens. What boundary is crossed?

**Answer:** **Untrusted code crossing into a privileged build environment**. Separate workflows, limit secrets, require reviews, and issue scoped credentials.

### Exercise 42 — Familiar Dependencies

A dependency is popular on the registry. Can version pinning, provenance checks, and vulnerability monitoring be skipped?

**Answer:** No. Maintain dependency inventories, deliberate version pins, provenance/verification checks, and patching workflows.

### Exercise 43 — Threat Models Missing Response Checks

An API returns `403` correctly while leaking private fields inside the error payload. Has authorization preserved confidentiality?

**Answer:** No. Status `403` fails confidentiality if **error bodies, logs, or caches** leak records. Test full responses and side channels.

### Exercise 44 — Control Classification

Match each control to its primary category:

1. Object-level authorization.
2. Admin access audit logs.
3. Restoring from backup after accidental deletion.

**Answer:** (1) preventive; (2) detective/accountability; (3) recovery. Controls may span multiple functions yet never replace independent layers.

### Exercise 45 — Residual Risk

Because the API uses rate limiting, the team records "DoS risk = 0." Why is this unfounded?

**Answer:** Rate limits apply only per policy and layer; bypasses, heavy queries, or downstream failures still occur. Track **residual risk** backed by metrics and tests.

### Exercise 46 — Risk Priority

Scenario A: reproducible BOLA leaking PII on a public API. Scenario B: minor internal UI label glitch. Should priority follow raw ticket counts alone?

**Answer:** No. Weigh impact, exposure, exploit evidence, and remediation effort; Scenario A demands higher urgency under stated facts.

### Exercise 47 — Model Scope

A diagram shows only "Browser → API" while the real system uses DBs, brokers, uploads, and CI. Is this sufficient for a full-system assessment?

**Answer:** No. Critical data and authority paths are omitted; expand the DFD/attack surface or explicitly declare excluded scope.

### Exercise 48 — Are Trace IDs Secrets?

An app allows viewing any loan if callers supply its matching `request_id`. Is this valid authorization?

**Answer:** No. Correlation/trace IDs support observability, not access credentials. Enforce verified identity and resource policy.

### Exercise 49 — Better Verification Test

For BOLA, compare two tests:

- Test handler with User A accessing User A's record.
- End-to-end API test with User A requesting User B's record, asserting no leak.

Which directly verifies the threat?

**Answer:** The second (**negative cross-user integration test**), directly probing boundary enforcement across users. Pair it with the happy-path test plus export/batch coverage.

### Exercise 50 — Turning Models into Action

A team drafts 40 scenarios with no owners, priorities, controls, tests, or review dates. Is the threat modeling deliverable complete?

**Answer:** No. Deliver an actionable **risk register with evidence, owners, treatment decisions, verification tests, and review cadence**. Listing scenarios is only one step.

## 33. Practical Threat Modeling Checklist

| Question | Required Evidence or Decision |
| --- | --- |
| Are system purpose and scope clear? | Features, environment, roles, and explicitly excluded scope. |
| Which assets need protection? | Data classifications, admin authority, secrets, availability targets. |
| Which business invariants must hold? | Ownership, tenancy, stock limits, transactions, allowed outputs. |
| Are CIA and adjacent properties distinct? | Confidentiality, integrity, availability, auth, privacy, audits. |
| Is the actor list realistic? | Guests, members, staff, service identities, third parties, operator errors. |
| Is the DFD complete enough? | External entities, processes, stores, request and return flows. |
| Are trust boundaries marked? | Browser–API, gateway–service, service–DB, broker, vendors, CI. |
| Is identity verified at each boundary? | Tokens, service identities, TLS policies, verification rules. |
| Is authorization enforced where effects occur? | Object-level, function-level, tenant, and DB permissions. |
| Are all caller-controlled inputs identified? | Paths, queries, bodies, files, headers, broker messages, vendor responses. |
| Are entry points inventoried? | APIs, uploads, webhooks, admin/debug endpoints, IPC. |
| Are internal and operational paths assessed? | CI, dependencies, IAM, secrets, backups, logs, operational jobs. |
| Was STRIDE used as a question guide? | Concrete scenarios rather than assuming six guaranteed bugs. |
| Does each scenario state asset, actor, path, impact? | Never vague entries like "might get hacked." |
| Are assumptions distinguished from confirmed bugs? | Evidence, confidence level, and verification status. |
| Does validation check schemas and bounds? | Types, lengths, business conditions, resource quotas. |
| Is injection prevented at every sink? | Parameterized SQL, HTML encoding, no shell concat, allowlisted identifiers. |
| Are browser boundaries covered? | XSS, CSRF, CORS, cookie flags, and session lifecycle. |
| Does server-side URL fetching control SSRF? | Scheme/host rules, post-DNS IP verification, redirects, egress policy. |
| Are file uploads thoroughly constrained? | Byte/type validation, isolated parsers, resource budgets, storage ACLs. |
| Do all services run with least privilege? | DB roles, service identities, filesystem ACLs, container capabilities. |
| Does networking pair segmentation with egress policy? | Never relying solely on private subnets. |
| Do events/webhooks authenticate origin and dedup? | Producer auth, schemas, event IDs, deduplication, retention. |
| Can logs, traces, or caches leak data? | Redaction, user-scoped cache keys, protected audits. |
| Are all data copies inventoried? | Primary DBs, replicas, backups, exports, indices, object storage. |
| Are backup/restore and incident plans ready? | RPO/RTO, restore drills, key recovery, response runbooks. |
| Are dependency, build, and deploy boundaries assessed? | CI secrets, artifact provenance, approvals, least privilege. |
| Does every control have an owner? | Named team responsible for implementation and checks. |
| Is the risk register prioritized? | Impact, likelihood, assumptions, owners, due dates. |
| Is residual risk documented? | Remaining risk and authorized risk-acceptance sign-off. |
| Are multi-identity negative tests present? | Cross-user/tenant, bad tokens, wrong roles, invalid schemas. |
| Are fault/resource tests run in authorized labs? | Timeouts, retries, oversized uploads, duplicate events, DB faults. |
| Are production configs checked, not only code? | IAM, ingress, storage ACLs, secret rotation, CI rules. |
| Are detection metrics/alerts configured? | Auth denials, anomalies, public storage alerts, uploads, retries, quotas. |
| Is a model review trigger defined? | Re-evaluate on new endpoints, services, data classes, permissions, or vendors. |
| Is security separated from mere HTTP 200 status? | Verify no leaks and preserved business invariants. |
| Are recovery paths verified? | Backups tested by actual restore exercises. |
| Are testing boundaries respected? | Test only authorized systems, data, and load limits. |

### 33.1. Deliverable Format for a Release Cycle

A practical package typically covers:

1. Scope statement and current DFD with trust boundaries.
2. Asset, role, sensitive-data, and business-invariant inventory.
3. Attack surface inventory spanning APIs, internal paths, and operations.
4. Threat register with IDs, actors, assumptions, impact/likelihood, and priority.
5. Existing controls, gaps, and owned remediation tasks.
6. Verification tests and evidence for key controls.
7. Residual risk, acceptance sign-off, and review schedule.

Nothing mandates squeezing everything into one single file. What matters is **end-to-end traceability from risk → control → evidence → ownership**.

## 34. Summary

**Threat modeling** provides structured reasoning about risks emerging whenever software ingests input, enforces permissions, and interacts across components. Three anchor ideas to remember:

1. A **threat model** defines assets, protection goals, actors, impact paths, assumptions, controls, and residual risk.
2. The **attack surface** enumerates exposed touchpoints and capabilities—not only public URLs, but also files, queues, databases, admin tools, CI/CD, and vendors.
3. **Trust boundaries** mark crossings between domains of differing trust and authority—spanning browser–API, same-subnet services, workers and brokers, or pull requests and secret-bearing build pipelines.

An introductory modeling loop follows this sequence:

```text
Understand system and scope
        |
        v
List assets + invariants to protect
        |
        v
Draw DFD + data flows + trust boundaries
        |
        v
Identify actors and attack surfaces
        |
        v
Apply STRIDE questions + write concrete threat scenarios
        |
        v
Assess impact / likelihood / assumptions
        |
        v
Select preventive, detective, and recovery controls
        |
        v
Test + monitor + record residual risk / owners
        |
        v
Update as the system evolves
```

Core principles:

- **Authentication is not authorization:** logging in does not permit reading or editing every record. Owner, tenant, role, and business rules belong at authoritative servers/data stores.
- **Data does not become safe merely by passing a technical layer:** valid JSON, HTTPS, DNS, caches, and brokers do not verify business/permission validity. Track **provenance and destination context**.
- **Boundary controls must fit context:** SQL parameterization does not replace HTML encoding; TLS does not replace CSRF tokens; CORS is not server access control; rate limits do not replace resource quotas.
- **Internal networks and containers are not absolute guarantees:** service identities, IAM, egress rules, OS rights, secret boundaries, and scoped privileges still matter.
- **Persistent stores and copies are security assets:** backups, replicas, exports, logs, and object storage require permissions, retention, and recovery plans—not only the primary DB.
- **Distributed systems bring distinct threats:** retries repeat side effects, events can lack provenance, stale caches mislead decisions, and downstream faults disrupt critical paths.
- **Supply chains and operations belong in scope:** untrusted code, dependencies, build agents, and deploy secrets cross dangerous authority boundaries without isolation.
- **Threat models drive action, not abstract theory:** priority scenarios require owners, mitigations, verification tests, and review cycles; implemented controls still leave explicit residual risk.

Whenever designing a new feature, ask six questions: **"Which assets are affected? Who controls inputs or actions? Which trust boundaries do data cross? What can fail and with what impact? Which layers control that risk, and what evidence proves they work? If one control fails, how does the system detect and recover?"**

Answering these shifts you from **memorizing vulnerability names** toward **modeling, prioritizing, and verifying security** grounded directly in how programs, operating systems, networks, databases, and distributed services actually behave.
