# Secure coding

**Secure coding** is the practice of writing, reviewing, testing, and maintaining source code so that software fulfills security objectives under normal, abnormal, and intentionally abusive conditions. A functionally correct program is not necessarily secure: an API returning accurate data to a valid teacher may still allow another teacher to swap a class ID to view student records; a valid file-processing job could be abused to read files outside permitted directories; a well-authenticated application might still write tokens to logs.

Within the **Secure development** chapter, secure coding sits among architectural design, threat modeling, security requirements, code review, testing, release, and operations. Placed inside the **SECURITY_SECURITY_ASSURANCE** module, this lesson builds an **evidence-based assessment** approach demonstrating that the system meets security objectives—from risk analysis, requirements, and controls to testing, auditing, finding remediation, and continuous assurance in development and operations. Rather than stopping at “write bug-free code,” this lesson traces **risk → security requirement → coding control → test/evidence → scoped conclusion → remediation/retest**.

The recurring context is an online learning platform built with Java/Spring featuring learners, instructors, multiple organizations/tenants, assignment submissions, grade viewing, notifications, reporting, and external service integrations. Code snippets are **illustrative examples**: they may require additional classes, annotations, framework configurations, and error handling to run in a real project. Copying an isolated snippet must never be treated as proof that an entire service is secure.

## 1. Learning outcomes

After this lesson, you can:

1. Explain secure coding, attack surface, trust boundaries, input validation, authentication, authorization, output encoding, and defense in depth.
2. Distinguish functional bugs, security bugs, exploitable vulnerabilities, and security assurance evidence.
3. Identify risk classes including injection, broken access control/BOLA, XSS, CSRF, SSRF, path traversal, insecure deserialization, secret exposure, and unsafe error handling.
4. Design preventive controls in Java and service APIs, favoring battle-tested libraries and framework capabilities over rolling custom cryptography or authentication.
5. Apply tenant/resource-level authorization, least privilege, data minimization, and sensitive data protection across every layer.
6. Understand risks in handling file uploads, external URLs, JSON, logs, exceptions, concurrency, and asynchronous jobs.
7. Build risk-appropriate secure coding checklists for pull requests and CI/CD pipelines.
8. Design positive, negative, integration, property-based, and fuzz tests as needed, including side-effect verification.
9. Distinguish the roles of SAST, DAST, SCA, secret scanning, IaC scanning, manual review, and penetration testing.
10. Write scoped security claims with clear criteria, identify supporting evidence, and state conclusion limitations.
11. Manage security findings, false positives, exceptions, remediation, retesting, and regression.
12. Organize continuous secure coding assurance across changes to code, libraries, configuration, and runtime.

## 2. What problem does secure coding solve?

### 2.1. Functional correctness does not imply security

An API lets learners view their submitted work:

~~~http
GET /api/v1/submissions/6142
Authorization: Bearer <access-token>
~~~

This is illustrative syntax only. An HTTP 200 when the owner accesses their submission proves the happy path works, but leaves critical questions unanswered:

- What if learner A substitutes learner B's submission ID?
- Are expired, forged-signature, or wrong-audience access tokens accepted?
- Does the API also return private instructor notes?
- Do logs record the `Authorization` header or submission contents?
- Do batch/export endpoints, caches, GraphQL resolvers, or workers bypass permission checks?
- If an account's permissions are revoked, do sessions and cached authorizations update per policy?
- When the database or authorization service fails, does the API fail open?

**Secure coding** embeds these questions into design and code, while **security assurance** gathers evidence to verify them.

### 2.2. Three layers typically assessed

| Layer | Content | Example evidence |
|---|---|---|
| **Secure design** | Requirements, trust boundaries, security assumptions, threats, and controls | Threat model, design review, policy |
| **Secure implementation** | Code/configs enforcing controls and handling data properly | Source diffs, PR reviews, build artifacts, tests |
| **Secure operation** | Controls continue operating across releases, environments, and assessment windows | Deployment mappings, logs/monitoring, runtime tests, incidents |

A passing unit test on a development branch **does not by itself prove** production runs a build with the same code and configuration. A certification or internal policy **does not by itself prove** authorization is enforced on every endpoint.

### 2.3. Security objectives and impacts

Secure coding helps protect:

- **Confidentiality:** grades, submissions, tokens, secrets, and personal records are not disclosed outside authorized bounds.
- **Integrity:** grades, submissions, roles, payment states, or report contents cannot be modified without authorization.
- **Availability:** anomalous inputs cannot exhaust CPU, memory, connections, or queue capacity.
- **Authenticity:** user/service identities and request/message origins cannot be spoofed.
- **Accountability:** critical actions are traceable via reliable audit events without leaking excessive data.
- **Privacy:** data is collected, used, shared, and retained strictly within approved purposes and permissions, not merely encrypted.

## 3. Threat-first thinking, not checklist-first

### 3.1. From asset to abuse scenario

Example objective: **only an assigned instructor can export grades for their class**.

Instead of merely checking off “using Spring Security,” enumerate:

1. **Asset:** grades and learner identifying data.
2. **Actors:** teachers, learners, administrators, report worker.
3. **Entry points:** export API, UI, queue, scheduled job, signed download URL.
4. **Trust boundaries:** browser → API → queue → worker → database/storage.
5. **Threats:** valid teacher modifies `classId`; queue job is forged or replayed; worker holds overly broad permissions.
6. **Security requirements:** authenticate requester, verify class authorization, scope data/tenant, protect queues, enforce idempotency, and authorize file downloads.
7. **Controls:** server-side authorization, worker scoping, private object storage, TTLs, auditing, quotas.
8. **Tests:** user from another class, forged job, stale session, duplicate message, expired link.
9. **Evidence:** commit/build-bound test runs, effective IAM policies, logs, code reviews, and runtime checks.
10. **Residual risk:** untested legacy paths or out-of-scope vendors.

### 3.2. Threat models do not replace code reviews

Threat modeling anticipates **attack paths and protection points**. Code review verifies whether the implementation matches the intent. Runtime tests validate assumptions that cannot be deduced from source code alone.

A threat model omitting SSRF does not prove SSRF is absent; a linter finding no injections does not prove every query uses parameter binding.

### 3.3. Secure coding across trust boundaries

~~~mermaid
flowchart LR
    U["Browser / Mobile"] -->|"Untrusted request"| G["Gateway"]
    G -->|"Authenticated context"| A["Java API"]
    A -->|"Authorized SQL"| D[("Learning DB")]
    A -->|"Scoped job"| Q[["Queue"]]
    Q -->|"Validated event"| W["Report Worker"]
    W -->|"Private object"| S[("Object Storage")]
    A -->|"Approved payload"| V["External Vendor"]
~~~

Along every leg, distinguish **source identity**, **input validity**, **permissions**, **data sensitivity**, and **response behavior**. Never assume data becomes wholly trustworthy simply because it passed through a gateway or originated from an internal service.

## 4. Secure coding principles

### 4.1. Least privilege

Every user, service, database role, job, and API credential should hold only the permissions needed for its task, constrained by scope and duration.

For instance, a report worker needs read access to approved data and tenant-scoped object write access; it does not need database-wide administrative rights or full-bucket listing permissions.

### 4.2. Complete mediation

Every access to a critical asset requires policy-driven authorization. Do not merely enforce checks when the UI renders an “Export” button while leaving APIs, queues, workers, caches, or download URLs unprotected.

### 4.3. Fail securely

If authorization cannot be verified for a sensitive operation, never default to allow. Where degraded modes are necessary, explicitly design **which actions remain allowed, data limits, expiration, and auditing**.

### 4.4. Defense in depth

Combine validation, identity, authorization, parameterized queries, network policies, least privilege, output encoding, logging, and alerting. Each layer mitigates specific failure modes; never rely on one layer as an excuse to omit another.

### 4.5. Secure defaults

Close unnecessary paths by default, disable debug/actuator/public buckets, and disallow unauthenticated administrative operations. New features should require explicit approval and configuration to broaden privileges.

### 4.6. Minimize attack surface

Reduce unnecessary endpoints, parsers, plugins, shared credentials, dependencies, and permissions. Verify and safely retire unused legacy/debug paths.

### 4.7. Don't roll your own security

Prefer vetted libraries and frameworks for password hashing, token validation, encryption, input parsing, and TLS. Inventing custom algorithms or disabling certificate verification just to “make it work” breaks security guarantees.

### 4.8. Explicit ownership and evidence

Security controls need an **owner**, concrete requirements, tests, drift-detection methods, and reassessment triggers. Sound code that sits outside the active runtime path still fails to protect users.

## 5. Data classification and untrusted sources

### 5.1. Inputs do not come solely from browsers

Sources requiring verification include:

- URL paths/queries/bodies, headers, cookies, multipart uploads.
- Vendor webhooks/callbacks.
- Queue messages, scheduled jobs, event streams.
- Database records written by users or external sources.
- Configs, environment variables, file contents, and secrets.
- Dependency outputs, LLM/model responses, or external service results.
- Data retrieved from caches, search indexes, and object storage.
- Claims/identity metadata forwarded by gateways or proxies.

Never treat “internal” data as automatically trustworthy if source boundaries and validation mechanisms are unclear.

### 5.2. How data classification shapes code

| Data class | Examples | Coding controls typically needed |
|---|---|---|
| Public | Public course descriptions | Integrity, output encoding, abuse controls |
| Internal | Technical events, config metadata | Authentication, scoped access, safe logging |
| Confidential | Grades, class rosters, emails | Object/tenant authz, minimization, risk-based encryption |
| Restricted/Secret | Private keys, access tokens, credentials | Secret manager, no logging, strict access/rotation |
| Derived personal data | Predictive labels, risk scores | Purpose/recipient restrictions, privacy review |

Labels are illustrative; actual classifications and obligations are set by the organization. Data can become more sensitive when **combined with other sources or repurposed**.

### 5.3. Validate at boundaries, encode on output

**Input validation** checks whether incoming data belongs to the valid set defined by the business contract. **Output encoding** ensures data is safely represented in its destination context (HTML text, HTML attribute, JavaScript, URL, SQL, etc.). The two **do not replace each other**.

SQL injection is not solved by HTML escaping. XSS is not solved by SQL parameter binding. Each interpreter/sink requires its own appropriate defense.

## 6. Allowlist and contract-based input validation

### 6.1. Multi-layer validation

- **Syntax:** type, encoding, structure, length, size limits.
- **Semantic:** start date is not after end date; scores fall within scale bounds.
- **Business:** sender has permission to request the operation; current state permits it.
- **Cross-field:** attribute combinations are valid and non-contradictory.
- **Resource limits:** prevent unbounded list sizes or iteration counts.
- **Canonicalization:** understand formats and normalize appropriately before comparison.
- **Provenance:** who sent it, which parts can be trusted, and are there signs of tampering?

### 6.2. DTO validation example in Java

~~~java
public record CreateCourseRequest(
        @NotBlank
        @Size(min = 3, max = 120)
        String title,

        @NotNull
        @Min(1)
        @Max(10000)
        Integer estimatedMinutes,

        @Size(max = 5000)
        String description
) {}
~~~

This uses Jakarta Bean Validation annotations and requires actual framework configuration to execute. Merely placing annotations on a DTO **does not prove** every route enforces validation or business authorization.

### 6.3. What validation must not do

- Do not trust a `classId` or `tenantId` merely because it is a positive integer.
- Do not rely solely on checking “no single quotes” to block SQL injection.
- Do not write complex regular expressions prone to ReDoS.
- Do not silently truncate oversized strings and assume business actions remain safe.
- Do not treat client-side validation as the final enforcement boundary.
- Do not return verbose field-level internal errors to users when messages contain sensitive details.

### 6.4. Testing validation

| Case | Expectation |
|---|---|
| Valid values at min/max bounds | Accepted per contract |
| Null, empty string, unusual Unicode | Handled controllably without unhandled exceptions |
| Negative numbers, overflows, NaN/Infinity where invalid | Rejected or normalized with clear rationale |
| Oversized bodies, deeply nested JSON | Bounded before exhausting resources |
| Duplicate JSON keys or mismatched types | Parser/contract behaves consistently per policy |
| Control characters, CR/LF in headers/log fields | Cannot trigger response/log injection |
| Non-updatable fields | No mass assignment or business policy bypass |

## 7. Injection: separating data from commands

### 7.1. Failure mechanism

**Injection** happens when data controlled by a less-trusted actor is interpreted as command/query syntax by an interpreter: SQL, NoSQL, OS shell, LDAP, templates, expression languages, or another query engine.

