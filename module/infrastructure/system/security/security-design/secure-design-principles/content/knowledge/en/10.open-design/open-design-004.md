# Designing for Public Reviewability

## Learning Objectives

After this lesson, you will be able to:

- Explain the **open design** principle: security must not depend primarily on outsiders not knowing the system's algorithms, structure, or control rules.
- Distinguish between **a publicly reviewable design**, **open-source software**, **publishing operational data**, and **exposing security secrets**.
- Prepare architecture documentation clear enough for independent reviewers to verify assets, trust boundaries, permission controls, failure paths, and security assumptions.
- Separate information appropriate to share with reviewers from secrets, personal data, system identifiers, and details that increase exploitation risk if published.
- Design a workflow for receiving review feedback, verifying findings, fixing issues, and updating documentation so reviews deliver real value before and after deployment.

## 1. What Is Open Design in Secure Design?

**Open design** is the principle of designing systems so that their security level **does not depend on keeping the mechanism or design itself secret**. If evaluators have enough information to understand the structure, algorithms, protocols, and protective assumptions, they still cannot bypass controls simply by knowing how those controls operate.

This aligns closely with the spirit of **Kerckhoffs's principle** in cryptography: a cryptosystem should remain secure when the mechanism is well known, provided the secret key remains protected. In application architecture, we can phrase it similarly: *an unauthorized actor must not be blocked from data merely because they do not know API names, ID formats, table schemas, or where developers placed permission checks*.

**Designing for public reviewability** is one way to apply open design. Architecture, API contracts, data flows, assumptions, and security decisions are stated clearly so an independent group can ask questions, check reasoning, and challenge claims. It does not mean all source code, live infrastructure diagrams, customer data, or secrets must be posted on the public Internet.

> **Core Invariant:** Assume an attacker already knows the authorization mechanism, endpoint names, and data formats; the system must still deny operations if that actor **lacks valid permission**. What must remain secret are values designed to be secret—such as signing keys, passwords, and credentials—not the existence of an authorization step.

### Three Comparative Examples

| Design Relying on Few People Knowing | Independently Reviewable Design | Why They Differ |
| --- | --- | --- |
| "Nobody knows `/internal/export-all`, so the endpoint needs no permission checks." | Every export endpoint authenticates, checks resource-level permissions, and scopes data. | Knowing a URL does not create permission. |
| "Document IDs are hard-to-guess UUIDs, so ownership verification is unnecessary." | The API verifies `principal`, `action`, `document`, and `tenant` on every read/export path. | Unpredictable IDs do not replace object-level authorization. |
| "The token-generation algorithm is secret, so standard signing isn't needed." | Uses a vetted signing/verification scheme; only the secret key is protected. | Knowing the algorithm does not allow forging signatures without the key. |

Open design **does not deny** the value of restricting sensitive information or withholding unnecessary implementation details. It requires that such concealment **never serve as the sole layer of defense** for critical assets.

## 2. Do Not Confuse Open Design with Related Concepts

| Concept | Practical Meaning | What Cannot Be Inferred |
| --- | --- | --- |
| **Open design** | Mechanisms can be understood and analyzed while security does not depend on hiding how they work. | Does not automatically mean open-source or exempt from information governance. |
| **Publicly reviewable design** | Descriptions have sufficient detail and an appropriate disclosure tier so outsiders/independent reviewers can evaluate them. | Does not mean publishing secrets, production configs, or customer data. |
| **Open source** | Source code is shared under an applicable license. | Public source does not guarantee thorough review or absence of vulnerabilities. |
| **Security by obscurity** | Relies on adversaries not knowing a mechanism, interface, or weakness. | Cannot replace authentication, authorization, cryptography, or trust-boundary defenses. |
| **Responsible disclosure** | Receiving and coordinating vulnerability reports in a way that limits harm to users. | Does not require publishing exploit specifics before remediation is ready. |
| **Transparency / auditability** | Ability to explain decisions and trace design, testing, and operational evidence. | Transparency must not put tokens, personal data, or secrets into logs or docs. |

A closed-source project can still uphold open design by publishing protocol specifications, authorization models, security assumptions, and enabling independent assessment within an appropriate scope. Conversely, an open repository can still be insecure if the runtime allows bypassing access controls along a path reviewers overlooked.

