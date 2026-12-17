# Designing to Eliminate Eliminable Bug Classes

In a large system, fixing security bugs one by one can become an endless loop: one endpoint with SQL injection is patched, yet a new endpoint still concatenates SQL strings; one API with cross-tenant access is fixed, yet an export job forgets to check permissions. Each bug appears in a different place, yet **they stem from the same kind of design decision that makes the mistake repeatable**.

A *security by design* mindset asks a deeper question than "how fast can we detect and patch bugs?":

> Can we change the architecture, programming interfaces, data model, or access permissions so that **an entire class of bugs becomes impossible on supported paths**, or at least very hard to reintroduce?

This is a direct application of **secure by default, least privilege, defense in depth, and fail-secure error handling**. To achieve it, we must identify trust boundaries, minimize the attack surface, and evaluate architectural decisions before implementation.

## 1. What Is a "Bug Class," and What Does "Eliminate" Mean?

A **specific bug** is a flaw in one location—for example, the `/search` handler concatenates the `q` parameter directly into a SQL statement. A **bug class** is a group of flaws sharing the same root mechanism—for example: *SQL injection when code builds queries by concatenating untrusted data into SQL syntax*.

Two different ways to respond:

- **Point fix:** fix a dangerous query in the `/search` handler; similar queries elsewhere can still be exploited.
- **Eliminate the recurring cause:** all data queries from the application go through parameterized APIs; no arbitrary SQL string-concatenation path is offered for routine tasks; verify that no other access paths bypass this rule.

"Eliminate" here has a **clear scope and conditions**, not a promise that the system is free of all vulnerabilities. Parameterized queries block one SQL injection mechanism via *data values*; they do not automatically protect dynamically concatenated table/column names, solve access authorization, or ensure proper connection configuration.

Three control levels can be distinguished:

| Level | Approach | Example | Limitations |
| --- | --- | --- | --- |
| **Detection** | Find bugs that already exist | SAST, reviews, fuzz testing, anomaly alerts | Can miss paths and newly introduced bugs |
| **Impact mitigation** | Limit damage when a bug is exploited | Least-privilege DB rights, network access restrictions, data minimization | The bug still exists; damage depends on permissions and config |
| **Prevent bug class by design** | Remove error-prone mechanisms or enforce safe mechanisms | Parameterized query APIs, centralized authorization policy, using file IDs instead of arbitrary paths | Must ensure no bypass paths exist; other risks still remain |

The three levels should work together. **Prioritize designing to avoid creating the bug**, then test and apply complementary defensive layers for residual risks.

## 2. From Symptoms to Structural Root Causes

Suppose after a security assessment, a team discovers these flaws:

1. API A has SQL injection from directly concatenating `email` into SQL.
2. API B has SQL injection from concatenating `sortBy` into `ORDER BY`.
3. A report export tool builds SQL using a custom template string.

Fixing individual lines of code addresses the three immediate spots. However, when the codebase lets teams build SQL freely and lacks controlled data access APIs, **the likelihood of recurrence remains high**.

Trace back the causal chain:

```text
Untrusted input
    ↓
Used as part of privileged syntax/instructions
    ↓
No API boundary forcing separation of data from instructions
    ↓
A small mistake at any call site turns data into commands
    ↓
The same vulnerability class recurs across multiple features
```

What must change at the design level is **the ability to turn data into commands**. This can be done via parameterized query APIs for values, allowlists for dynamic SQL identifiers, restricted database permissions, and rules preventing unnecessary raw SQL builders.

The same analysis applies to authorization flaws, SSRF, path traversal, secret leaks in logs, or misconfigurations. Focusing on the **shared root cause** helps choose measures that take effect across many paths.

## 3. Design Levers to Eliminate Bug Classes

### 3.1. Remove Dangerous Functionality If Unneeded

If the product only needs to fetch data from three fixed partners, offering an "enter any URL for the server to fetch" feature creates a **Server-Side Request Forgery (SSRF)** risk class. A better design is choosing an integrated partner and using a server-configured endpoint. Then users no longer directly control the destination of requests from internal systems.