A classic mistake is concatenating input directly into a query:

~~~java
// Anti-pattern: data concatenated into SQL statement.
String sql = "SELECT id, title FROM courses WHERE title = '"
        + request.title() + "'";
Statement stmt = connection.createStatement();
ResultSet rs = stmt.executeQuery(sql);
~~~

The root flaw is not merely single quotes, but that **command syntax and data are not separated**.

### 7.2. Parameterized queries

~~~java
String sql = """
        SELECT id, title
        FROM courses
        WHERE tenant_id = ? AND title = ?
        """;

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, authenticatedTenantId);
    stmt.setString(2, request.title());

    try (ResultSet rows = stmt.executeQuery()) {
        while (rows.next()) {
            // Map only approved result fields.
        }
    }
}
~~~

This is a JDBC example. With JPA/Hibernate, likewise use proper parameter binding or criteria APIs, avoiding dynamic query fragments built from user input. Parameter binding **does not replace object/tenant authorization**; `authenticatedTenantId` must come from a trusted source with verified permissions.

### 7.3. When identifiers cannot be parameterized

Column/table names, sort directions, or SQL structural fragments generally cannot be bound as values. Instead of concatenating raw input, use an **allowlist mapping**:

~~~java
enum CourseSort {
    TITLE, CREATED_AT
}

String orderBy = switch (sort) {
    case TITLE -> "title";
    case CREATED_AT -> "created_at";
};

String sql = "SELECT id, title FROM courses WHERE tenant_id = ? "
        + "ORDER BY " + orderBy;
~~~

Also bound sort direction, pagination, and maximum result sizes per contract. Never pass a SQL fragment directly from a query string into `ORDER BY` just because the frontend “only offers two choices.”

### 7.4. Other injection classes

| Type | Cause | Prevention |
|---|---|---|
| **SQL injection** | String concatenation into SQL | Parameter binding, identifier allowlists, least-privileged DB roles |
| **NoSQL injection** | Passing raw JSON/operators from users | Strict schemas, typed builders, operator allowlists |
| **OS command injection** | Invoking a shell over user-controlled strings | Avoid shells; fixed argument arrays, allowlists, sandboxing |
| **LDAP injection** | Concatenating filters from raw input | Safe LDAP filter escaping/builders |
| **Template injection** | User content evaluated as template source/expression | Never compile raw user templates; sandbox/allowlists |
| **Expression injection** | Untrusted input reaching eval/expression parsers | Avoid raw expression evaluation; constrained grammars |
| **Header/log injection** | CRLF/control characters manipulating parsers | Structured APIs, canonical validation, safe logging |

### 7.5. Shell commands in Java

Avoid:

~~~java
// Anti-pattern: shell interprets raw user input.
new ProcessBuilder("sh", "-c",
        "convert " + uploadedPath + " output.pdf").start();
~~~

If an external process must be called, avoid shells, pass a fixed **argument array**, canonicalize/allowlist paths, enforce timeouts, and restrict process privileges/sandboxing. The example below only illustrates avoiding a shell; it does not yet handle path validation or resource limits:

~~~java
new ProcessBuilder(
        "/usr/bin/convert",
        approvedInputPath.toString(),
        approvedOutputPath.toString()
).start();
~~~

## 8. Authentication: protecting identities and sessions

### 8.1. What authentication must guarantee

- Accurately verify user or workload identity per policy.
- Passwords/credentials are never stored or transmitted insecurely.
- Accounts/credentials follow a lifecycle: enrollment, reset, revocation, disablement.
- Sessions/tokens enforce issuance, expiry, audience, scope, and replay controls.
- Sensitive operations enforce step-up/MFA where appropriate.
- Authentication failures are reported safely with rate limiting/abuse controls.

### 8.2. Password storage

Never store plaintext passwords, and never use a standalone fast general-purpose hash like raw SHA-256 for password storage. Prefer **dedicated password hashing functions** that are well-supported with tunable parameters and migration paths, such as Argon2id, scrypt, bcrypt, or PBKDF2 depending on requirements and platform capabilities.

In Spring, `PasswordEncoder` and the authentication framework help implement this. Choose algorithms and parameters based on baselines, infrastructure, and lifecycle; avoid inventing unvetted hash/salt combinations.

### 8.3. Token validation

When accepting access tokens, verify:

- Approved issuer, signature/algorithm/key.
- Audience matching the API being called.
- Expiry, not-before where applicable, and reasonable clock skew.
- Token type, scopes/permissions, and subject binding.
- Key rotation, revocation/session invalidation per policy.
- Protection against token confusion between ID tokens and access tokens.
- Token protection across browsers/mobile, logs, URLs, and storage.

**Decoding a JWT payload does not mean validating its signature and claims.** Never use claims from an unverified token for authorization decisions.

### 8.4. User identity and service identity are distinct domains

A `report-worker` token authenticates the workload—it does not grant read access across all tenants. A user token authorized to view their own submission does not empower a worker to read everyone's submissions. When passing user context across queues, explicitly design **delegation scopes and re-verification of authority**.

## 9. Authorization: preventing BOLA/IDOR and cross-tenant bypass

### 9.1. Broken Object Level Authorization

BOLA/IDOR occurs when an authenticated actor calls an endpoint that fails to verify the actor's permission on the **specific target object**. For instance, user A swaps `learnerId` to read user B's records.

An anti-pattern:

~~~java
// Anti-pattern: user is logged in but object authorization is missing.
@GetMapping("/learners/{id}")
public LearnerEntity getLearner(@PathVariable long id) {
    return learnerRepository.findById(id).orElseThrow();
}
~~~

### 9.2. Server-side permission verification

~~~java
@GetMapping("/learners/{id}")
public LearnerView getLearner(
        @PathVariable long id,
        @AuthenticationPrincipal AppPrincipal principal) {

    // Better yet, query scoped by principal/tenant directly in the repository.
    LearnerEntity learner = learnerRepository.findById(id)
            .orElseThrow(NotFoundException::new);

    if (!learnerPolicy.canRead(principal, learner)) {
        throw new AccessDeniedException("Not allowed");
    }

    return learnerViewMapper.toPublicView(learner);
}
~~~

This snippet is a sketch. Depending on architecture, querying directly by **tenant and permission** reduces data-access exposure before enforcement, though it does not replace checking other side-effect paths.

### 9.3. RBAC, ABAC, and ReBAC

| Model | Decision basis | Example |
|---|---|---|
| **RBAC** | Roles | `TEACHER` can invoke grading actions |
| **ABAC** | User/resource/context attributes | Teacher belongs to tenant, course state, time window |
| **ReBAC** | Subject–resource relationships | Teacher is assigned to class X |
| **Combined policy** | Role + relationship + tenant + state | Teacher may grade class X while actively assigned |

Holding the `TEACHER` role alone does not specify which classes are authorized. Policies should bind **principal, tenant, resource, action, purpose, and state** as needed.

### 9.4. Every entry point must enforce controls

- GET, POST, PATCH, DELETE endpoints.
- Bulk APIs, exports, and reports.
- Background workers and scheduled jobs.
- GraphQL resolvers or gRPC methods.
- Caches, search indexes, and object download URLs.
- Admin tools, support impersonation, and break-glass paths.
- Webhooks or callbacks touching protected data.

**Observing HTTP 403 on an API** does not prove no file/report/job was created prior to denial. Always assert **side effects**.

### 9.5. Mass assignment and field-level authorization

Never automatically bind all incoming JSON fields directly onto an ORM entity and save. For example, a user updating their profile must not be able to overwrite `adminRole`, `tenantId`, or `accountStatus`.

~~~java
public record UpdateLearnerProfile(
        @Size(max = 100) String displayName,
        @Size(max = 300) String bio
) {}

public void updateProfile(AppPrincipal principal,
                          long learnerId,
                          UpdateLearnerProfile request) {
    LearnerEntity entity = authorizedRepository
            .findEditableByPrincipal(principal, learnerId)
            .orElseThrow(NotFoundException::new);

    entity.setDisplayName(request.displayName());
    entity.setBio(request.bio());
    // Never copy the entire raw user request directly onto the entity.
}
~~~

Use DTOs/command objects with an **allowlist of writable fields**; enforce per-field authorization and valid state transitions where needed.

## 10. Cross-Site Scripting (XSS) and output encoding

### 10.1. XSS is an output-context flaw

XSS occurs when untrusted content is inserted into HTML, JavaScript, or the DOM such that the browser interprets it as active code, executing scripts or altering behavior under the page's origin.

For instance, if the platform renders student submissions or comments in HTML, learner input may contain unexpected markup or payloads. Simply “stripping angle brackets” is insufficient.

### 10.2. Sink-appropriate controls

- Use template engines with proper **auto-escaping**, inserting data safely into HTML text/attributes.
- Never concatenate raw user input into JavaScript strings, HTML attributes, CSS, or URLs without context-appropriate encoders.
- Avoid **`innerHTML`** when only `textContent` is needed in the DOM.
- If rich HTML is genuinely required by the product, use a reputable **HTML sanitizer** with a strict allowlist policy and test for bypasses.
- Use Content Security Policy (CSP) for defense in depth; never treat CSP as a substitute for output encoding.
- Cookie flags and privilege separation limit certain consequences, but do not eliminate XSS.

### 10.3. Text and HTML are different output types

Example in browser JavaScript:

~~~javascript
// When displaying text, do not pass input to an HTML interpreter.
titleNode.textContent = untrustedCourseTitle;

// Anti-pattern when input is not appropriately controlled:
// titleNode.innerHTML = untrustedCourseTitle;
~~~

In server-rendered Java applications, rely on the template engine's escaping features; **never mark user strings as safe HTML** just to preserve formatting.

### 10.4. Testing XSS

Tests should cover:
- HTML text, attributes, URLs, inline JavaScript, and CSS contexts in use.
- Stored content in the database and content returned by APIs.
- Admin dashboards and notification/email templates.
- Rich text sanitizers before and after transformations.
- PDF/HTML export renderers if content is interpreted.
- Unicode/encoding variants and known payload variations.
- CSP report/violation events and monitoring limitations.

A scanner finding no reflected XSS does not prove stored XSS is absent in an administrative dashboard.

## 11. CSRF and protecting state-changing actions

### 11.1. CSRF differs from XSS

**Cross-Site Request Forgery (CSRF)** occurs when a browser automatically sends session-bound credentials (typically cookies) to a site in a request triggered by an external page, causing the application to perform an unintended action on the user's behalf.

For example, a learner is logged in via a session cookie. If the email-change endpoint relies solely on that cookie without CSRF protection, an attacker can trick the browser into sending an email-change request under certain conditions.

### 11.2. When is CSRF protection needed?

Evaluate **automatically transmitted authentication mechanisms** and state-changing requests:

- Session cookies and browser-attached credentials create CSRF risk.
- For APIs requiring bearer tokens explicitly attached by JavaScript in the `Authorization` header and never sent automatically cross-origin, the CSRF threat model differs; still evaluate token storage, CORS, XSS, cookie fallbacks, and hybrid paths.
- `SameSite` cookies help mitigate certain CSRF paths, but do not by themselves prove full protection across all cases.
- Using `POST` alone does not make an API safe without appropriate CSRF/token/origin protections.
- `GET`/`HEAD` and safe HTTP methods **must not trigger business state mutations**.

### 11.3. Controls

- Framework-managed and validated CSRF tokens where applicable.
- Cookies configured with `Secure`, `HttpOnly`, and `SameSite` per use case; verify compatibility.
- Origin/Referer checks where appropriate, without treating a single check as a silver bullet.
- Minimally scoped CORS; never treat CORS as a substitute for authorization or CSRF protection.
- Re-authentication/step-up for highly sensitive changes when needed.
- Proper HTTP semantics on state-changing endpoints; no GET-based mutations.
- Test real session state, same-site/cross-site requests, and failure modes.

### 11.4. Illustrative tests

| Test | Expected |
|---|---|
| Valid session cookie but missing CSRF token on protected endpoint | Denied |
| Invalid token or token swapped from another session | Denied |
| Valid request with matching session and token | Accepted per authorization |
| Unauthorized user holding a valid CSRF token | Still denied by authorization |
| Cross-origin request through a legacy API path | Cannot bypass security policy |
| GET triggering a state mutation | Does not exist or restricted per requirement |

**A CSRF token does not replace object-level authorization.** Even legitimate users submitting valid requests must pass resource permission checks.

## 12. SSRF: server-side requests must not become arbitrary proxies

### 12.1. Mechanism