## 3. Why Independent Review Makes Designs More Secure

Builders of a feature naturally focus on the **happy path**: the client sends a valid request, middleware runs, policy returns `ALLOW`, the app processes and returns data. Independent reviewers ask questions the implementation team may miss: *What if middleware is bypassed? What if the policy service times out? What if a user switches tenants? What if a worker receives a stale message?*

Reviews can deliver the following benefits:

1. **Uncovering hidden assumptions:** such as "all traffic passes through the gateway," even though workers can call internal APIs directly.
2. **Spotting missing controls:** such as authentication existing without object-level authorization on a file-download route.
3. **Catching overly broad permissions:** an API's machine identity can read every bucket even when it only needs the current tenant's data.
4. **Exposing fail-open paths:** when a security dependency errors, the feature skips checks to preserve availability.
5. **Detecting shared dependencies:** two protection layers share the same config or both allow an unsafe fallback.
6. **Improving verifiability:** decisions gain explicit criteria for writing tests, collecting evidence, and re-evaluating after changes.

However, **review alone does not guarantee absolute security**. Documentation may be incomplete; reviewers may lack context; the implementation may diverge from the design; and new bugs may be introduced afterward. Therefore, link reviews with testing, actual configuration checks, operations, and re-reviews whenever architecture changes.

### A "Readable" Design Is More Than a Pretty Diagram

A diagram full of boxes that fails to show what data crosses boundaries or who may call an API is hard to verify. Good reviewable documentation must **state rules falsifiable by tests**. For example, instead of writing "the API uses strong authorization," write:

> For every request to download a private document, the API returns content only after verifying identity and receiving a valid `ALLOW` decision for that exact document, action, and tenant. If policy evaluation fails, return neither content nor a valid download URL.

This rule lets reviewers design negative tests and probe every branch.

## 4. What to Publish vs. What to Protect

Open design wants security mechanisms to be **analyzable**, yet publishing documentation requires **information classification**. Not everyone needs the exact same level of detail.

| Information Group | Shareable for Review | Conditions and Caveats |
| --- | --- | --- |
| **Objectives and protected assets** | Data categories, confidentiality/integrity/availability requirements, role model | Use categories and dummy data; avoid real customer names or records. |
| **Logical data flows** | Client → API → policy → storage; queue → worker; trust boundaries | Use functional names; omit host addresses or production identifiers. |
| **Control contracts** | `ALLOW/DENY/ERROR` rules, resource permissions, signed token/URL constraints | Describe mechanisms and conditions; exclude live secrets or real tokens. |
| **Protocol specifications** | Auth type, replay protection, state transitions, error conditions | Publish enough to evaluate; omit exploit specifics tied to a live vulnerable system. |
| **Threat models and residual risk** | Actors, scenarios, assumptions, mitigations, and verification plan | Can maintain a public overview and a restricted annex for unpatched issues. |
| **Test evidence** | Criteria, methodology, summary results, or tests on sample data | Never distribute logs containing PII, keys, or sensitive internal paths. |
| **Detailed configs and infrastructure** | Policy templates or sanitized configurations | Do not share real internal IPs, accounts, admin endpoints, secrets, or harmful topology details. |
| **Unpatched vulnerabilities** | Controlled descriptions for remediation teams and authorized reviewers | Coordinate fixes before deciding on broader disclosure scope. |

**Classifying documentation does not mean hiding weak designs.** If a security conclusion depends on details that cannot be shared broadly, authorized independent reviewers can inspect those details via an appropriate channel, or the design must provide other convincing specs and tests. Never use "internal" as an excuse to dodge why an access path is valid.

### Three Often-Useful Sharing Tiers

- **Broadly shared documentation:** logical architecture, protection functional specs, system boundaries, trust-boundary diagrams, resolved scenarios, and vulnerability reporting instructions.
- **Authorized reviewer documentation:** implementation details needed for verification, sensitive endpoint inventories, test results, and access-controlled configurations.
- **Restricted operational data:** secrets, keys, tokens, customer data, accounts, credentials, and real administrative access paths. These **must not appear in general review packages**.

Sharing tiers are an example of organizing information, not a mandatory classification standard. Exact scope must follow organizational policy, privacy obligations, and system risk.

## 5. Questions Architecture Documentation Must Answer

