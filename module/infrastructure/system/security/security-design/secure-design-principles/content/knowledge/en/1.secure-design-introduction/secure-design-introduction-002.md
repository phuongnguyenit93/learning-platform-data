# Difference Between Secure Design and Secure Coding

A system can have clean, standards-compliant code, use up-to-date libraries, and pass routine security checks, yet still expose data. Sometimes the cause lies in **how the system is designed**: who is allowed to do what, which trust boundaries data crosses, which service holds which access rights, and how the system behaves when a component fails.

**Secure design** addresses these decisions at the architecture and system-behavior level. **Secure coding** turns those decisions into correct source code while avoiding vulnerabilities introduced during implementation. The two activities complement each other; doing one well cannot replace the other.

In the *Introduction to Secure Design* topic, distinguishing these two concepts helps apply principles such as **least privilege, secure by default, defense in depth, and failing securely** at the right level—while also knowing when to define trust boundaries, reduce the attack surface, or revisit an architectural decision before implementation.

## 1. What Do the Two Concepts Focus On?

### Secure Design: How Should the System Be Organized and Controlled?

Secure design is the process of defining requirements, boundaries, trust assumptions, data flows, and protective mechanisms from analysis and design onward, and continuing to review them as the system evolves. Typical questions include:

- Which data is sensitive? Who owns it and who actually has permission to access it?
- Which **trust boundaries** do users, browsers, APIs, internal services, and databases sit across?
- Where are authentication and authorization enforced? Is access constrained by resource, tenant, and action?
- If the authentication service does not respond, configuration is missing, or a component is compromised, does the system **fail securely** and limit blast radius?
- Which APIs, network ports, service permissions, and data actually need to be exposed?

Outputs of secure design may include data flow diagrams, threat models, authorization rules, Architecture Decision Records (ADRs), security requirements, and test criteria. Secure design is not a one-time document; assumptions must be re-examined when adding features or changing infrastructure.

### Secure Coding: How Should Each Mechanism Be Implemented Correctly?

Secure coding is writing, reviewing, and maintaining source code to protect confidentiality, integrity, and availability. Typical activities include:

- Validating and normalizing data at the proper entry point; using parameterized queries to prevent SQL injection.
- Hashing or verifying passwords with appropriate mechanisms; using maintained cryptographic libraries instead of inventing algorithms.
- Checking sessions, tokens, access rights, and expirations on every protected operation.
- Handling exceptions, timeouts, and errors so they do not inadvertently grant extra permissions or return sensitive data.
- Writing tests, performing code reviews, analyzing dependencies, and fixing bugs such as XSS, path traversal, and race conditions.

Secure coding answers **"how accurately is the mechanism implemented and how resistant is it to exploitation?"** However, if the design permits the wrong subject to access data, source code that faithfully implements that design will still be insecure.

## 2. Comparison by Decisions and Evidence

| Perspective | Secure Design | Secure Coding |
| --- | --- | --- |
| Core Question | *Should this interaction flow or permission be allowed to exist?* | *How should that interaction flow be implemented and controlled?* |
| Scope | Architecture, components, trust boundaries, policies, and data flows | Functions, API handlers, queries, libraries, configurations, and specific error handling |
| Primary Timing | Before implementation; revisited whenever architecture or requirements change | During and after implementation; via reviews, testing, and operations |
| Typical Artifacts | Threat models, data flow diagrams, permission matrices, security requirements, ADRs | Source code, automated tests, review/SAST results, patches |
| Typical Mistakes | Assuming internal networks are always safe; granting overly broad permissions; lacking tenant isolation | Missing an authorization check on an endpoint; SQL string concatenation; leaking stack traces |
| How Evaluated | Are threats identified and controlled directly within the design flow? | Is the mechanism implemented correctly and tested for invalid/failure cases? |

This boundary is not absolute: a piece of code can reveal a design flaw, and a design decision can directly affect how functions are written. The key is to **identify the right level to fix** so you do not merely patch symptoms.

## 3. End-to-End Example: Reporting API for Multiple Enterprises

Suppose a SaaS platform stores reports for multiple enterprises (*tenants*). Users of enterprise A may view A's reports, but must never view B's reports simply by changing an ID in the URL.

The security requirement should be expressed as an invariant:

> For every report read request, the server returns data only if the authenticated identity has `read` permission for **that specific report**, within the correct tenant context; if permission cannot be verified, deny access.

### 3.1. Code Looks Clean, but Authorization Design Is Missing

The following illustrative example avoids manual SQL concatenation, does not pass input to system commands, and handles missing records:

```ts
// Missing authorization check example: DO NOT use in production.
app.get('/reports/:id', async (req, res) => {
  const report = await reportRepository.findById(req.params.id);
  if (!report) return res.sendStatus(404);
  return res.json(report);
});
```

The primary flaw here is **Broken Object Level Authorization (BOLA/IDOR)**: the endpoint decides to return data solely based on whether the record exists, not on the caller's permission over the resource. Using random IDs, HTTPS, an ORM, or good linters does not solve this omission.