**Server-Side Request Forgery (SSRF)** happens when an attacker induces the server to send requests to unauthorized addresses or resources via a feature accepting a URL/host, such as “import lecture from URL” or “preview link image.”

If the backend fetches an unrestricted URL, it may reach:
- Internal administrative services or VPC-only ports.
- Cloud metadata endpoints.
- Loopback, link-local, private IP, and IPv6 addresses.
- Internal DNS service names.
- Services trusting the server more than a browser.
- Restricted destinations via redirects or DNS rebinding.

### 12.2. Defensive layers

1. **Business allowlist:** which exact domains/services does the feature genuinely need to fetch?
2. **Typed URL parsing:** reject schemes other than HTTP/HTTPS if only those two are needed.
3. **Host validation:** check hostname and allowlists on the parsed URL structure.
4. **DNS/IP checking:** inspect resolved addresses and classify them; block out-of-policy destinations, including IPv4/IPv6, loopback/link-local/private ranges where disallowed.
5. **Redirect policy:** do not follow arbitrary redirects; if followed, revalidate every target.
6. **Network egress controls:** restrict the service to reach only permitted networks/destinations.
7. **Timeouts/limits:** bound response size, connections, redirects, and duration.
8. **Credential isolation:** HTTP clients must never forward out-of-scope secrets/tokens/cookies.
9. **Logging:** record normalized targets and decisions while avoiding credentials in logged URLs.
10. **Tests:** disguised hostnames, alternate encodings, IPv6, DNS changes, redirects, oversized responses.

No simple URL regex solves every SSRF variant. **Initial DNS resolution does not guarantee the final connection uses the same IP** if the HTTP client re-resolves; network-level egress controls or APIs pinning/validating the connected IP are crucial additional layers.

### 12.3. Safer design alternatives

If a feature only imports lessons from three partners, let the user select a **partner ID** from an approved catalog instead of supplying an arbitrary URL. The backend uses pre-configured partner endpoints, controlling credentials and payloads—dramatically shrinking the attack surface.

### 12.4. Assurance

A unit test asserting “localhost is blocked” is insufficient. Test with:
- Private/loopback/link-local and IPv6 addresses.
- DNS resolving to a public IP first and an internal IP second in a test harness.
- Redirects from an allowed domain to a prohibited domain.
- URLs containing userinfo, fragments, or unusual ports.
- Services/proxies running in environments exposing metadata APIs.
- Effective egress policies and monitoring on the actual container/VM.

## 13. Path traversal, file access, and canonicalization

### 13.1. Cause

**Path traversal** occurs when user-controlled path strings cause the application to read or write files outside its authorized directory. Example:

~~~java
// Anti-pattern: taking file path directly from request.
Path path = Paths.get("/srv/learning/uploads", request.fileName());
return Files.readAllBytes(path);
~~~

If `fileName` contains parent traversal segments, absolute paths, or alternative representations, code can escape the intended directory. Merely stripping `".."` can be bypassed via encodings, separators, symlinks, or platform differences.

### 13.2. Reducing risk by design

- Avoid letting users specify filesystem paths when unnecessary; use **opaque file IDs** and server-side mappings.
- Generate random storage names, keeping user-supplied filenames purely as metadata.
- Use a fixed base directory with strict permissions.
- Validate file types and metadata per purpose.
- When path checks are unavoidable, use proper `Path` APIs, canonicalization/real-path checks, and symlink handling.
- Account for **TOCTOU (time-of-check/time-of-use)**: paths can change between validation and opening; use file APIs/permission models that prevent races.
- Never run file processing under elevated system privileges.
- Validate object authorization before reading files for download.
- Control output destinations to prevent overwriting system files or secrets.

### 13.3. Using IDs instead of filenames as the authority key

~~~java
public DownloadResource download(
        AppPrincipal principal,
        UUID attachmentId) {

    AttachmentMetadata meta = attachmentRepository
            .findById(attachmentId)
            .orElseThrow(NotFoundException::new);

    if (!attachmentPolicy.canDownload(principal, meta)) {
        throw new AccessDeniedException("Not permitted");
    }

    // Storage key is generated and persisted by the server, never taken from query parameters.
    return objectStorage.readPrivateObject(meta.storageKey());
}
~~~

This conceptual pattern omits stream limits, `Content-Disposition`, conditional requests, signed URLs, and permission changes. Enforcing policy on the target resource remains mandatory.

## 14. File uploads: checking both content and lifecycle

### 14.1. Risks

A learner uploads a submission as a PDF or image. Potential issues include:
- Uploading executables or active content served publicly with an unsafe content type.
- Files masquerading with a `.pdf` extension while holding non-PDF payloads.
- Oversized files or archives with extreme decompression ratios causing DoS.
- Malicious documents exploiting parser/converter library flaws.
- Filename collisions overwriting another user's file.
- Malware embedded in documents.
- Path traversal or public storage exposure.
- Uploaded files containing PII retained past policy or visible without permission.
- Metadata such as filenames/headers causing log injection or UI XSS.

### 14.2. Illustrative pipeline

~~~mermaid
flowchart LR
    U["User upload"] --> L["Authz + size/type limits"]
    L --> Q["Private quarantine storage"]
    Q --> S["Content inspection / parser sandbox"]
    S --> M{"Policy decision"}
    M -->|"Allowed"| P["Promote to private storage"]
    M -->|"Rejected"| R["Delete/quarantine + audit"]
    P --> D["Authorized download endpoint"]
~~~

Each step must align with **data classification, scale, and threat model**. Antivirus alone does not stop all parser exploits; sandboxing/patching, least privilege, and content rewriting may be needed.

### 14.3. Controls to combine

| Control | Objective | Limitations |
|---|---|---|
| File type allowlist | Process only permitted formats | Extensions/MIME types can be spoofed |
| File signature and parser checks | Verify format by content | Complex files can be polyglots or malformed |
| Size limits and quotas | Prevent DoS and storage abuse | Must also bound decompressed size |
| Private quarantine | Prevent use before inspection finishes | Scanners can yield false negatives |
| Random object keys | Prevent overwrites and path injection | Does not replace authorization |
| Download access control | Prevent cross-tenant file leaks | Must test URLs and signed access |
| Safe content disposition | Reduce active content execution in browsers | Depends on response headers and renderers |
| Malware scanning/sandboxing | Detect certain malicious files | Cannot guarantee catching every exploit |
| Lifecycle/retention | Reduce lingering data exposure | Must account for backups/vendor copies |

### 14.4. Required tests

- Valid files at minimum and maximum sizes.
- Mismatched extension, MIME type, and actual content.
- Files with unusual metadata or filenames containing Unicode/control characters.
- Concurrent uploads, duplicate names, retries, or cancellations.
- Compressed files exceeding quota upon decompression.
- Unauthorized actor uploading into someone else's submission.
- Unauthorized actor downloading out-of-scope objects or using expired links.
- Parser timeouts/crashes leaving worker state clean for subsequent files.
- Quarantine fail-safe behavior when scanning services are unavailable per policy.
- Storage permissions and retention evidence.

## 15. Deserialization, parsing, and object binding

### 15.1. Serialized data is not inherently trustworthy

When an application accepts JSON, XML, protobuf, Java serialized objects, or YAML from external sources, parsers/deserializers can produce:
- Unexpected object graphs.
- Fields/privileges clients must never update.
- Excessive resource consumption from deep nesting or alias expansion.
- Unsafe polymorphic typing invocations outside policy.
- XML external entity or resource loading on insecurely configured parsers.
- Dangerous behaviors in serialization formats capable of executing object lifecycle hooks.

### 15.2. Java native serialization

Never arbitrarily deserialize byte streams from untrusted sources using `ObjectInputStream`. If a legacy system strictly requires Java native serialization, restrict types with proper filtering, accept only trusted sources, and maintain a migration plan and tests. For new APIs, prefer explicit DTO schemas and safe parser configurations.

Anti-pattern example:

~~~java
// Anti-pattern when bytes are controlled by an untrusted source.
ObjectInputStream input =
        new ObjectInputStream(untrustedRequest.getInputStream());
Object obj = input.readObject();
~~~

Having a Java compiler and static types **does not make serialized byte streams inherently safe**.

### 15.3. JSON binding and mass assignment

Use DTOs containing only permitted fields, disable or strictly constrain unnecessary polymorphic binding, and control unknown properties and parse depth/size. Never bind requests directly to entities holding `tenantId`, `role`, `passwordHash`, `internalFlags`, or audit metadata.

### 15.4. XML, YAML, and file parsers

If XML is truly required, configure parsers to block unauthorized external resources/entities and bound resource consumption. YAML loaders must avoid instantiating arbitrary object types from untrusted input and limit alias nesting and size. File parsers must stay patched and execute under least privilege when risk demands.

### 15.5. Tests

- Unknown/disallowed properties and polymorphic type hints.
- Malformed, deeply nested JSON/XML/YAML.
- Records with duplicate keys, oversized arrays, invalid UTF-8.
- Serialization types outside the allowlist.
- External entity/resource references rejected per policy.
- Parser errors neither log raw input nor crash the wider application.
- Poison/retry messages quarantined with audit records.

## 16. Cryptography in secure coding

### 16.1. Protect with approved mechanisms

For encryption, digital signatures, password hashing, token signing, TLS, and key derivation, rely on **mature cryptographic libraries, approved algorithms, secure configurations, and key management**. Never invent algorithms or “encrypt” using Base64 or string reversal.

### 16.2. Common confusions

| Concept | Used for | What it is not |
|---|---|---|
| **Encryption** | Content confidentiality, sometimes paired with integrity/auth depending on mode | Does not by itself verify a user's right to view data |
| **Hash** | Computing digests, checking integrity in an appropriate threat model | Does not encrypt secrets or substitute for password hashing |
| **MAC/HMAC** | Verifying authenticity/integrity with a shared secret | Does not keep content confidential |
| **Digital signature** | Verifying signatures via public key under trust rules | Does not guarantee the signer holds business authorization |
| **KDF/password hashing** | Deriving keys or hashing passwords for dedicated purposes | Not arbitrarily interchangeable |
| **Base64** | Textual data encoding | Not encryption |
| **TLS** | Channel protection per configuration and peer authentication | Does not replace authorization or purpose limitation |

### 16.3. Authenticated encryption

When application-level encryption is required, choose a well-supported **authenticated encryption (AEAD)** configuration such as AES-GCM per policy. Essentials include:

- Generate and protect keys via trusted sources/mechanisms.
- Enforce **nonce/IV uniqueness** per algorithm/key requirements; never reuse arbitrarily.
- Never hardcode keys/nonces in source.
- Verify the authentication tag before consuming plaintext.
- Manage key versions, rotation, backup/recovery, and data re-encryption strategies.
- Include associated data (AAD) when binding metadata context is needed.
- Never slice or splice ciphertext to “patch a field” without a formally designed protocol.
- Pick library APIs designed to prevent misuse whenever possible.

Do not paste a few lines of AES-GCM and call it a complete cryptographic design; key lifecycle and data formats are integral parts of the security requirement.

### 16.4. Randomness

Tokens, session IDs, nonces, and reset links require appropriate randomness. In Java, prefer `SecureRandom` for unpredictable material. Never use `Math.random`, timestamps, or improperly scoped UUIDs to generate high-entropy secrets.

### 16.5. TLS and certificate verification

Never disable certificate chain or hostname verification to “fix an API call error.” When certificate errors occur, inspect hostname, SAN, trust chain, issuer, validity, trust store, TLS configuration, and system clocks. Trust-all implementations are severe anti-patterns in production.

## 17. Secrets and key management in code

### 17.1. Where secrets leak

- Source code, test fixtures, and commit history.
- CI variables printed by build jobs.
- Container images and build layers.
- Process arguments, shell history, and environment dumps.
- Stack traces and debug logs.
- HTTP URLs, headers, request/response bodies.
- Error tracking, metric labels, or distributed traces.
- Config snapshots, backups, and support tickets.

### 17.2. Controls

- Use a secret manager/KMS/HSM where appropriate.
- Separate secrets across environments, tenants, and workloads.
- Least-privilege IAM for service identities consuming secrets.
- Never hardcode passwords/tokens/API keys.
- Maintain rotation, expiry, and revocation/replacement procedures on leaks.
- Restrict printing environment variables and process metadata.
- Mask/redact in logs and CI output; still verify with secret scanners.
- Govern and audit read access to secret stores.
- Never use production secrets in unit tests.
- Maintain owners, inventories/references, and incident playbooks.

### 17.3. Sharing secrets in code review is not verification