A publicly reviewable design does not need to be long, but it must provide **enough evidence for critical security decisions**:

| Topic | What Reviewers Need to Understand | Signs of Missing Information |
| --- | --- | --- |
| **Assets** | Which data or functions require protection? | "Important data" without defining contents or impact. |
| **Actors** | Who can call, who holds admin rights, who controls inputs? | Drawing only "User" without distinguishing regular users, admins, and services. |
| **Trust boundaries** | Where do data or privileges cross from less-trusted to more-trusted zones? | Missing client/API, queue/worker, or API/storage boundaries. |
| **Data flows** | What data moves, where is it stored, who reads/writes it? | Diagrams without data types or storage locations. |
| **Access decisions** | Who can read, edit, export, delete, or share, and on which objects? | Writing only "has login" or "secure API." |
| **Failure modes** | How are timeouts, missing policies, stale caches, and expired tokens handled? | Omitting error branches or defaulting to allow. |
| **Service privileges** | What permissions do APIs/workers hold on DB, storage, queues, and IAM? | "The service is internal so it's trusted." |
| **Data protection** | What state is sensitive data in, and how is it stored/moved/deleted? | Cannot trace where data exits the system. |
| **Testing and evidence** | Which negative scenarios prove the security conditions? | No tests for unauthorized actors or dependency failures. |
| **Limits and residual risk** | What remains unverified or only partially mitigated? | Unsubstantiated claims of "100% secure." |

Explicitly record **assumptions** and **out-of-scope items**. For instance: "This review covers document read and export APIs; it excludes the storage admin console, which will be reviewed separately before production launch." Honest boundaries help others pinpoint what still needs review.

## 6. End-to-End Example: Multi-Tenant Document Sharing API

Suppose a SaaS platform stores private files for multiple organizations. Users can view, edit, create sharing links, and export documents. The API calls a policy service, stores content in object storage, and background workers generate previews. The review objective is verifying **no user or service exceeds its granted permissions**, even when all endpoint names and processing flows are known.

### Shareable Logical Architecture

```mermaid
flowchart LR
    U["Authenticated / unauthenticated client"] -->|"HTTPS, requests and tokens"| G["Gateway"]
    G --> A["Document API"]
    A -->|"principal, action, resource, tenant"| P["Policy Service"]
    P -->|"ALLOW / DENY / ERROR"| A
    A -->|"metadata"| M[("Document DB")]
    A -->|"only after ALLOW"| S[("Private Object Storage")]
    A -->|"scoped job"| Q["Queue"]
    Q --> W["Preview Worker"]
    W -->|"restricted machine rights"| S
    A -.-> L["Audit / Monitoring"]
    W -.-> L
```

Boundaries to discuss: **client → gateway/API**, **API → policy engine**, **API/worker → storage**, **queue → worker**, and **audit/operations paths**. The diagram intentionally uses logical component names; there is no need to publish production hostnames, internal IPs, buckets, or system keys.

### Authorization Decision Description for Reviewers to Challenge

1. **Authentication:** the API verifies identity or a valid sharing capability; tokens are never trusted solely because a payload contains `role` or `tenant`.
2. **Resource resolution:** document metadata and tenant come from server-protected sources; client-submitted fields are never treated as proof of ownership.
3. **Authorization:** the API serves content or issues access URLs only after an `ALLOW` decision for the exact principal, action, object, and conditions.
4. **Secure defaults:** `DENY`, missing policies, and error/timeout outcomes **grant no access**; error paths never generate signed URLs or pre-authorized jobs.
5. **Background tasks:** workers verify jobs originate from authorized sources, remain in scope, and match valid state; machine identities hold only enough rights to read target objects and write required previews.
6. **Sharing:** links carry explicit expiration and scope. If immediate permission revocation is required, the design needs an appropriate check/revocation mechanism; do not assume signed URLs automatically become invalid when user roles change.

Reviewers do not need real customer IDs to ask: "Can a tenant A user guess a tenant B document ID? If so, which step blocks reading?" If the answer is "IDs cannot be guessed," the design relies on hiding identifiers rather than access control.

### Two Attack Paths to Explain Openly