**What is needed at the design level:** define subjects, resources, actions, and authorization rules; design where policy enforcement happens and specify denial cases. A simple model:

```text
Subject (user/service identity)
    + action (read/update/delete)
    + resource (report belonging to which tenant)
    + context (role, state, authorized scope)
    → Allow / Deny decision
```

An illustrative coding-level implementation, using placeholder APIs instead of a specific library:

```ts
app.get('/reports/:id', async (req, res) => {
  const actor = requireAuthenticatedPrincipal(req); // Server verifies identity
  const report = await reportRepository.findById(req.params.id);

  if (!report) return res.sendStatus(404);
  if (!(await authorization.can(actor, 'read', report))) {
    return res.sendStatus(404); // Do not disclose existence of the report
  }

  return res.json(toAuthorizedResponse(report));
});
```

In a real environment, `requireAuthenticatedPrincipal`, `authorization.can`, and `toAuthorizedResponse` must be implemented, tested, and consistently applied components; tenant-based data filtering should also be reinforced at the query or data-access layer. Returning `404` instead of `403` is a **policy choice** to limit disclosing resource existence; it must be applied consistently and still logged internally as appropriate.

### 3.2. Trust Boundaries and Architectural Decisions

```mermaid
flowchart LR
    U[User / browser] -->|Untrusted requests by default| A[API]
    A --> I[Identity verification]
    I --> P[Policy check by resource and tenant]
    P -->|Allow| S[Report service]
    P -->|Deny or indeterminate| X[Deny]
    S --> D[(Report data store)]
    D --> S
    S --> A
    A --> U
```

Points to decide **before writing handlers**:

1. **Data classification:** Which reports and metadata are sensitive? Are there fields that must never appear in a response?
2. **Trust boundaries:** No parameter from the browser—including `tenantId`, `role`, or `reportId`—proves access rights on its own. The selected tenant must be verified on the server against the identity and its allowed scope.
3. **Source of authorization decisions:** Define a shared policy for resource permissions; clarify responsibilities across the API, business services, and data layer. Do not let one endpoint interpret permissions differently from another.
4. **Service privileges:** The account running the API should have only the data and operational permissions it needs. When multiple services exist, use separate identities and permissions for each.
5. **Failure mode:** If identity/permission cannot be verified or the policy evaluator does not respond, the request must be denied; the application must not default to "allow."
6. **Defense in depth:** Constrain queries by tenant, enforce permission checks at access boundaries, monitor anomalous behavior, and minimize returned data to what is needed.

This example shows that a handler patch only addresses one specific path; a clearly designed authorization rule also protects new APIs, background jobs, data export features, and service-to-service access.

## 4. One Principle, Two Levels of Application

| Principle | At the Secure Design Level | At the Secure Coding Level |
| --- | --- | --- |
| **Least privilege** | Separate service accounts; explicitly define permissions per role and resource | Use only necessary permissions; check permissions per operation; avoid broad keys/API tokens |
| **Secure by default** | Sensitive features, admin endpoints, and sharing permissions are closed unless explicitly allowed | Defaults do not open access; do not auto-enable debug mode or skip auth when config is missing |
| **Defense in depth** | Combine authentication, authorization, tenant isolation, network restrictions, event logging, and data controls | Input validation, parameterized queries, authorization checks, transport encryption, and controlled logging |
| **Fail securely** | Specify that if the policy service, secret store, or required component fails, deny or degrade safely | Do not use `catch` to auto-allow; error messages do not leak secrets; timeouts return appropriate errors |
| **Minimize attack surface** | Remove unnecessary APIs, isolate admin functions, reduce exposed network access and public data | Remove unused endpoints/handlers, disable debug, avoid shipping unused libraries or features |
| **Explicit trust boundaries** | Identify data/identities entering the system from browsers, partners, queues, and other services | Verify identity and validity at boundaries; do not treat unverified headers, claims, or parameters as trusted |

Defense in depth does not mean adding mechanisms arbitrarily: each layer must address a specific risk, have an owner, and be testable. For example, TLS protects data in transit but **does not replace** per-report access control checks.

## 5. Tracing a Decision from Architecture to Code

Consider the requirement "users may only download files owned by their own organization." We can turn this requirement into the following chain of evidence:

| Step | Questions / Required Evidence | Failure if Skipped |
| --- | --- | --- |
| Identify assets and subjects | Which tenant owns the file; which roles may read/delete/share it? | No precise definition of "permitted" |
| Analyze data flows | Which gateway, API, storage service, and CDN do download requests traverse? | A secondary file download path bypasses authorization checks |
| Define policies and boundaries | Who makes the decision, at what point, using which trusted attributes? | Trusting client-sent `tenantId` or defaulting to allow |
| Choose protective mechanisms | Object-level authorization, short-lived/narrowly scoped signed URLs, restricted storage permissions | Long-lived shared download URLs or inadvertently public storage |
| Implement | Verify identity/permissions, sign URLs securely, handle errors and logs | Wrong `if` condition, unbounded URL lifetime, token leakage |
| Verify | Test valid tenant, wrong tenant, expiration, missing identity, and policy service failure | Only testing the happy path, missing denial cases |