Assessors must never ask someone to paste a private key, database password, or keystore secret into a PR or ticket to prove it exists. Verify **secret references, permissions, rotation evidence, runtime connectivity under scoped privileges, and access logs** without copying the secret itself.

### 17.4. Secret scanning

Secret scanning detects patterns, entropy, or credential formats across repositories/artifacts. However:
- “0 findings” does not prove no secrets exist.
- False positives such as test tokens occur.
- A secret committed and later deleted from HEAD may still persist in Git history.
- When a real credential is found, **rotate/revoke** it—do not just delete the line of code.
- Scans may need to cover CI logs/images/artifacts based on risk, not source alone.

## 18. Logging, auditing, and error handling

### 18.1. Logs must be useful without disclosing sensitive data

A security audit event typically needs:
- Who: authenticated actor/service identity or unauthenticated source.
- What: action/resource identifier.
- When: timestamp and correlation/request ID.
- Where: service/env/tenant per policy.
- Outcome: allow/deny/error.
- Why: rule/policy ID or appropriate reason code.
- Integrity and retention: protect logs, restrict access, and retain per policy.

Never log full requests/responses by default. Avoid recording access tokens, passwords, session cookies, private keys, raw submissions, or excessive personal data.

### 18.2. Log injection

Inputs containing newlines or control characters can split log lines, forge events, or break log parsers. Use **structured logging**, encode/normalize untrusted fields, enforce field boundaries, and bound sizes. When forwarding logs, check for downstream transformations.

### 18.3. Error messages

A database query error must never return raw SQL, connection strings, stack traces, or internal object IDs to the client. Responses can carry a generic error code and trace ID; server logs retain appropriate diagnostic detail without secrets.

Example response structure:

~~~json
{
  "error": "REQUEST_NOT_ALLOWED",
  "message": "Unable to perform this operation.",
  "requestId": "example-correlation-id"
}
~~~

Avoid forcing every error into HTTP 200 with `success=false`, which confuses clients, monitoring, and security-decision tracking. Choose a consistent status/error contract that leaks no sensitive details.

### 18.4. Do not let logging failures become fail-open authorization

If audit logging becomes unavailable, define behavior based on risk. For especially sensitive actions, deny or durably queue the audit event before proceeding; for others, continue in a bounded, alerted degraded mode. **Never allow access when the PDP or identity verification fails.**

### 18.5. Tests

- Synthetic tokens/secrets supplied in inputs never appear in logs/traces.
- CRLF and control characters do not forge log events.
- Denied authz emits actor/resource/action/correlation appropriately.
- DB/vendor exceptions never return stack traces to clients.
- Stopped log collectors are detected rather than falsely reporting zero violations.
- Audit logs maintain appropriate access controls, retention, and tamper detection.

## 19. Resource exhaustion, concurrency, and race conditions

### 19.1. Availability is a secure coding objective

A syntactically valid request can still exhaust CPU, memory, threads, DB connections, or storage if processed without bounds. Examples:
- Huge page sizes or unindexed queries.
- Unbounded file compression/decompression endpoints.
- Deeply nested JSON or catastrophic backtracking regexes.
- Spawning thousands of export jobs with infinite retries.
- Buffering entire blobs into memory instead of streaming.
- Missing timeouts on vendor calls.
- Repeated expensive computation on attacker-controlled inputs.

### 19.2. Controls

- Limits on request bodies, array lengths, nesting depths, and file sizes.
- Rate limits/quotas per actor, tenant, and service.
- Pagination with max page size; query timeouts, bounded DB connection pools.
- Streaming, bounded queues, backpressure.
- Timeouts on external calls, retry budgets, circuit breakers where appropriate.
- Algorithmic complexity reviews; avoid unsafe regexes.
- Memory/CPU limits, worker concurrency bounds, task cancellation.
- Bulkhead isolation so one tenant cannot exhaust resources for others.
- Monitoring latency, queue depth, saturation, and errors.

### 19.3. Race conditions and TOCTOU

A “check permissions then write data” flow breaks if state changes between check and use. For instance, two concurrent requests redeeming the same voucher, or an actor having permissions revoked while an export job is mid-flight.

Evaluate:
- Transaction boundaries and isolation levels.
- Database uniqueness constraints/invariants.
- Optimistic/pessimistic locking where appropriate.
- Compare-and-set or idempotency keys.
- Authorizing at the right moment; never holding authorization snapshots indefinitely.
- Retry semantics and side effects.
- File path check/use exposure to symlink swaps.

### 19.4. Testing concurrency

- Two concurrent requests updating the same resource/version.
- Multiple jobs sharing an idempotency key.
- Revoking permissions between request submission and worker execution.
- External vendor timeouts, slow responses, or retry storms.
- High-volume inputs saturating queues without breaking integrity or tenant isolation.
- Transaction rollbacks leaving no out-of-policy files or queued messages.

## 20. Security of asynchronous workflows and auxiliary APIs

### 20.1. Queues/messages are not automatically trustworthy

A worker consuming messages may encounter:
- Spoofed producers or leaked credentials.
- Tampered payloads altering `tenantId`, `actorId`, or report scope.
- Duplicate/replayed messages.
- Stale messages arriving after an actor's permissions changed.
- Poison messages causing continuous worker crashes/retries.
- Dead-letter queues retaining PII past policy limits.

### 20.2. Never pass raw authority from browser to worker

If a client requests an export for class 45, the server must verify **whether the actor holds permission on class 45** and persist a controlled job record. The worker must never trust `role=ADMIN` or `tenantId` from a raw message without an authoritative source and bound job scope.

Consider two models depending on requirements:
- **Revalidate at execution:** the worker checks actor/resource permissions when running.
- **Scoped delegated authorization:** the server issues a job-specific grant with TTL, action/resource binding, and audit; the worker verifies the grant before processing.

Each model trades off consistency and latency. Policy must define behavior when permissions are revoked, jobs retry, download links were already issued, and expirations occur.

### 20.3. Idempotency and error handling

For actions with side effects, idempotency keys and durable job states prevent duplicate reports or double payments. However, idempotency keys must be scoped to **actor, tenant, operation, and payload identity**; one actor must never guess another actor's key and receive their result.

### 20.4. Webhooks

When receiving vendor callbacks:
- Verify origin/credentials/signatures per contract.
- Validate timestamps/nonces or replay controls where supported.
- Constrain body size, schema, event types, and tenant mapping.
- Never treat callback URLs as arbitrary execution targets.
- Never allow a `"course.completed"` event to elevate user privileges on its own.
- Emit audit logs, handle duplicates, and cope with out-of-order events.
- Test forged signatures, wrong tenants, stale events, retries, and unknown event types.

A validly signed webhook does not mean every field in the event payload can dictate business authorization.

## 21. Dependencies, third-party libraries, and supply-chain security

### 21.1. Secure coding extends beyond self-written code

Java applications depend on frameworks, logging libraries, parsers, database drivers, HTTP clients, cryptography providers, build plugins, and container base images. These introduce risks via:
- Known unpatched vulnerabilities.
- Transitive dependencies resolving affected versions.
- Package artifacts replaced or published by unintended actors.
- Build scripts/plugins executing unexpected code in CI.
- Compromised registry credentials or signing keys.
- Unmaintained libraries lacking update paths.
- Default behavior shifts weakening validation, TLS, or serialization.
- Mismatches between scanned versions and versions actually running in production.

### 21.2. Controls at supply-chain boundaries

| Control | Objective | Evidence |
|---|---|---|
| Approved dependency policy | Avoid pulling unsuitable libraries arbitrarily | Manifests, review records |
| Lockfile/version control | Reproducible, traceable dependency resolution | Locked versions, build records |
| Software Composition Analysis (SCA) | Detect dependency vulnerabilities/risks | Scans with version, advisory, scope |
| SBOM | Know which components reside in artifacts | SBOM bound to build digest |
| Artifact provenance | Trace source, build, and artifact | Source commit, builder identity, digest |
| Signing/verification | Verify artifacts against signers/policies | Signatures, verification records |
| Protected build environment | Limit code/secret tampering | CI permissions, runner isolation, audit |
| Update/patch governance | Remediate vulnerable libraries by risk | Findings, owners, due dates, retests |
| Runtime reconciliation | Ensure scanned artifacts match deployed artifacts | Deployment digests, image inventories |

**An SBOM does not prove an application is secure**, and a dependency scan finding zero CVEs does not prove the absence of abuse paths or undisclosed vulnerabilities.

### 21.3. Evaluating dependency findings

An SCA alert requires checking:
- Is the component/version actually present in the deployed artifact?
- Is the vulnerable function called or exposed per risk?
- What is the impact if exploited, and what data/privileges are involved?
- What is the fixed version and compatibility impact?
- Are temporary mitigations, scope limits, and monitoring available?
- Who is the owner and when is the retest?
- Were transitive dependencies, shaded JARs, or runtime plugins missed?

Never substitute a single severity score for a full risk assessment. Conversely, claiming “code path not reachable” requires **technical grounds and evidence**, not mere assertion.

## 22. Secure configuration, IaC, and deployment

### 22.1. Source code and runtime config jointly determine security

A well-written Spring Security configuration class can still be defeated by route exclusions, active debug profiles, overly broad cloud IAM, or proxies trusting unprotected headers.

Critical configurations:
- Authentication/authorization filters and method security.
- CORS, CSRF, security headers, cookie/session settings.
- TLS client/server validation, trust stores, and certificate settings.
- Database credentials, grants, and encryption.
- API gateway routes, ingress/egress, and network policies.
- Debug logging, stack traces, and actuator/admin endpoints.
- Secret references, workload identities, and IAM.
- Storage bucket ACLs/policies, signed URLs, and retention.
- Container non-root permissions and sandbox settings.
- Queue producer/consumer scopes, retries, and DLQ access.
- Feature flags capable of bypassing controls.

### 22.2. Configuration files are not runtime evidence

An IaC file declaring a private bucket does not prove the live bucket was not altered outside the pipeline. A Kubernetes `NetworkPolicy` may fail to enforce if CNI/namespace/selector settings mismatch. You must:

1. Review configuration and policy design.
2. Test/scan IaC where appropriate.
3. Verify effective state in the target environment.
4. Run negative tests with unprivileged identities.
5. Detect drift after release.
6. Maintain change records, rollbacks, and control owners.

### 22.3. Environment parity and configuration drift

Staging and production may differ in IdPs, trust stores, network egress, data, feature flags, token audiences, secrets, JVM versions, and dependency endpoints. Passing staging tests supports design/implementation within staging; production requires risk-appropriate verification.

Never copy production secrets into test environments to “mimic production.” Use synthetic fixtures and controlled environments with representative configuration.

## 23. Frontend/mobile secure coding and API contracts

### 23.1. The frontend is a trust boundary

Browser/mobile clients can be modified, debugged, replayed, or bypassed via direct API calls. Never rely on the frontend for final business authorization.

Areas to examine:
- DOM XSS and unsafe HTML rendering.
- CSRF in cookie-based sessions.
- Token storage/handling, refresh/session lifecycles.
- Open redirects and client-side URL handling.
- Sensitive data exposed in source maps, local storage, or logs.
- Deep links, intent handlers, and untrusted external callbacks on mobile.
- Certificate/network validation through SDKs.
- Camera/file/notification access aligned with permissions and purpose.

### 23.2. UI visibility is not authorization

Showing a “Grade” button only to `TEACHER` users does not mean the grading endpoint is protected. Actors can invoke APIs directly. The backend must validate actor–class–assignment relationships, submission state, tenant, and field permissions.

### 23.3. API response minimization

Never return raw ORM entities containing `passwordHash`, internal flags, refresh tokens, private notes, or attributes unnecessary for the UI. Use explicit response DTOs and contract tests.

~~~java
public record LearnerSummaryResponse(
        long id,
        String displayName,
        int completedLessons
) {}
~~~

A concise DTO controls **field exposure**, but you must still verify **which objects** the caller is authorized to receive. Never use DTOs as a substitute for authorization.

### 23.4. Security headers and CORS

CSP, HSTS, `X-Content-Type-Options`, cookie attributes, and response headers help mitigate specific threats depending on the application. CORS dictates which origins browsers permit to read responses in certain flows; it **does not protect APIs from non-browser clients** and never replaces authentication/authorization.

Never configure wildcard `Access-Control-Allow-Origin` alongside incompatible credential settings just to let every frontend hit the API. Configuration must reflect real data flows and session models.

## 24. Code review: inspect data flows and permissions, not just style