**Scenario T1 – Cross-tenant read:** logged-in user A sends `GET /documents/{id}` with document B's ID. Gateway and authentication may both pass; **object-level authorization** in the API must deny it. If the API's machine identity can read document B, storage IAM should narrow scope where feasible to limit impact, without replacing business guards.

**Scenario T2 – Policy engine timeout:** the API times out awaiting a permission decision. Reviewable behavior must state explicitly: **serve no data, issue no valid signed URLs, enqueue no unauthorized tasks**. Return an appropriate dependency error and emit operational telemetry; never convert an *unverified* state into `ALLOW`.

## 7. Design Clear Enough to Verify with Code and Tests

A common flawed protection pattern:

```python
# ANTI-PATTERN: do not use in real systems.
def download_document(user, document_id, policy, storage):
    try:
        decision = policy.can_read(user, document_id)
    except TimeoutError:
        decision = True  # Bug: permission granted by a timeout.

    if decision:
        return storage.read(document_id)
    raise Forbidden()
```

In this code, a reviewer immediately sees an authorization check that fails open during dependency outages. Fixing it requires clarifying the **decision contract**, not just renaming variables:

```python
from enum import Enum


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


def download_document(identity, document_id, documents, authorizer):
    if identity is None or not identity.verified:
        raise Unauthorized()

    doc = documents.get_metadata(document_id)
    if doc is None:
        raise NotFound()

    try:
        decision = authorizer.evaluate(
            principal=identity.id,
            action="document:download",
            resource=doc.id,
            tenant=doc.tenant_id,
        )
    except AuthorizationServiceError:
        raise ServiceUnavailable()  # Do not serve content if unverified.

    if decision is Decision.DENY:
        raise Forbidden()
    if decision is not Decision.ALLOW:
        raise ServiceUnavailable()  # Includes INDETERMINATE / out-of-contract values.

    return documents.read_content(doc.storage_key)
```

This is **illustrative code**, not a complete production implementation. You must also handle unexpected errors by denying access, constrain service-account privileges, avoid leaking document existence through error codes where required, and prevent unauthorized changes to permissions/resources between check and read (TOCTOU). What helps reviewability is explicitly expressing the rule **only `ALLOW` passes the guard**.

### Permission Matrix to Clarify Semantics

| Subject | Read Document | Edit Content | Create Share Link | Tenant Administration |
| --- | --- | --- | --- | --- |
| Owner | Within active permission scope | Owned documents | If policy permits | Not implicitly an admin |
| Invited viewer | Shared documents only | No | No | No |
| Authorized editor | Assigned documents | Assigned documents | Only with separate share permission | No |
| Preview worker | Read objects of valid jobs | Write output in restricted area | No | No |
| Organization admin | Per defined content-management rules | Not implicitly on every document | Within delegated management scope | Only managed tenant |

If a feature defines exceptions, document the **specific exception** and proof of authority rather than treating the word "admin" as a blanket answer for every action.

## 8. Public Review Starts with Threat Modeling, Not Dumping Docs for Comments

To keep reviews focused, the design team should provide a consistent threat model:

1. **Assets and goals:** per-tenant data confidentiality, integrity of share actions, permission revocation, and availability under dependency failure.
2. **Actors and entry points:** regular users, users whose access was revoked, stolen-token holders, API partners, workers, and operators.
3. **Trust boundaries:** explicitly identify which components handle client-controlled input and where machine privileges exceed user privileges.
4. **Normal and failure flows:** `ALLOW`, `DENY`, timeouts, stale caches, replayed jobs, unvalidated files, and invalid state transitions.
5. **Assumptions:** e.g., the identity service issues validly signed tokens; storage is private by default; service accounts are not shared across tenants if strict isolation is required.
6. **Safeguards:** API guards, infrastructure IAM, resource limits, auditing, token/sharing controls, rate limits, and recovery mechanisms.
7. **Evidence and residual risk:** negative tests, dependency fault tests, live privilege checks, and what remains untested or conditionally accepted.

### Threat–Control Table for the Review Package