If running externally supplied plugins is unnecessary, do not expose arbitrary code execution mechanisms. If loading files by filesystem path is unnecessary, accept an opaque resource identifier (opaque ID) and retrieve it through a controlled storage service.

**Rule:** functionality that does not exist needs no defense mechanism for itself. However, removal must be grounded in actual business needs without breaking required features.

### 3.2. Make the Safe Operation the Default Path

A secure solution fails if developers must remember to call multiple scattered protective helpers before performing a common task.

Examples:

- Replace `renderRawHtml(userText)` with components that escape content by default; allow sanitized HTML only through a dedicated, reviewed path.
- Replace `runSql(sqlString)` in the business layer with repositories using parameterized queries or structured query builders.
- Replace per-handler token parsing with tested authentication middleware and authorization policies requiring subject–action–resource.
- Replace `public: true` or broad permissions as defaults with private configurations; sharing requires an explicit decision.

The safe path must be **easy to discover, easy to use, and backed by standard examples**. Dangerous paths must be tightly scoped, marked as risky, checked, or removed from internal public APIs.

### 3.3. Express Constraints in Data Structures or Types

Some invalid states can be prevented via APIs or type systems:

- Mail-sending functions require a verified `VerifiedRecipient` object instead of accepting an arbitrary email string.
- File-handling functions accept only a `StoredObjectId` whose access context was verified, rather than a filesystem path.
- Sharing policies use an enum `private / organization / explicitly_shared` rather than multiple conflicting boolean flags.
- Access tokens are scoped by *audience*, *scope*, and expiration rather than perpetual shared credentials.

Types and enums improve expressiveness of conditions, yet they **do not make external data trustworthy**. These values must be constructed by components authorized to validate them; runtime code still needs to verify identity and policy at the right boundaries.

### 3.4. Put Security Invariants at a Trusted Enforcement Point

An **invariant** is something that must always hold, even as new endpoints or task flows are added. For example:

> A process belonging to tenant A must not read private records belonging to tenant B, even if it knows a valid record ID.

If every endpoint re-implements `if (record.tenantId === user.tenantId)`, forgetting checks will recur. A better design binds authorization checks to a shared component and, when appropriate, adds policies at the data layer.

Still, "centralization" is insufficient if another path accesses the data store directly. You must survey all callers, access permissions, and operations allowed to bypass controls to ensure **no unintended backdoors exist**.

### 3.5. Narrow Privileges, Data, and Trust Boundaries

Even after eliminating one bug class, other bug classes can still cause harm. Assigning precise permissions to services and separating responsibilities limits damage if a component is compromised.

For instance, a report export service does not need permissions to modify accounts; an image rendering service does not need network connectivity to the admin database. Similarly, an API needing only three fields should not fetch and serialize an entire record containing sensitive data.

Reducing privileges and attack surface is **defense in depth** and generally does not replace controls that eliminate the root flaw.

## 4. Example 1: Designing Queries to Prevent Value-Concatenation SQL Injection

Consider an API looking up accounts by email.

**Vulnerable code:**

```ts
// Illustration of a dangerous path: DO NOT use in production.
async function findAccountByEmail(email: string) {
  const sql = "SELECT id, email FROM accounts WHERE email = '" + email + "'";
  return db.query(sql);
}
```

User-controlled data is inserted into SQL syntax, allowing input to alter the meaning of the query.

**Safer implementation for dynamic values:**

```ts
// Example parameterized query API; exact syntax depends on the driver.
async function findAccountByEmail(email: string) {
  return db.query(
    "SELECT id, email FROM accounts WHERE email = $1",
    [email]
  );
}
```

However, changing one function does not eliminate the bug class system-wide. The data access layer must be designed with constraints:

1. Business layers use parameterized query functions or safe query builders; avoid SQL string-concatenation helpers.
2. Queries needing dynamic column selection or sorting must map requests against an **allowlist of permitted identifiers**; placeholders generally cannot substitute for table or column names syntactically.
3. The database grants least privileges to application accounts, split by function if necessary.
4. Reviews, lint rules, or architectural checks detect unauthorized raw SQL API usage.
5. Integration tests supply special characters and malicious payloads across supported query paths.

The desired outcome is not just "the lookup API no longer has SQL injection," but that **a developer implementing a new lookup feature has neither reason nor convenient means to reintroduce data-as-SQL concatenation bugs**.

## 5. Example 2: Designing Multi-Tenant Flows to Prevent Missing Authorization

An invoicing platform serves multiple organizations. Logged-in users from organization A must not view invoices from organization B.

### Error-Prone Design

```text
API GET /invoices/:id
  → Load invoice by id
  → Each handler must remember to check tenant and role
  → Return invoice
```

A new endpoint or export job can omit the authorization step. Even if every remaining line of code is spotless, the system suffers from **Broken Object Level Authorization (BOLA)**.

### Design That Reduces Omissions

```mermaid
flowchart TD
    A[Request from user] --> B[Verify identity]
    B --> C[Establish server-side access context]
    C --> D[Permission policy: subject + action + resource]
    D -->|Insufficient or indeterminate| E[Deny]
    D -->|Allowed| F[Access data constrained by tenant]
    F --> G[(Data store)]
    G --> H[Return only permitted fields]
```

Decisions to design from the beginning:

- **Trusted tenant source:** membership/authorization relationships are verified server-side; never trust client-sent headers or `tenantId` by default.
- **Authorization checkpoint:** an API or service makes `can(actor, action, resource)` decisions, invoked across all relevant business access paths.
- **Query scoping:** queries are normally constrained by tenant context or equivalent policy; in suitable models, database Row-Level Security (RLS) can serve as an additional protective layer.
- **Least privilege:** normal request-handling accounts must not hold permission to read all multi-tenant data; admin privileges must be separated.
- **Fail closed:** when identity, context, or policy service decisions are missing or indeterminate, never allow automatically.

Carefully review **admin paths, background jobs, caches, search indexes, report exports, CDNs, and direct DB read paths**. RLS does not help if the application uses a role that bypasses policies uncontrolled; middleware does not cover background tasks if those tasks bypass middleware.

The invariant is verified by testing **same tenant**, **different tenant**, **missing action permission**, **unauthenticated**, and **authorization component failure**. The design goal is for every valid path to actively verify permissions under the same rules.

## 6. Example 3: Replacing Arbitrary URL Fetching to Eliminate a Source of SSRF

An application generates thumbnails from product images. The initial design accepts `imageUrl` from users and lets the server fetch it. This is a dangerous boundary: the server can often reach systems the user's browser cannot.

**Old flow:**

```text
Client submits arbitrary URL
     → Server fetches URL
     → Reads response
     → Generates thumbnail
```

Simply adding a blocklist for a few internal addresses is insufficient. Edge cases such as redirects, hostnames resolving to unwanted addresses, DNS rebinding, multiple IP representations, and unneeded protocols are hard to handle reliably.

**Product- and architecture-level change:**

- If the feature only needs user-uploaded images: use **direct upload to controlled storage**, scan/verify files, and process via `objectId`. No API accepting arbitrary URLs is needed.
- If images must be fetched from partners: select the partner from an integrated list, keep endpoints server-side, and prevent clients from controlling host/port; control redirects and restrict egress networking.
- If the business truly requires arbitrary URLs: you cannot claim the SSRF bug class is completely eliminated. You must design a dedicated fetcher with domain controls, DNS/IP resolution checks, redirect handling, protocol/size/timeout limits, network controls, and monitoring.

This example illustrates a critical decision: **changing feature specifications** can eliminate an exploitation mechanism more effectively than merely bolting validation onto the old implementation. Even then, handling uploaded images still requires validating file types, sizes, malicious content, and access permissions.

## 7. Option Matrix for Common Bug Classes