### 24.1. Reviews should start from risk changes

Reviewers need to know:
- What new feature and data flows are introduced?
- Which actors and tenants are impacted?
- What are the entry points, sensitive sinks, and trust boundaries?
- Do prior security assumptions still hold?
- Are new dependencies, network accesses, secrets, parsers, or permissions added?
- Are batch/webhook/queue endpoints or background workers involved?
- Are authentication, authorization, validation, logging, or error handling altered?
- What is the impact on privacy, availability, monitoring, and rollback?

### 24.2. Pull request security checklist

- [ ] Inputs are parsed/validated at server-side boundaries.
- [ ] Parameterized queries and typed builders are used properly.
- [ ] User/tenant/object/action authorization is enforced on every entry point.
- [ ] No mass assignment or returning entities with sensitive fields.
- [ ] HTML/script/URL outputs use context-appropriate encoding/sanitization.
- [ ] CSRF, CORS, and session handling match the threat model.
- [ ] SSRF/file/network operations enforce allowlists, egress rules, and limits.
- [ ] Uploads/deserialization enforce size/type/depth/permission checks.
- [ ] Secrets are absent from source, test artifacts, and logs.
- [ ] Crypto/TLS use approved APIs; no trust-all logic.
- [ ] External calls/DB/queues have timeouts, quotas, and retries/idempotency.
- [ ] Audit logging is useful and leaks no PII/credentials.
- [ ] Dependency/config/IaC changes are reviewed according to risk.
- [ ] Positive/negative tests cover abuse cases and side effects.
- [ ] Build/release evidence binds to the code under review.

Checklists **support reviews**; they do not replace understanding business logic and risk.

### 24.3. Reviewer independence and authority

For high-impact changes—such as permission logic, private key handling, payment/grade integrity, or identity providers—policy may require reviewers with specialized expertise or independence. Organizations should enforce approval rules and never accept an “Approved” mark from the PR author as independent review evidence.

### 24.4. Good review comments

Unhelpful comment: “This looks insecure.”

Verifiable comment: “Endpoint `GET /submissions/{id}` fetches the entity by ID without checking its relationship to the authenticated principal. Recommend using a scoped repository/policy and adding a negative test where user A reads user B's submission; confirm neither response nor logs leak data.”

Good reviews identify the **risk, location/sink, expected behavior, remediation, and tests**.

## 25. Security testing strategy in development

### 25.1. Testing tiers

| Tier | Suited for | Limitations |
|---|---|---|
| **Unit test** | Validation, policy, parsers, error handling | Can mock away real data flows/runtime |
| **Integration test** | Controller–service–database, queues, storage policies | Test env scope may differ from production |
| **Contract/API test** | Schemas, field limits, auth/HTTP behavior | Does not automatically cover business workflows |
| **Negative security test** | Wrong identity, tenant, permissions, invalid inputs | Must check side effects and data coverage |
| **Property-based test** | Invariants across many generated inputs/edge cases | Needs quality generators and clear oracles |
| **Fuzz testing** | Parsers/protocols, malformed/unexpected inputs | Coverage/triage and harness determine effectiveness |
| **SAST** | Dangerous code patterns and data flows | False positives, blind spots, weak on business logic |
| **DAST** | Runtime app behavior, certain vulnerabilities | Limited by auth context, state/data coverage |
| **SCA** | Dependency vulnerabilities | Does not replace own-code review or reachability evidence |
| **Secret scanning** | Credential patterns in code/artifacts | May miss secrets and produce false positives |
| **IaC/config scan** | Policy misconfigurations in IaC | Effective runtime state may drift |
| **Manual secure review** | Business logic, chained flows, privilege flaws | Quality depends on reviewer and scope |
| **Penetration test** | Attacker-centric validation within scope/time | Does not guarantee all routes/flaws were checked |
| **Runtime monitoring** | Detect abuse attempts and control drift | Does not replace prevention and testing |

### 25.2. Security tests must have clear oracles

A “request denied” test must define:
- Real identities and permissions.
- Resource/tenant/action.
- Environment/build.
- Payload and expected status.
- Expected absence of sensitive fields.
- Database/queue/file/vendor side effects.
- Audit events, correlation IDs, and monitoring where needed.
- Timing of policy/state evaluation.

An HTTP 403 can still accompany an already-created export file due to misordered logic; tests checking only status codes miss that failure.

### 25.3. Negative tests must be realistic

~~~java
@Test
void anotherTenantCannotExportGrades() {
    var teacherA = fixtures.teacherOfTenantA();
    var classB = fixtures.classOfTenantB();

    assertThrows(AccessDeniedException.class,
        () -> exportService.requestExport(teacherA, classB.id()));

    assertFalse(exportJobRepository.existsForClass(classB.id()));
    assertFalse(storageTestProbe.hasNewExportForClass(classB.id()));
}

@Test
void untrustedRoleHeaderDoesNotChangePrincipal() {
    var learner = fixtures.learnerPrincipal();

    assertThrows(AccessDeniedException.class,
        () -> gradeService.changeGrade(
            learner, fixtures.otherLearnerSubmission(), 90));
}
~~~

Service and fixture names are illustrative. Real tests should exercise HTTP/runtime boundaries if logic could be bypassed in controller filters or serialization.

### 25.4. Risk- and coverage-driven testing

Do not force every PR to run full fuzzing or penetration tests. Split by cadence:
- PR: unit/integration authz, code scans, dependency/secret checks.
- Release: end-to-end flows, risk-based DAST, IaC/config verification.
- Periodic/event-driven: focused pentests, fuzzing, resilience drills, vendor reviews.
- Post-finding: exploit/regression tests targeting the exact root cause and sibling paths.

Frequency and depth depend on asset criticality, rate of change, threats, and obligations; no single fixed ratio fits every service.

## 26. CI/CD quality gates and security assurance

### 26.1. Pipelines are more than a stack of scanners

~~~mermaid
flowchart LR
    A["Threat / security requirement"] --> B["PR and secure code review"]
    B --> C["Build + unit/integration tests"]
    C --> D["SAST / SCA / secrets / config checks"]
    D --> E{"Gate decision"}
    E -->|"Pass / authorized exception"| F["Signed or traceable artifact"]
    E -->|"Fail"| R["Finding + remediation"]
    F --> G["Deploy to controlled environment"]
    G --> H["Runtime validation + monitoring"]
    H --> I["Assurance evidence/report"]
    R --> B
~~~

A gate requires:
- Defined **criteria**, severity/risk thresholds, exceptions, and authority.
- Recorded source/path scan scopes.
- Results bound to commits/builds/dependency manifests.
- Scanner failure handling: a scanner that fails to run **must never count as 0 findings**.
- Triage of false positives and time-bound accepted findings.
- Blocking mechanisms for policy-critical failures without uncontrolled bypasses.
- Artifact provenance and deployment mapping.
- Retests after fixes, not merely marking tickets Closed.

### 26.2. Do not confuse passing a gate with whole-system assurance

Passing a gate only supports concluding that **the checks executed under the recorded tools/configurations/rulesets and source scope** detected no criteria violations. It does not prove:
- Runtime executes that exact artifact.
- The threat model covers every abuse case.
- Dependencies harbor no unknown vulnerabilities.
- Business authorization has no bypasses.
- Production secrets/IAM/logging are properly configured.
- Vendor processing fulfills all obligations.

### 26.3. Example YAML gate policy

This configuration **illustrates internal rules**, not ready-to-run syntax for any specific CI provider.

~~~yaml
security_gate:
  policy_version: "sec-dev-2026-example"
  protected_branches: ["main", "release/*"]
  required_checks:
    - id: secure-tests
      evidence: ["test-results", "commit-id"]
      failure_behavior: "block"
    - id: secret-scan
      evidence: ["scan-report", "repository-scope"]
      failure_behavior: "block"
    - id: dependency-scan
      evidence: ["scan-report", "resolved-dependencies"]
      failure_behavior: "block-on-policy-threshold"
    - id: static-analysis
      evidence: ["findings", "ruleset-version"]
      failure_behavior: "block-on-policy-threshold"
  exception:
    required_fields:
      - "finding-id"
      - "scope"
      - "impact-and-residual-risk"
      - "approved-compensating-controls"
      - "approver"
      - "expires-at"
      - "retest-plan"
    unauthorized_bypass: "deny"
  release:
    require_artifact_build_mapping: true
    require_runtime_verification_for_critical_controls: true
~~~

Never use placeholder files to claim a live system enforces this gate. Verification requires collecting **actual pipeline configs, results, exceptions, and deployed artifact mappings**.

## 27. Traceability: from requirements to code, tests, and evidence

### 27.1. Security requirements need IDs and acceptance criteria

A requirement like “protect learner data” is too broad. Break it into verifiable claims:

| ID | Requirement | Code/control | Expected test |
|---|---|---|---|
| SC-REQ-01 | API reads submissions only for authorized users | Scoped queries, object policies | Cross-user 403/404 with no body leaked |
| SC-REQ-02 | Teachers only edit grades for assigned classes | Relation-aware authorization | Wrong-class/tenant denied, no DB mutation |
| SC-REQ-03 | Course search uses no SQL concatenation | Parameter binding | Injection payloads do not alter query semantics |
| SC-REQ-04 | Rich text executes no out-of-policy scripts | Output encoding/sanitizer | Stored XSS tests |
| SC-REQ-05 | User-supplied URLs cannot reach internal destinations | URL policy + egress | Redirect/DNS/IP SSRF tests |
| SC-REQ-06 | Uploads cannot read/write out of scope | Opaque IDs, storage policies | Path/content/authorization tests |
| SC-REQ-07 | APIs/workers do not log tokens | Structured logging, redaction | Synthetic token log/trace scans |
| SC-REQ-08 | Export jobs stay within tenant and do not replay side effects | Scoped jobs, idempotency | Forged/duplicate/stale tests |
| SC-REQ-09 | Error handling leaks no secrets/stack traces | Safe response mapping | Exception/failure tests |
| SC-REQ-10 | Releases come only from approved builds/dependencies | CI gates, provenance/verification | Build-to-deploy mapping |

### 27.2. Assurance traceability

~~~mermaid
flowchart LR
    R["Threat/Risk"] --> Q["Requirement + acceptance criteria"]
    Q --> C["Control + code owner"]
    C --> T["Test + result"]
    T --> E["Evidence + provenance"]
    E --> A["Assessment + limitation"]
    A --> F["Finding / action"]
    F --> C
~~~

A traceability matrix only has value when bound to **actual versions, owners, and results**, rather than checkboxes filled in a spreadsheet.

### 27.3. Evidence can be reused, but scope must be verified

A negative test for the `TEACHER` role on a `GET` endpoint does not implicitly prove an `EXPORT` endpoint, GraphQL resolver, or worker shares the same authorization. Policy designs and test helpers can be reused, but **each entry point and boundary must be assessed along its real execution path**.

## 28. Claim–Argument–Evidence for secure coding

### 28.1. Example scoped claim

> Across the listed production APIs managing submissions and grades in the assessed release, server-side validation, object/tenant authorization, safe query construction, and error handling are implemented; positive/negative tests confirm no unauthorized access or side effects occurred within tested flows.

This claim **does not** say “the entire platform has zero vulnerabilities.” It specifies targets, controls, and verification conditions.

### 28.2. Argument

1. Threat models and data-flow inventories identified in-scope entry points and sensitive assets.
2. Security requirements carry acceptance criteria for input, authentication, authorization, and output.
3. Code review verified controls sit on actual runtime paths.
4. Tests cover authorized actors, unauthorized actors, malformed data, anomalous inputs, and dependency errors.
5. Query/DB access, queues/storage, and logs were inspected for side effects.
6. Build, configuration, and deployment mappings prove runtime executes the tested version.
7. Runtime checks and monitoring detect drift or abuse.
8. Findings/gaps are reported with owners, remediation, and limitations.

### 28.3. Evidence to collect

- Threat models, attack scenarios, and data classifications.
- Security requirements/control mappings.
- Source commits, PR diffs, reviewers, approvals.
- Unit/integration/negative tests, tool versions, configurations, fixtures.
- SAST/SCA/secret results with scan scope and triage.
- Build artifacts, SBOMs, digests, signing/provenance where applicable.
- CI gate decisions and exception records.
- Deployment/config/version mappings.
- Runtime API/authorization/telemetry evidence.
- Incident/finding/remediation/retest records.
- Assessor conclusions with scope, period, exclusions, and uncertainty.

### 28.4. Three layers of effectiveness