| Scenario | Risk | Primary Control | Must Prove |
| --- | --- | --- | --- |
| User A submits document B's ID | Cross-tenant data read | Object-level authorization on all read/preview/export paths | A receives no bytes of B even with exact ID. |
| Policy service timeout | Unintended access grant | Fail secure; only valid `ALLOW` proceeds | No signed URLs/jobs/content created on timeout. |
| Worker receives spoofed message | Unauthorized task execution | Verify job source, scope, state, and machine rights | Messages lacking valid decisions are not executed. |
| Share link leaks | Unintended document read while link active | Scope/TTL, link protection, policy-aligned revocation | Expired links fail; revocation takes effect as required. |
| User changes role or tenant | Stale authorization cache grants old rights | Context binding, TTL/invalidation, validity checks | Permission revocation takes effect within stated bounds. |
| Admin or worker compromised | Blast radius expanded by over-privileged identity | Least privilege and layered controls | Restricted identity cannot read/delete out of scope. |

**STRIDE** can broaden risk categories (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege), yet it does not replace concrete business scenarios. Reviewers need to see **the exact path leading to an impact**, not just category labels.

## 9. Writing ADRs and Security Decisions Others Can Challenge

An **Architecture Decision Record (ADR)** is a concise record capturing context, options, rationale, and consequences of an architectural decision. For reviewable designs, ADRs should record rejected options, assumptions, and required tests—not merely announce "we picked Solution A."

Sample template (illustrative data containing no real infrastructure identifiers):

```yaml
decision_id: ADR-SEC-004
title: object-level-authorization-for-document-download
status: proposed
context:
  - documents-are-private-per-tenant
  - users-can-know-document-identifiers
security_goal:
  - reject-cross-tenant-read
  - reject-on-policy-error
considered_options:
  - route-secrecy-only
  - gateway-authentication-only
  - api-object-authorization-plus-storage-scoping
chosen: api-object-authorization-plus-storage-scoping
rationale:
  - possession-of-id-is-not-proof-of-authorization
  - gateway-authentication-does-not-prove-resource-ownership
  - machine-identity-scoping-reduces-impact-of-api-compromise
assumptions:
  - resource-tenant-metadata-is-server-controlled
  - policy-evaluation-returns-explicit-decisions
required_tests:
  - cross-tenant-download-is-denied
  - policy-timeout-returns-no-content
  - preview-and-export-use-equivalent-authorization
open_questions:
  - bound-for-permission-revocation-propagation
owner: document-security-review
```

When an ADR documents **rejected options**, reviewers can probe why gateway-only wasn't sufficient or whether live storage rights match the design. Statuses `proposed`/`accepted`/`superseded` and update history prevent reusing outdated arguments after architecture evolves.

### Effective Review Questions

- "Which assumption makes this control work? If that assumption fails, which assets are exposed?"
- "If an attacker knows the exact URL, flow diagram, and policy, where are they still blocked?"
- "If the policy service times out, how is the result classified and what is allowed to proceed?"
- "Do read, preview, direct download, and worker endpoints share the same authorization invariant?"
- "Are service-account permissions narrower than admin permissions? Is there verified IAM test evidence?"
- "Does the design require keeping anything secret, and is that a true secret or just system logic?"

## 10. Workflow for Preparing, Sharing, and Processing Reviews

### Step 1 — Define Review Scope and Objectives

Select the features and decisions needing scrutiny: e.g., per-tenant document downloads, sharing links, or policy-service error handling. State what reviewers can verify, cannot yet verify, and which data cannot be supplied.

### Step 2 — Standardize Technical Artifacts

Prepare data-flow diagrams, trust boundaries, role/action/resource models, state machines where transitions exist, threat–control matrices, ADRs, and negative tests. Use consistent logical component names and clearly annotate error states.

### Step 3 — Classify, Sanitize, and Vet Sharing Scope

Produce a shareable edition by **removing secrets, tokens, PII, real internal addresses, sensitive logs, and customer data**. Use dummy values while preserving exact logic so reviewers can reproduce the reasoning. For unresolved findings, define a restricted channel and secure handling workflow.

### Step 4 — Invite the Right Expertise and Ask Targeted Questions

Combine business, architecture, security, operations, and privacy perspectives as appropriate; optionally invite independent external reviewers. Send explicit criteria—"Look for cross-tenant read paths or timeout bypasses"—rather than just asking "Does this design look okay?"

### Step 5 — Track Findings Traceably

Each comment should note scenario, conditions, asset, impact, evidence, priority, owner, and disposition. Do not dismiss a critique just because a reviewer did not know an internal component name; clarify missing context while respecting disclosure boundaries.