A pragmatic way to classify issues during review:

- If every handler implements the specification accurately yet unauthorized users still gain access under that specification, it is primarily a **design/policy issue**.
- If the "owner-only read" policy is clear but a handler skips it or evaluates the condition wrong, it is primarily a **coding/implementation issue**.
- If no consistent policy enforcement point exists and some handlers omit checks, you usually must **fix both**: establish the architectural mechanism and patch the specific call sites.

## 6. Integrating Secure Design and Secure Coding into the SDLC

Do not wait until the end of the project to run code scanners. A sound workflow for a new feature or major change:

1. **Clarify security requirements.** List assets, subjects, actions, and invariants such as "no cross-tenant access." Define denial conditions, data limits, and impacts when external dependencies fail.
2. **Map data flows and trust boundaries.** Mark untrusted data sources, identity verification points, authorization decision points, data stores, and outbound connections.
3. **Threat model.** Consider identity spoofing, data tampering, information disclosure, denial of service, and privilege escalation (STRIDE can serve as a prompting framework). Prioritize by likelihood and practical impact.
4. **Select and document controls.** Design least privilege, isolation, default policies, error paths, and additional defense layers. Record rationale for major decisions in architecture docs or ADRs.
5. **Implement and review code.** Use shared, tested security mechanisms; avoid duplicating authentication/authorization logic. Review both allowed and denied flows.
6. **Verify and operate.** Combine unit tests, integration tests, *abuse cases*, tenant boundary tests, configuration checks, dependency scanning, and post-deployment monitoring. When requirements change, update the threat model and related tests.

### Sample Acceptance Criteria for a Multi-Tenant API

The criteria below directly connect a design decision to executable tests:

```text
Given user A is authenticated and belongs only to tenant A
When A requests to read a report belonging to tenant B
Then the API does not return sensitive content or metadata of report B
And the denied event is recorded according to logging policy

Given the authorization checker does not respond or returns an indeterminate state
When a user requests to read a protected report
Then the API denies the request and does not infer default permission

Given user A has read permission on report R but not write permission
When A sends an update request for R
Then the API denies the update and R's data remains unchanged
```

Tests are valuable only when they cover **resource-level permissions and failure conditions**, not merely verifying that an account logs in successfully. Design reviews must also occur when extending APIs, opening data sync pipelines, or changing IAM permissions, as these changes can introduce access paths invisible to unit tests of older endpoints.

## 7. Common Misconceptions

**"The code passed SAST, so the design must be secure."** Code analysis tools can detect many implementation bugs, but they typically do not know business rules like "staff in branch A cannot approve expenses for branch B." Such rules must be modeled and tested explicitly.

**"Internal systems do not need per-resource permission checks."** Internal networks, gateways, and logged-in accounts do not guarantee every call carries the same rights. A compromised or misconfigured component can abuse overly broad privileges.

**"Using HTTPS and database encryption is enough."** Those two mechanisms protect different layers. They do not decide who is allowed to read a valid record through an API.

**"Secure design is only for architects; secure coding is only for developers."** Architects need to understand implementation constraints; developers need to understand the threat model, invariants, and trust boundaries. Testers and operators must verify that mechanisms remain intact in actual configurations.

**"Permissions are already enforced in the UI, so the API can trust the UI."** Hiding buttons or screens only improves user experience. The server must still verify permissions for every protected operation.

## 8. Self-Check on Distinguishing the Two

**Scenario A.** A service has `admin` privileges over the entire database even though it only needs to read two tables. What kind of issue is this?

*Hint:* Granting permissions to the service identity belongs to secure design (least privilege); the actual configuration and scoped credential usage belong to implementation/operations checks.

**Scenario B.** Policy mandates denying requests when a token is missing, but one handler uses `if (!token) return next()`, letting the request continue. What kind of issue is this?

*Hint:* The design requirement is already correct, while the source code violates the secure-by-default principle. Fix the handler, add tests for missing tokens, and audit other handlers using the same mechanism.

**Scenario C.** A new report export feature uses a privileged service account to fetch all data, then filters by tenant after receiving the results. The team suggests just adding a `filter` statement.

*Hint:* Re-examine the data flow design and permission scope; prioritize reducing accessible data at the source, limiting service permissions, and enforcing protections at the query layer. Checking the filtering code is necessary, but it does not fully contain the impact if the service fails or is compromised.

## Key Takeaways

- **Secure design** establishes the boundaries, policies, and mechanisms so the system **permits only what is valid and limits impact during an incident**.
- **Secure coding** implements those decisions accurately and testably while avoiding code-level bugs.
- A secure feature requires **clear security invariants**, **consistent enforcement**, and **test evidence** for valid cases, denied cases, and dependency failure cases.

When preparing to build a new API, start with three questions: **Who can do what to which resource? Where are the trust boundaries? What does the system do when an allow condition cannot be verified?** The answers guide secure design; source code and tests must prove that the design is actually upheld.