| Layer | Question | Evidence | Do not assume |
|---|---|---|---|
| **Design** | Do controls address the actual threats and requirements? | Threat models, architecture decisions, requirements | Code might not implement it accurately |
| **Implementation** | Do real code/configs enforce controls at entry points? | Reviews, tests, effective policies | Controls might not hold consistently over time |
| **Operating** | Are controls and detection/remediation sustained across releases? | Release evidence, runtime tests, monitoring, findings | Cannot generalize to out-of-scope systems |

A linter reporting zero issues is insufficient to conclude **implementation effectiveness** for business authorization; testing and review of actual system semantics are required.

## 29. Evidence quality and test matrix for secure coding

### 29.1. Evidence quality criteria

| Attribute | Assessment question | Failing example |
|---|---|---|
| **Relevance** | Which security claim does the artifact support? | Using a TLS scan to prove object authorization |
| **Scope** | Which code paths, endpoints, tenants, environments, and clients were tested? | Testing REST only, omitting workers and batches |
| **Completeness** | Are all entry points and side effects inventoried? | Omitting GraphQL, caches, storage, and vendors |
| **Freshness** | Does evidence match current build, dependencies, config, and period? | Stale PR test from before a hotfix |
| **Provenance** | Who/what tool generated it, commit, ruleset, fixtures, timestamp? | Screenshot lacking build/test methodology |
| **Integrity** | Can artifacts be reconciled and unauthorized edits detected? | Hand-edited scan report without audit trail |
| **Reliability** | Are test oracles, scanners, environments, and assertions trustworthy? | Scanner failed while dashboard reports zero findings |
| **Representativeness** | Do test cases/samples cover distinct risk groups? | Testing only admin/single tenant while skipping other roles |
| **Repeatability** | Can another reviewer repeat the same verification? | “Tested manually” with no recorded steps |
| **Independence** | Does the assessor hold independence appropriate for audit goals? | Author self-approving own finding when policy requires peer review |
| **Confidentiality** | Is evidence handled to prevent exposing secrets/PII? | Copying raw production user records into an open ticket |

### 29.2. Minimum evidence metadata

A security test record should include:
1. **Evidence ID, risk/requirement/control/claim IDs**.
2. **Module/service, route, entry point, data flows** tested.
3. **Commit, build digest, dependency manifest, config, environment**.
4. **Principal/role/tenant/resource/action** under test.
5. **Fixtures and payload classes**, preferring synthetic data.
6. **Expected/actual**, HTTP responses, DB/queue/storage side effects.
7. **Tool/harness/version/ruleset** and executor.
8. **Run time/assessment period**, with timezone where needed.
9. **Scope exclusions**, assumptions, and known limitations.
10. **Review/approval**, findings, remediation, retests, links to artifacts.
11. **Evidence classification/retention** and access controls.

### 29.3. Comprehensive test matrix

| Test ID | Security requirement | Test scenario | Expected result |
|---|---|---|---|
| SC-T01 | Valid input schema | Missing/unknown/oversized fields | Rejected/bounded per contract |
| SC-T02 | SQL injection resistance | Course title containing SQL meta-characters | Query semantics unchanged, no data leaked |
| SC-T03 | No command injection | Filename containing shell metacharacters | No unintended commands executed |
| SC-T04 | BOLA protection | Learner A reads B's submission | Denied, no sensitive fields returned |
| SC-T05 | Tenant isolation | Tenant A teacher exports class B | Denied, no file/job created |
| SC-T06 | Field-level authorization | User alters `adminRole`/`tenantId` via JSON | Privileged fields unchanged |
| SC-T07 | Token validation | Token with wrong issuer/audience/signature | Rejected |
| SC-T08 | Password reset | Expired or reused token | No unauthorized reset |
| SC-T09 | Stored XSS | Comment containing active markup | Scripts do not execute per security policy |
| SC-T10 | CSRF | Cookie session with missing/wrong CSRF token | Rejected on in-scope endpoints |
| SC-T11 | SSRF | URL redirecting to private destination | No connection to prohibited destination |
| SC-T12 | Path traversal | Filename with parent traversal/symlink cases | No read/write outside storage scope |
| SC-T13 | Upload validation | Spoofed file type, archive bomb, oversized | Quarantined/rejected/bounded per policy |
| SC-T14 | Safe deserialization | Unapproved polymorphic types/deep nesting | Rejected/bounded parse, no side effects |
| SC-T15 | TLS validation | Remote certificate with wrong hostname/issuer | No trust-all behavior |
| SC-T16 | Secret handling | Synthetic credential in requests/errors | Not exposed in responses/logs/traces |
| SC-T17 | Safe error handling | DB/vendor exceptions with internal info | Client receives no stack/secrets |
| SC-T18 | Logging integrity | Inputs containing CRLF/control characters | No forged log events |
| SC-T19 | Resource limits | Large pages/requests, repeated jobs | Bounded CPU/memory/queue behavior |
| SC-T20 | Idempotency/replay | Duplicate job messages | No unauthorized duplicate side effects |
| SC-T21 | Stale authorization | Permissions revoked prior to worker execution | Handled per scope/expiry policy |
| SC-T22 | Queue producer identity | Forged/untrusted producer | Message rejected |
| SC-T23 | Storage authorization | Actor uses out-of-scope link/file ID | Denied per policy |
| SC-T24 | Runtime configuration | Debug/trust-all enabled in test | Detected by gates or runtime checks |
| SC-T25 | Supply-chain provenance | Artifact with mismatched signer/digest | Deployment rejected |
| SC-T26 | Monitoring health | Collector/scanner disabled in test | Reports error/gap, never false Pass |

**Note:** Test results only prove behavior in the tested environment and version. Tests simulating SSRF, file parsing, or resource exhaustion must run in authorized, bounded environments to avoid impacting production.

### 29.4. Verifying assertions and side effects

When testing unauthorized exports:
- Do not assert only HTTP status 403/404.
- Verify **no out-of-policy rows were read**, and no data leaked to responses/caches/logs.
- Ensure no unauthorized queue messages, objects/files, or vendor requests were created.
- On transaction rollback, verify whether async jobs/outbox events were still emitted.
- Verify the denied action's audit event is emitted cleanly without excessive tokens/PII.

Side effects may happen asynchronously after the HTTP response returns. For async workflows, tests should **poll/await with bounded timeouts** or use reliable test hooks rather than asserting immediately and assuming no job ran.

### 29.5. Confidence, coverage, and uncertainty

An assurance report should state:
- Which entry points/roles/tenants were tested.
- Which paths received only code review without runtime tests.
- Which negative tests are not yet covered.
- Tool blind spots and scan failures.
- Reviewer independence level.
- Changes that would invalidate existing evidence.

Never assign High confidence solely due to large test counts; a thousand happy-path unit tests can still miss a single cross-tenant authorization bypass.

## 30. Illustrative YAML evidence catalog

This is an **internal data template**, not real audit output or a mandatory standard schema.

~~~yaml
evidence_id: EVD-SC-EXPORT-2026-EXAMPLE
claim_id: CLAIM-SC-EXPORT-AUTHZ
requirements:
  - SC-REQ-01
  - SC-REQ-02
  - SC-REQ-08
control_owners:
  application: "Learning Backend"
  queue_and_storage: "Platform"
  assessment: "Security Assurance"
scope:
  system: "Learning Platform"
  environment: "production-equivalent-test"
  routes: ["/api/v1/classes/{id}/export"]
  components: ["java-api", "export-queue", "report-worker"]
  tenants: ["synthetic-tenant-a", "synthetic-tenant-b"]
  exclusions:
    - "Legacy batch export pending separate review"
source:
  commit: "Replace with actual source revision"
  build_digest: "Replace with actual artifact digest"
  dependencies: "Link to resolved manifest or SBOM"
  policy_version: "Replace with current control policy"
tests:
  - id: "SC-T05"
    expected: "Cross-tenant export is denied without side effects"
    actual: "Pending real test"
  - id: "SC-T20"
    expected: "Duplicate request creates no unauthorized duplicate export"
    actual: "Pending real test"
  - id: "SC-T21"
    expected: "Revoked authority follows async job policy"
    actual: "Pending real test"
evidence:
  methods:
    - "Authenticated integration API tests"
    - "Queue/job persistence assertions"
    - "Private storage probe with synthetic data"
    - "Authorization policy review"
  collected_at: "Populate actual timestamp"
  artifacts: []
assessment:
  status: "Insufficient evidence until tests executed"
  reviewer: "Assigned Security Assurance reviewer"
  limitations:
    - "No claim about other export paths"
review_triggers:
  - "Change to authorization, role, tenant or job schema"
  - "New gateway/worker path or storage policy"
  - "Security finding or runtime drift"
~~~

**Never place real credentials in YAML.** In actual use, placeholders must be replaced with verifiable evidence references and expected/actual outcomes.

## 31. End-to-end case study: securing a grade export flow

### 31.1. Business context and trust boundaries

The platform includes:
- Learner/instructor browser.
- API gateway and Java Learning API.
- Multi-tenant database.
- Queue receiving report generation requests.
- Report worker.
- Private object storage and signed download URLs.
- Email notification service.

Requirement: instructors may only export grades for classes they are currently assigned to, within their rightful tenant. Learners must not export grades of other classes. Reports must contain only approved fields and be downloaded solely by the authorized actor within the permitted window.

~~~mermaid
flowchart LR
    UI["Teacher browser"] -->|"authenticated export request"| API["Learning API"]
    API -->|"authorized job reference"| Q[["Queue"]]
    Q --> W["Report Worker"]
    W --> DB[("Grades DB")]
    W --> S[("Private report storage")]
    API -->|"authorized download"| S
    API --> N["Email notification"]
~~~

### 31.2. First-design anti-patterns

Suppose the API:
1. Accepts `classId` and `tenantId` from the request.
2. Checks only that the token holds the `TEACHER` role.
3. Enqueues the raw request directly.
4. Worker queries using the `tenantId` from the message.
5. Worker saves the file under a name derived from `classId`.
6. API sends a very long-lived signed URL.

Flaws:
- `TEACHER` role does not prove class assignment.
- Client-supplied `tenantId` is untrusted.
- Queue messages can be forged/replayed/stale.
- Worker may hold overly broad DB permissions.
- Filenames/paths risk collision/enumeration.
- URLs lack sufficient binding to actor/resource lifecycles.
- Events/logs may capture grades or tokens.

### 31.3. Threat analysis

| Threat | Boundary | Harm/impact |
|---|---|---|
| Changing `classId` | Browser → API | Disclosure of another class's grades |
| Spoofing `tenantId` | API → DB/worker | Cross-tenant data leak |
| Role-only authorization | API policy | Teacher exceeds assigned scope |
| Forged/replayed job | API/queue → worker | Unauthorized export, duplicate files |
| Job runs after revocation | Identity state → worker | Old permissions persist unintendedly |
| Guessable storage keys | Worker → storage | Unauthorized data access |
| Overly broad signed URLs | API → browser/storage | Link reuse or unintended sharing |
| Vendor notification log leak | App → email service | PII/file URLs exposed out of purpose |
| Resource flooding | API → queue | Worker and database availability degraded |

### 31.4. Proposed secure design

1. Server verifies principal and actor–tenant–class relationship from an authoritative source.
2. Export command holds only **job ID and server-approved scope**, never trusting client-declared roles.
3. Queue restricts producer identities; consumers validate schema, sender, and job reference.
4. Worker checks permissions per policy at execution time or verifies scoped delegated authorization with clear TTL.
5. Database queries enforce tenant/object scoping and parameterized statements; DB role is least-privileged.
6. Files are saved to private storage with server-generated opaque keys, never built from client filenames.
7. Downloads require authorization or scoped/time-bound signed links per design.
8. Reports enforce data minimization, omitting private notes or credentials.
9. Idempotency and retry controls prevent duplicate copies or unintended side effects.
10. Audit logs capture actor, class, job, resource, decision, outcome, and request correlation without grades or raw tokens.
11. Enforce quotas, timeouts, file size bounds, retention, and deletion.
12. Tests cover cross-tenant, forged/replayed/stale jobs, URL reuse, gateway bypasses, and monitoring health.

### 31.5. Java pseudo-code: creating an authorized job