### Step 6 — Verify with Tests and Update the Design

Cross-check critiques against the threat model, negative tests, dependency fault simulations, and permitted IAM checks. Update diagrams/ADRs alongside live code or configuration; never treat a verbal reassurance as proof of remediation.

### Step 7 — Communicate Outcomes Appropriately and Sustain Review

Publish updates and residual risks at the permitted information tier. Record versions, decisions, and re-review dates. Trigger reviews automatically when adding endpoints, modifying service privileges, adopting external services, exposing new data, or changing error handling.

**Operational note:** some findings may require private security channels to reduce exploitation risk before patches ship. Open design is a mechanism for **evaluating designs**, not a mandate to publish exploitable bug details immediately.

## 11. Verification: "Knowing the Design Still Prevents Privilege Bypass"

Testing aligned with open design should begin with the assumption that the tester **already knows full request formats, IDs, API paths, and processing order**. The goal is to prove the system relies on valid decisions rather than client ignorance.

| Scenario | Expected Outcome | Significance for Open Design |
| --- | --- | --- |
| User A knows exact document B ID | API denies all unauthorized read and export paths | Secret IDs are not a security condition. |
| User knows admin endpoint URL | Action blocked without properly scoped admin permission | Route names are not secrets replacing authorization. |
| Caller knows token structure but lacks signing key | Forged or badly signed token rejected | Protection rests on cryptography and keys, not hidden token formats. |
| Policy service timeout | Returns no data and creates no sensitive tasks | Failure paths reveal no bypasses. |
| Endpoint called directly bypassing UI | API enforces authentication and authorization | Hidden UI buttons are not controls. |
| Worker receives out-of-scope job | Worker rejects or IAM/storage blocks | Machine identity and job validation are explicitly enforced. |
| Link expired or revoked per design | Download fails once invalidation condition applies | Capability limits are independently testable. |
| Diagrams/specs published, production config drifts | Regression tests catch drift | Security is not only true on paper. |

### Behavior-Driven Test Scenarios

```text
Given: User A belongs to tenant A; D belongs to tenant B.
And: A knows the exact documentId, endpoint name, and request structure.
When: A calls GET /documents/{D}/download.
Then: Content of D is not returned, and no valid download URL is issued.

Given: A private-data read request requires a policy decision.
When: The policy service is simulated to time out.
Then: No read operation or unauthorized job enqueue occurs.
And: Appropriate operational error telemetry is recorded without logging secrets.

Given: A non-admin user knows the role-assignment route.
When: The user calls the API directly with a syntactically valid request.
Then: IAM permissions or business roles remain unchanged.
```

Do not check only for HTTP `403` or `503`: inspect **actual side effects** in storage, databases, queues, IAM, and signed URLs. An endpoint could return an error after already publishing a message or altering permissions. Reviewers should insist on reproducible evidence.

### What Makes Good Evidence?

Reliable evidence states **initial conditions, inputs, expected behavior, observed outcomes, environment, and design/policy version**. Never offer a UI screenshot lacking permission and data details as proof of system-wide coverage. For external reviews, supply tests over synthetic data or reproducible descriptions without sharing real customer data.

## 12. Trade-Offs and Limits of Public Reviewability

### Not Every Design Should Publish the Same Detail Level

Organizations must safeguard data, trade secrets, production systems, and details that raise risk if leaked. Good reviews **separate the logic needed for understanding from real data and sensitive operational specifics**, while giving authorized reviewers access to deeper details when necessary. Sharing too little turns reviews into rubber stamps; sharing indiscriminately introduces new risk.

### Public Source Code Does Not Replace Design Audits

A repository may contain hundreds of thousands of lines and many dependency versions yet lack an asset map, assumptions, error paths, and service roles. Reviewers cannot infer coverage merely from an open repository. Combining diagrams, ADRs, tests, config checks, and runtime evidence explains the system far better.

### Pre-Deployment Review Does Not Guarantee Post-Deployment Configuration

IAM privileges can widen, debug endpoints can be enabled, and new plugins can introduce data paths. Define **re-review triggers** and drift detection between specification and live systems. Review must be a continuous change-governance loop, not a one-time event.

### Avoid Confusing Transparency with Exposing Secrets