| Common Bug Class | Design Decisions That Reduce/Eliminate the Root Mechanism | Residual Risks to Manage |
| --- | --- | --- |
| SQL injection from input values | Default parameterized queries, restrict raw SQL, allowlist SQL identifiers | Dynamic SQL in positions not supporting parameters; DB permissions |
| XSS from untrusted HTML insertion | Default-escaping templates/components; avoid raw HTML rendering APIs for user content | Intentionally supported HTML, dangerous attributes/URLs, DOM sinks |
| BOLA/IDOR | Resource-level authorization invariants; mandatory checks across all business paths | Callers outside the mechanism, overly broad permissions, direct DB access |
| Path traversal | Operate via object IDs and storage APIs; reject arbitrary client-chosen paths | Object ownership checks, symbolic links if using filesystems, storage config |
| SSRF from arbitrary URLs | Disallow client-specified destinations; fixed partner endpoints or file uploads | Redirects, DNS/IP checks, egress rules, file-processing dependencies |
| Secret leaks in logs | Structured event logging with field allowlists; never pass full requests/credentials to default loggers | Newly introduced sensitive fields, stack traces, and traces in external systems |
| Overly permissive misconfiguration | Deny/private by default; schema-validated configs checked before startup | Permission drift at deploy time, environment discrepancies |
| Missing authorization error checks | Policy interface must return Allow/Deny; errors and indeterminate states deny | Service availability, error UX, bypass paths outside policy |

This table is not a mechanical recipe. A measure meaningfully "eliminates a bug class" only when the architecture **genuinely leaves no equivalent path capable of recreating the dangerous mechanism** within the stated scope.

## 8. Practical Workflow Before Implementation

### Step 1 — Explicitly Document Assets, Flows, and Boundaries

List sensitive data, allowed actions, principals, relevant APIs, data stores, and where data crosses trust boundaries. Trace at least one path from input to privileged operation.

Example: `client → API → service → database`. Identify right away where input could become a command, network destination, file path, access privilege, or rendered output.

### Step 2 — Group Bugs by Recurring Root Cause

Avoid listing solely by CVE name or endpoint. Ask:

- What makes it possible for *many* developers to make the same mistake?
- Is there an API exposing dangerous capability without controlling how it is used?
- Which policies exist only as "remember to do the right thing"?
- Is there behavior that makes the system automatically allow access when info is missing?
- Are users/services granted broader permissions than features need?

The output should be a verifiable statement, e.g., "every reporting endpoint can access other tenants' data because the repository lets callers query by ID without requiring a tenant context."

### Step 3 — Find the Highest-Leverage Change Point

Prioritize consideration in this order:

1. **Remove the dangerous path** if the product does not need it.
2. **Narrow inputs and capabilities** if the feature must remain.
3. **Establish safe-by-default APIs** and block usage of old paths.
4. **Enforce policies at trusted boundaries** and add independent layers where appropriate.
5. **Reduce permissions and impact** if a defensive layer is still bypassed.

This order guides selection, not a mandate to apply all five to every issue.

### Step 4 — Check Side Effects and Bypass Paths

Assess the design change across the whole system:

- Do legacy APIs, background jobs, migrations, and operational tools need migration?
- Does any team still use raw credentials or dangerous APIs directly?
- When the authorization component fails, are requests denied or automatically allowed?
- Do new defaults break legitimate workflows; what explicit delegation mechanisms are needed?
- How do performance, cost, availability, and error handling change?

Use a short **ADR (Architecture Decision Record)** to capture context, options, rationale, residual risks, and verification methods. A decision not tested for bypass paths often just shifts where the bug surfaces.

### Step 5 — Encode Invariants into Acceptance Criteria

Example for a repository design allowing only tenant-scoped data access:

```text
Given user A belongs to tenant A and knows a valid record ID belonging to tenant B
When A invokes any normal data-reading path
Then no sensitive data from B is returned

Given the authorization service fails or cannot determine permissions
When the API requires permission confirmation to proceed
Then the operation is denied with no unauthorized side effects

Given a developer implements a new lookup API
When using the supported data access layer
Then queries must go through parameterization and proper tenant context
```