~~~java
public UUID requestGradeExport(AppPrincipal actor, long classId) {
    ClassEntity courseClass = classRepository.findById(classId)
            .orElseThrow(NotFoundException::new);

    if (!classPolicy.canExportGrades(actor, courseClass)) {
        throw new AccessDeniedException("Export not permitted");
    }

    // Service creates job record with tenant/scope derived from trusted source.
    ExportJob job = exportJobRepository.create(
            actor.subjectId(),
            courseClass.tenantId(),
            courseClass.id(),
            ExportPurpose.TEACHER_GRADE_REPORT
    );

    // Outbox event carries only an opaque job ID, never raw grades.
    exportOutbox.enqueue(new ExportJobRequested(job.id()));
    return job.id();
}
~~~

A real system requires transaction/outbox consistency, retries/idempotency, actor state changes, logging, rate limits, and storage permissions. **Atomicity cannot be guaranteed** between DB and queue via two consecutive calls without a proper transaction/outbox design.

### 31.6. Worker processing the job

~~~java
public void handle(ExportJobRequested message) {
    ExportJob job = jobRepository.findById(message.jobId())
            .orElseThrow(InvalidJobException::new);

    if (!jobPolicy.canExecute(job)) {
        jobRepository.markRejected(job.id());
        return;
    }

    // Query relies on scope persisted in the verified job record.
    GradeReport report = gradeRepository
            .loadAuthorizedReport(job.tenantId(), job.classId());

    // Server generates the storage key; worker permissions are constrained.
    String objectKey = reportKeyFactory.newKey(job.tenantId());
    privateObjectStorage.put(objectKey, report.bytes());

    jobRepository.markCompleted(job.id(), objectKey);
}
~~~

This model is illustrative and does not yet handle concurrency/atomicity, cleanup when storage write succeeds but DB update fails, workflow cancellation, or crash recovery. Real architectures require state machines and idempotency.

### 31.7. Test and evidence plan

| Scenario | Test | Evidence |
|---|---|---|
| Teacher on assigned class | Allow export and download | API + job + object outputs |
| Teacher on different class | Deny, no queue/file | HTTP, DB/outbox, storage assertions |
| Learner sends `role=TEACHER` | Deny, ignore spoofed header | AuthN/AuthZ tests |
| Cross-tenant job message | Worker rejects | Queue/worker trace, no side effects |
| Duplicate job | Only expected reports per policy | Idempotency test |
| Revoked before worker runs | Handled per delegation/recheck policy | Temporal authorization test |
| Out-of-tenant storage prefix | Deny | Effective IAM policy + negative test |
| Expired/shared signed URL | Matches scope/TTL/revocation design | Download tests |
| Large report | Bounded processing | Resource/queue metrics |
| Logging | No raw grades/tokens | Synthetic data log scan |
| Legacy export | Separate investigation | Inventory/evidence gap record |
| Release mapping | Matches commit/build/config | CI artifacts and deployment digest |

### 31.8. Scoped conclusion

> **Claim:** Within the identified scope of the Java API, export queue, report worker, and private storage, tested grade-export paths enforce server-side authorization and data/tenant scoping; negative tests prevent unauthorized exports or out-of-policy side effects on the recorded build and environment.
>
> **Limitations:** Legacy batch flows and one vendor callback were not tested; do not generalize conclusions to those paths.
>
> **Next steps:** Complete discovery, test on production-equivalent configuration, reconcile runtime deployment, and retest when permission/queue policies change.

This illustrates **how to present a conclusion**, not real test results from a live system.

## 32. Findings, remediation, retest, and residual risk

### 32.1. Honest outcome classification

| Status | Meaning | Example |
|---|---|---|
| **Pass/Supported** | Control is proven to meet criteria within scope/period | Cross-tenant denial test passes on inspected API/worker |
| **Fail/Unsupported** | Observable deviation exists | API returns tenant B grades to teacher A |
| **Insufficient evidence** | Lacks coverage/sources to conclude | Legacy job worker not yet inspected |
| **Not applicable** | Requirement demonstrably does not apply | In-scope endpoint has no upload functionality |
| **Exception/accepted risk** | Internal deviation governed under authority, never converted to Pass | Legacy endpoint bounded with expiry and retirement plan |

Unreproduced defects lacking adequate coverage **must not be assumed non-existent**. Assess evidence gaps and monitoring based on risk.

### 32.2. Example finding: API BOLA

**Finding ID:** SC-FIND-EXAMPLE-01.

**Observation:** Teacher A calls `GET /classes/{id}/grades` with class B's ID and receives B's data despite having no assignment relationship.

**Evidence:** test principal/class mapping, synthetic request/response, relevant code path, query trace, build/deployment identifiers.

**Root cause:** checks only `TEACHER` role, missing resource-relationship/tenant authorization.

**Impact:** unauthorized grade disclosure impacting confidentiality and privacy; potentially extends to exports/workers if sharing the same policy.

**Containment:** restrict endpoint or block unauthorized path per authority and impact.

**Remediation:** scoped repository/policy checks, method-level enforcement where appropriate, inspect sibling endpoints and background jobs.

**Retest:** assigned teacher still reads own class; other teachers are denied; no unauthorized DB queries/responses/queues/export side effects; runtime build mapping matches.

**Closure evidence:** source diff, PR approval, test results, deployment and runtime probes, reviewer conclusion, and residual risk if sibling paths remain unverified.

### 32.3. False positives and false negatives

A scanner flagging injection on a properly parameterized query may be a false positive. A competent reviewer must verify the data flow and document the rationale. Never mark a finding as false positive simply because “testing didn't exploit it.”

Conversely, zero scanner findings may mean the tool failed to run, missed paths, used weak rulesets, or lacked business logic context. The program must track **scan health, coverage, and negative/security regression tests**.

### 32.4. Risk acceptance must be bounded

A decision to accept residual risk should record:
- Finding, asset, data, entry points, affected actors.
- Abuse scenario and impact/likelihood/uncertainty.
- Which controls pass, which fail, and related evidence.
- Compensating controls, time limits, and scope.
- Remediation options, cost/feasibility, and plan.
- Authorized decision-maker, mandatory obligations, and next review date.
- Reassessment triggers on incidents or system changes.

Internal acceptance neither makes a vulnerability disappear nor waives mandatory legal or contractual obligations.

### 32.5. Distinguishing symptom fixes from root-cause remediation

Example after a BOLA finding:
- **Local fix:** add a check in one controller.
- **Root-cause remediation:** update authorization policy patterns, repository scoping, code review checklists, tests across similar entry points, queue worker permissions, monitoring, and trust-boundary architecture.
- **Assurance:** verify the fix is deployed, inspect sibling paths, and report any remaining unverified scope.

Merely closing a ticket when its status moves to Done is not security assurance.

## 33. Continuous secure coding assurance in the SDLC

### 33.1. When is reassessment needed?

- Adding APIs, routes, GraphQL resolvers, gRPC methods, or admin endpoints.
- Changing user roles, tenant models, permissions, workflows, or token lifecycles.
- Adding parsers/file types, URL fetches, rendering engines, or external commands.
- Expanding personal data, adding new vendors, or adopting new analytics purposes.
- Changing queue/event schemas, workers, retries, storage, or signed URL behavior.
- Upgrading frameworks/JDKs/dependencies/container runtimes.
- Changing cryptographic algorithms, TLS trust stores, or key/certificate/secret lifecycles.
- Changing cloud IAM/network/DB policies, CORS/CSRF, or feature flags.
- Receiving vulnerability advisories, incidents, pentest findings, or complaints.
- Disabling tests/tools, narrowing scan scopes, or losing evidence freshness.

### 33.2. Integration into the lifecycle

| Phase | Secure coding/assurance activity | Evidence |
|---|---|---|
| **Discovery** | Assets, data, abuse cases, security/privacy objectives | Context and risk records |
| **Architecture** | Trust boundaries, threat models, policy design | DFDs, decisions, requirements |
| **Implementation** | Safe APIs, authorization, validation, secrets | Code, reviews, unit tests |
| **PR** | Risk-aware reviewers, policy/scan gates | Diffs, approvals, findings |
| **CI/CD** | SAST/SCA/secrets/config tests, artifacts, provenance | Tool results and build mappings |
| **Release** | Approvals, configs, deployment mappings, security regressions | Release records, deployment evidence |
| **Operations** | Monitoring, rate limits, runtime checks, issue tracking | Logs, alerts, control health |
| **Incident** | Containment, analysis, remediation, and retesting | Incident records, evidence |
| **Periodic assurance** | Review coverage, exceptions, gaps, and change triggers | Assessments, control statuses |
| **Decommission** | Revoke credentials, stop endpoints, handle stored data | Cleanup/retirement evidence |

### 33.3. Protecting the evidence pipeline itself

- Scanner failures must report **tool error or incomplete result**, never turning into Pass.
- Test reports bind to the exact commit/build and cannot be overwritten by other jobs.
- Tool and ruleset versions are tracked.
- Synthetic control tests prove scanners/policy gates still catch sample flaws in controlled environments where appropriate.
- Logs/metrics enforce health checks, timestamps, and source coverage.
- Evidence applies appropriate access/retention without leaking production secrets into dashboards.
- When tests are skipped or quarantined, reports show them clearly rather than counting them as passes.
- When gates are bypassed via emergency changes, require approvals, expirations, logs, and post-release retests.

### 33.4. Human review and automation complement each other

SAST/SCA scan broad surfaces quickly; unit/integration tests verify defined behavior; pentests explore attacker paths; manual reviews understand domain logic; runtime monitoring detects drift and abuse. A mature program **combines multiple sources** rather than treating any single tool as a certificate of “application security.”

## 34. Roles, RACI, and responsibilities

R = Responsible (executes), A = Accountable (final authority per delegation), C = Consulted, I = Informed.

| Activity | Product/Data owner | Developer/Tech Lead | AppSec/Assurance | Platform/DevOps | Risk owner |
|---|---|---|---|---|---|
| Define abuse cases and impact | A/R | R supporting | C | C | I |
| Security requirements/acceptance criteria | C | A/R technical | R/C | C | I |
| Design authz/data flows | C | A/R | C | C | I |
| Write code and unit/integration tests | I | A/R | C | C | I |
| PR secure review | C | A/R, independent reviewer per policy | C/R when high-risk | C | I |
| SAST/SCA/secrets/config scanning | I | R triage | A on assurance policy | R operating gates | I |
| CI/CD and artifact/deployment mapping | I | C | C | A/R | I |
| Security testing/assessment | C | R supporting | A/R | R supporting | I |
| Remediation and retest | C | A/R code | R verification | R infra | I |
| Residual risk acceptance | C | C | C | C | A/R |
| Incident triage and emergency controls | C | R technical | R/C | R | A or I per process |
| Continuous monitoring and review | C | R code | A/R assurance | R operations | I |

This table is **illustrative** and does not replace organizational RACIs. Assign clear owners for controls and separate self-attestation from independent review per audit needs.

## 35. Metrics and governance reporting

| Metric | Purpose | Pitfalls to avoid |
|---|---|---|
| % high-risk APIs with object/tenant negative tests | Authz coverage | Testing one route does not represent all routes |
| % security requirements traced to code/tests/evidence | Traceability | A checkbox does not prove an effective control |
| Number of open and overdue critical/high findings | Risk debt | Severity alone fails to convey impact |
| Median remediation time by flaw class | Fix capability | Fast fixes without retests remain unproven |
| % remediations with runtime retest | Closure quality | Ticket Done is not evidence |
| % high-risk PRs with policy-compliant reviewers | Review governance | Reviewers lacking context can still miss bugs |
| % CI security checks completing successfully | Tool health | Unexecuted scanners differ from 0 findings |
| SCA findings by deployed artifact | Dependency exposure | Manifest scans do not reflect all runtime assets |
| Number of secret exposure incidents and time-to-revoke | Secret hygiene/response | Seeing no secrets does not prove none exist |
| % endpoints with abuse-case tests | Threat-to-test coverage | Denominator missing shadow routes |
| Number of bypass/direct paths or authz regressions | Trust-boundary visibility | Few findings may reflect weak discovery |
| % critical control evidence fresh within period | Evidence freshness | Stale evidence cannot support current Pass |
| % overdue exceptions | Risk governance discipline | Expired exceptions do not auto-renew |
| % releases mapped to scanned/tested artifacts | Build-to-runtime integrity | CI pass does not prove the right artifact deployed |
| Number of privacy/security complaints/incident patterns | Real-world feedback | Zero complaints does not prove zero harm |

Governance reports should present **top risks, actually proven controls, scope/period, uncertainty, findings, owners, and decisions needing leadership support**—not a single composite “secure coding score.”

## 36. Common mistakes

**“Code compiles and unit tests pass means it is secure.”** Insufficient. Unit tests may cover only happy paths and miss BOLA, SSRF, race conditions, or runtime drift.