You can publicly state that the system uses digital signatures to validate tokens and explain the verification flow; **never publish live secret keys**. You can explain document-sharing rules and URL lifetimes; **never put real users' active signed URLs** in documentation. You can describe the role of gateways and network policies; **you do not need to publish detailed production addressing diagrams**.

## 13. Practice Exercise: Publicly Reviewing a Security Decision

**Context:** An app lets customers view invoices via URLs containing long, hard-to-guess codes. The team says: "Only people with the URL can view it, so we don't need login or permission checks." The published architecture doc has one "Billing API" box with no description of issuing, revoking, or sharing links. The API also has a bulk invoice download feature keyed by customer ID.

### Tasks

1. **Identify assets and trust boundaries:** invoice data, customer info, client → API, API → storage; who can hold, copy, or leak the URL?
2. **Analyze assumptions:** is the hard-to-guess code a formally designed *bearer capability*, or just a document ID? Contrast scope, lifetime, revocation, and distribution.
3. **Propose two designs:** one view path requiring login + object-level authorization; one sharing path using an intentionally scoped, time-bound capability. Specify controls for each.
4. **Write a reviewable doc set:** logical diagram, rules on who can create links, shareable information tier, timeout behavior, and an ADR explaining why "keeping the URL path secret" is not the sole control.
5. **Propose at least five negative tests:** user A knows invoice B's ID; unauthorized user creates a link; expired link; policy-revoked link; policy timeout; and bulk export cannot skip checks.

### Solution Hints

**Resource IDs** and **bearer capabilities** are not the same thing. A long, unpredictable ID is not automatically a capability with a sharing policy. If a product intentionally allows link-based access, manage the link as a **temporary right**: high-entropy unpredictable value, read-only scope for the exact document, expiration, secure transport/storage, and revocation matching requirements. Anyone holding the link can use its granted scope, so never write active links into logs, analytics, or public documentation.

For private document endpoints, check identity and permissions on **the specific invoice of the specific customer**. For bulk exports, verify export permissions and the resource set—never treat knowing a customer ID as sufficient proof. Tests must confirm zero data or export artifacts are generated on unauthorized requests, including during policy-service timeouts.

A reviewable write-up will describe both access paths and the residual risk of bearer links—such as recipients intentionally forwarding links during their valid window—rather than claiming URL randomness guarantees absolute secrecy.

## 14. Checklist for Designing for Public Reviewability

- [ ] Mechanism security **does not rest primarily on hiding endpoint names, IDs, algorithms, or architecture diagrams**.
- [ ] Values that truly must stay secret (keys, tokens, credentials, customer data) are separated from shareable descriptions.
- [ ] Documentation clearly identifies assets, actors, data flows, trust boundaries, machine permissions, and sensitive action paths.
- [ ] Rules for authentication, authorization, sharing, and error handling specify concrete, testable conditions on subject–action–resource.
- [ ] Hidden UI elements, hard-to-guess URLs, or "internal" service names never replace access controls.
- [ ] Threat model covers business-logic abuse, stale caches, bypass paths, timeouts, revoked permissions, and async jobs where relevant.
- [ ] Key decisions have ADRs with assumptions, considered options, rationale, limits, and residual risks.
- [ ] Public/restricted/sensitive docs are classified; secrets, personal data, real logs, and unneeded operational specifics are stripped from review packages.
- [ ] Channels exist to receive findings, evaluate them, verify via tests, assign owners, and update outcomes properly.
- [ ] Negative tests prove testers knowing full protocols/IDs still cannot gain unauthorized access.
- [ ] Live deployments, IAM privileges, and configs are verified; reviews re-trigger when attack surfaces or privilege boundaries change.
- [ ] Unpatched findings and sensitive exploit details flow through coordinated channels without reckless disclosure.

## Conclusion

**Designing for public reviewability** is a vital practice of **open design**: others can understand and scrutinize a mechanism without that understanding **weakening the system's security**. To achieve this, engineering teams must clearly document assets, trust boundaries, authorization decisions, failure branches, supporting controls, assumptions, and test evidence—while properly protecting values that are genuinely secret. Independent review paired with threat modeling, default deny, least privilege, defense in depth, and fail secure grounds architectural choices in evidence before launch and keeps verifying them as the system evolves.