Testing should verify not just "correct data," but deliberately **switch tenants, omit credentials, submit anomalous inputs, induce dependency failures, and probe alternate access paths**. For architectural rules, static checks or integration tests can detect unauthorized direct API calls.

### Step 6 — Controlled Migration and Regression Tracking

When replacing old APIs, list callers, migrate each site, block new callers from using the old path, and remove the old path once migration finishes. If an exception must remain, document the owner, rationale, expiration, and compensating controls.

Post-deployment, use code reviews, periodic tests, and operational signals to spot **new paths bypassing the design**. Re-evaluate when infrastructure, IAM permissions, data flows, or product requirements change.

## 9. Measuring Effectiveness Properly

You cannot conclude a bug class is eliminated just because a scanner reports "0 findings." Stronger evidence includes:

| Verification Question | Expected Evidence |
| --- | --- |
| Does the dangerous mechanism still exist on supported product paths? | Caller graphs; list of banned or removed APIs; architectural check results |
| Can developers accidentally bypass the safe mechanism? | Safe API is default; dangerous paths restricted; tests on new callers |
| Are critical invariants enforced consistently? | Tests for valid/invalid permissions, other tenants, malformed data, dependency errors |
| If a mechanism still fails, what is the blast radius? | Service permission audits, network segmentation, data limits, and monitoring |
| Does the solution preserve business requirements and operability? | Functional tests, latency/load measurements, and error handling procedures |

A good design decision carries a **specific elimination scope**, e.g.: "all search queries in the customer API use parameter binding for values and must not concatenate strings to build SQL." Avoid broad claims like "SQL injection is eliminated" if reporting systems or other raw queries remain.

## 10. Scenario Exercises

**Scenario A — Document upload.** A development team is patching path traversal by stripping `../` from filenames before writing to a directory. Propose a design where users can no longer choose real paths on the server.

*Direction:* server generates an object ID; storage service decides where to store it; ID–owner mapping is checked on access; display filenames are never treated as paths. File size, content, and storage permissions are still validated.

**Scenario B — Admin interface.** An admin API currently relies on the "Delete user" button being visible only to admins. What can be done at the design level to reduce the "forgot to check permissions on an endpoint" bug class?

*Direction:* define policies by role, action, and resource; enforce server-side permission checks; use a shared enforcement point for admin routes and write denial tests for unauthorized users. Hiding buttons is purely a UI convenience.

**Scenario C — External service integration.** The product only needs to look up data from two fixed providers, yet the API design lets users enter an arbitrary URL to fetch data. Which option reduces the attack surface most strongly?

*Direction:* replace arbitrary URLs with a provider selection and request identifier; the server chooses the fixed endpoint, restricts egress, and controls redirects. If arbitrary URLs are genuinely required, documentation must explicitly record the residual SSRF risk.

**Scenario D — Legacy system transition.** Several services already use safe repositories, yet an operational CLI still uses a full-privilege DB account. Can you claim cross-tenant data exposure is eliminated system-wide?

*Direction:* not system-wide yet; analyze CLI permissions and data flows, narrow its credentials, control callers, and restrict the scope of claims to verified paths.

## Takeaways

- Look for the **common mechanism causing bugs to recur**, then see if you can remove, narrow, or replace it with a safer interface.
- Make the safe operation the **default** and control paths outside the mechanism; never rely solely on individual developer memory.
- Always identify **trust boundaries**, **least privilege**, **fail-secure behavior**, and **independent defense layers**.
- Every claim of "eliminating a bug class" must state the **scope, assumptions, remaining bypass paths, and test evidence**.

Before shipping a new feature, ask: **"If the person writing a future endpoint forgets one security step, will the current design still prevent that mistake?"** If the answer is no, that is a signal to revisit the architecture to reduce the chance that the entire bug class continues to appear.