**“Using a security framework means every endpoint is protected.”** False when route exclusions, misconfigurations, direct paths, or missing object authorization exist.

**“The client already validated, so the backend can trust the input.”** Clients can be modified or APIs called directly.

**“Successful login grants permission to read any record ID.”** Authentication does not replace resource/tenant authorization.

**“One `TEACHER` role suffices to edit grades for any class.”** Requires relationships, tenant, resource state, and action policies.

**“One escaping function solves all injection/XSS.”** Each interpreter/sink requires its own context-appropriate code/data separation or encoding.

**“Using `PreparedStatement` is enough for database security.”** Still needs DB grants, tenant scoping, data minimization, and query/resource limits.

**“CORS protects APIs from outsiders.”** CORS is a browser policy; it does not replace AuthN/AuthZ and non-browser clients bypass it.

**“Any JWT is trustworthy once decoded.”** Must validate signature, issuer, audience, expiry/type, and permissions.

**“Adding `HttpOnly` cookies solves CSRF/XSS.”** Cookie flags help against certain threats but do not eliminate all conditions.

**“Blocking `localhost` prevents SSRF.”** Redirects, DNS rebinding, IPv6, link-local, private networks, and egress paths remain.

**“Filenames without double dots are safe.”** Path traversal also involves encodings, symlinks, and TOCTOU; use opaque IDs and permissions.

**“A `.pdf` extension means the file is safe to parse.”** Must validate contents/limits, parser behavior, isolation, and storage access.

**“Base64 is encryption.”** It is encoding and provides no confidentiality.

**“`SHA-256(password)` suffices for password storage.”** Requires dedicated password hashing with appropriate parameters.

**“A scanner reporting 0 findings proves no vulnerabilities exist.”** Scanners have blind spots, may fail to execute, and miss business logic flaws.

**“An SCA report proves dependencies are patched in production.”** Must link dependency versions to deployed artifacts and inspect scope and runtime.

**“No secrets at HEAD means none were ever leaked.”** Commit history, images/artifacts, and CI logs may still hold credentials.

**“HTTP 403 proves no side effects occurred.”** The API may have created files or queued events prior to denying.

**“No exception stack traces on the UI means no data leaks.”** Logs/traces/metrics may still contain raw tokens and personal data.

**“Deploying a code fix closes the finding.”** Requires retesting the right artifact/config, checking sibling paths, and gathering evidence.

**“Risk accepted means a technical failure becomes a Pass.”** Acceptance alters neither technical reality nor mandatory obligations.

**“Secure coding is solely AppSec's responsibility.”** Product, Developers, Platform, Data, QA, Security, and Risk owners all share duties.

## 37. Hands-on exercises

### Exercise A — BOLA in a learner API

An API `GET /api/submissions/{id}` checks only for a valid bearer token before returning a submission. Tasks:
1. Identify the trust boundary, asset, actor, and threat.
2. Write a security requirement with acceptance criteria.
3. Propose a policy using principal, tenant, and ownership/resource relationships.
4. Design negative tests across different users, tenants, and roles.
5. Identify side effects and data fields to verify.
6. Write a scoped Claim–Argument–Evidence.

**Hint:** A valid token does not prove permission on a specific submission.

### Exercise B — SQL injection and data permissions

A system searches courses by keyword, sort field, and tenant. The team changed the keyword to a bind parameter, yet the sort field is still concatenated from the query string, and `tenantId` comes from a browser-supplied header.

Classify remaining vulnerabilities, design an allowlist for sorting and tenant authorization, and propose DB permission scopes and tests. Explain why a parameterized keyword alone cannot protect every trust boundary.

### Exercise C — Stored XSS in forums

Learners submit rich-text discussions rendered in browsers and email notifications.

Identify distinct sinks, an allowed rich-HTML policy, output encoding/sanitization, CSP defense in depth, and negative tests. Explain the limits of checking only HTML text context while ignoring template/URL/attribute contexts.

### Exercise D — SSRF and URL import

A Java backend lets instructors enter a URL to fetch documents. Engineering checked only that the string starts with `https` and blocked `"localhost"`.

Design an allowlist, redirect/DNS/IP validation, egress policies, request limits, credential isolation, and a test matrix. Include IPv6, link-local, DNS rebinding, and hostname encoding cases.

### Exercise E — Uploads and file parsing

The platform accepts PDF/ZIP submissions, runs OCR, and saves objects. A user uploads a large archive containing oddly named files.

Design quarantine, content verification, resource bounds, scanner/worker isolation, random object keys, per-user/tenant authorization, retention, and tests. Define how errors are handled per policy when the scanner is unavailable.

### Exercise F — Tokens and CSRF

An app uses session cookies on web and bearer tokens in the `Authorization` header on mobile. The team wants to disable CSRF protection system-wide “because the API uses JWT.”

Analyze each authentication mechanism and endpoint, where browsers auto-attach credentials, `SameSite`/CORS/CSRF tokens, XSS/token storage, and tests. Avoid blanket conclusions without data-flow evidence.

### Exercise G — Queues and stale authorization

A teacher creates an export job while assigned to class A. Permission is later revoked, yet the worker receives the delayed message alongside a duplicate message.

Design rules for rechecks/delegation TTL, queue identity, job states, idempotency, storage keys, URL expiry, and auditing. Write tests ensuring no unauthorized side effects occur.

### Exercise H — Log reading and secret incidents

A developer accidentally logged an API token in one release. Secret scanning on HEAD no longer flags it after the fix.

Propose:
- Investigating the exposure window and where logs/artifacts were stored.
- Rotation/revocation and containment.
- Restricting log access.
- Redaction and regression tests.
- Retest evidence, deployment mapping, and incident closure.
- Distinguishing “no longer in code” from “no longer usable.”

### Exercise I — Security gate

CI reports 0 critical findings, yet the SAST job was skipped due to timeout. The SCA scan ran on a different manifest than the deployed artifact; the reviewer clicked Approved.

Evaluate evidence quality, coverage, scanner health, provenance, build/deploy mapping, and policy gates. State which conclusions can and cannot be drawn and prioritize remediation.

### Exercise J — Security assurance report

For a hypothetical assessment period:
- 60 endpoints inventoried; 8 legacy endpoints lack owners.
- 40/60 have properly scoped negative authz tests.
- One endpoint leaks another tenant's grades when `classId` is modified.
- 3 services have debug-logging bugs leaking tokens in staging; production impact unknown.
- Dependency scanner failed on the last two runs.
- 100% of production APIs use HTTPS.
- The export report worker has not been tested for stale authorization.

Tasks:
1. Distinguish control failures, design/ownership gaps, and evidence gaps.
2. Write a claim stating scope, period, and limitations.
3. Prioritize risks by data/impact rather than finding counts.
4. Propose containment, root-cause remediation, retesting, and owners.
5. Explain why HTTPS coverage does not prove BOLA is resolved.
6. Identify questions to investigate before concluding on production token exposure.
7. Design a dashboard that never turns scanner failures into “zero vulnerabilities.”

### Exercise K — Threat-driven code review

A PR adds “Preview image from URL” and “Download OCR result.” The PR validates URL length, but the HTTP client follows redirects; the downloaded file path comes from a query parameter; logs print full URLs.

Act as security reviewer: write concrete comments pointing out risks, sinks, controls, tests, and evidence required before merge. Address data classification and keeping credentials out of URLs/logs.

### Exercise L — Designing a secure coding program

Create a 90-day plan for a small Java team:
- Inventory entry points and high-risk workflows.
- Define a secure coding baseline and threat-driven training.
- Add PR review checklists and appropriate SAST/SCA/secret gates.
- Build negative integration tests for tenant/object authorization.
- Reduce privileged dependencies/secrets and review configurations.
- Bind findings to owners, due dates, retests, and exceptions.
- Create an evidence catalog and metrics for the CISO.
- Define reassessment triggers after feature/dependency/runtime changes.

**Criteria for a strong solution:** risk prioritization, clear owners, measurable acceptance criteria, stated evidence/limitations, and adjustment mechanisms when tests uncover failures.

## 38. Evidence-backed secure coding checklist

Checklists aid reviews and assurance; **checking every box does not imply all vulnerabilities are eliminated**.

- [ ] Asset/data classifications, entry point inventories, and threat/abuse scenarios exist.
- [ ] Security requirements carry IDs, acceptance criteria, and owners.
- [ ] Clients, vendors, queues, files, databases, model outputs, and headers are evaluated per trust boundary.
- [ ] Inputs are validated server-side for type, length, range, depth, business rules, and resource limits.
- [ ] SQL/NoSQL/LDAP/OS/template sinks use safe APIs, parameter binding, or allowlists.
- [ ] Authentication enforces complete credential/session/token lifecycles and validation.
- [ ] Authorization checks principal–tenant–resource–action–state across every entry point.
- [ ] No mass assignment or returning sensitive fields via raw entities.
- [ ] Context-appropriate XSS controls; rich HTML sanitized per policy where needed.
- [ ] CSRF/CORS/cookie/security headers match real browser/session behavior.
- [ ] SSRF enforces destination policies, redirect/DNS/IP/egress checks, and resource bounds.
- [ ] File uploads/downloads enforce ownership, content validation, private storage, and limits.
- [ ] Deserialization/parsers enforce schemas, type restrictions, depth/size limits, and safe configuration.
- [ ] Cryptography uses approved libraries/algorithms, key management, and secure randomness.
- [ ] TLS/client validation avoids trust-all or hostname bypasses.
- [ ] Secrets are absent from code, logs, URLs, and artifacts, with rotation/incident response.
- [ ] Error handling leaks no internal details and does not fail open on sensitive actions.
- [ ] Logging is structured, records necessary audits, and protects sensitive data.
- [ ] APIs/queues/workers enforce rate limits, timeouts, concurrency/quotas, and idempotency as needed.
- [ ] Queues/webhooks validate identity, schemas, replay, and stale-authorization rules.
- [ ] Dependencies, build plugins, images, and artifacts are governed/scanned by risk.
- [ ] CI/CD gates verify tool health, ruleset versions, exception approvals, and build mappings.
- [ ] Secure code reviews examine business authorization and data flows, not merely style.
- [ ] Positive/negative/integration tests cover input, identity, authz, side effects, and bypasses.
- [ ] Test results record commit/build/config/env/actor/resource and expected/actual outcomes.
- [ ] Scanner false positives are triaged with evidence, never dismissed arbitrarily.
- [ ] Skipped/failed scanners are never counted as “0 findings.”
- [ ] Traceability links risk → requirement → control/code → test/evidence → assessment.
- [ ] Design, implementation, and operating effectiveness are distinguished.
- [ ] Assurance conclusions state scope, period, population, confidence, and exclusions.
- [ ] Findings specify impact, root cause, owner, remediation, retest, and residual risk decisions.
- [ ] Risk acceptance never converts a Failed control into Pass or waives mandatory obligations.
- [ ] Monitoring/review triggers exist for code, framework, data, identity, policy, or vendor changes.

## 39. Key takeaways

- **Secure coding is the practice of building and maintaining code to meet security objectives**, not merely writing code that runs or satisfies scanner scores.
- **Threats and trust boundaries must drive requirements**: users, services, queues, files, vendors, and runtimes do not share equal trust levels.
- **Input validation does not replace output encoding**, SQL parameter binding does not replace authorization, and TLS does not replace purpose limitation.
- **Authentication does not equate to authorization**; verify the actor's permission on the exact object, tenant, action, and state.
- **The server must protect data and side effects across every entry point**, including workers, caches, exports, storage, and legacy paths.
- Injection, XSS, CSRF, SSRF, path traversal, deserialization, and resource exhaustion require **context-specific** controls; no single regex or scanner handles them all.
- Secrets, keys, tokens, and logs are integral to secure coding; when credentials leak, **revoke/rotate and investigate**—do not simply delete the source line.
- Safe libraries/frameworks provide a solid base, yet configurations, privileges, data flows, and production behavior still require verification.
- **SAST, SCA, DAST, code reviews, fuzzing, negative tests, and runtime monitoring complement each other**; a Pass holds only for the assessed scope, tools, and period.
- Assurance requires **Claim–Argument–Evidence**, linking threats/risks, requirements, code controls, tests, deployed artifacts, and bounded evaluations.
- **Control failures differ from evidence gaps**; both must be managed honestly via remediation, retesting, ownership, and risk decisions.
- Mature programs sustain the loop **threat modeling → secure implementation → security tests → evidence assessment → findings/remediation → continuous monitoring/reassessment** across development and operations.
