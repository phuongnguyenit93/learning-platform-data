# Security coding standard

## 1. Objectives of a security coding standard

A security coding standard is a set of rules that helps developers implement security requirements consistently, in a reviewable and verifiable way. A useful rule must clearly state when it applies, what behavior is mandatory, what mistakes must be avoided, and what evidence proves that the code meets the rule.

In the **Secure development** chapter of the **SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS** module, the coding standard serves as the bridge between information security objectives, threat models, architecture, and test criteria. The objective does not stop at a checklist of "validate input, use encryption, enable logging," but must be translated into concrete contracts at the system boundaries that need protection.

After this lesson, learners should be able to:

- Distinguish among security requirements, architectural decisions, coding rules, and code formatting conventions.
- Write rules with an identifier, scope, enforcement level, error handling, and acceptance criteria.
- Apply rules to authentication, authorization, data, logging, configuration, and recovery.
- Combine automated checks, reviews, and behavioral testing without treating a single tool as evidence for every type of risk.
- Manage versions, exceptions, and updates to the standard as the product changes.

The rule IDs and thresholds in this lesson are internal examples for learning how to write specifications, not official clause IDs from an external standard. [OWASP ASVS](https://asvs.owasp.org/) provides a foundation of requirements and verification for web applications and web services; [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) provides context for secure development practices in the SDLC. When mapping to them, a project must record the exact source version and specific clauses selected.

## 2. Where does the coding standard sit in security design?

| Document type | Primary question | Example for an invoice service |
| --- | --- | --- |
| Security objective | Which asset needs to be protected? | Invoice data must not be read across tenants |
| Threat model | Who can cross a boundary and how? | A user modifies an invoice ID to access another tenant's resource |
| Security requirement | What must the system do and how is it proven? | Every path that reads an invoice must verify identity, permissions, and tenant scope |
| Architectural decision | Where are controls placed? | Trusted identity context, policy service, and scoped queries |
| Coding standard | Which patterns and APIs must developers use? | Do not take the effective tenant from the request body; do not call unscoped repository methods |
| Style guide | How is the code formatted? | Variable naming, line wrapping, imports |
| Test plan | What evidence confirms the requirement? | Cross-tenant requests are rejected without returning data or creating side effects |

A coding standard does not replace architecture. A rule stating "every request must have an identity" requires a verified source of identity; a developer cannot make it true merely by renaming a header to `trusted-user`. Conversely, good middleware can still be bypassed if a new endpoint or a queue-processing worker does not go through that path.

```mermaid
flowchart LR
    R[Risks and assets] --> Q[Security requirements]
    Q --> A[Architectural enforcement points]
    A --> C[Scoped coding rules]
    C --> I[Code and deployment configuration]
    I --> T[Review and behavioral testing]
    T --> O[Evidence, operations, and feedback]
    O --> R
```

A rule like "always use the framework" is insufficient: it must specify which security feature of the framework to use, which paths are protected, what configuration is mandatory, and the behavior when misconfigured. Do not assume that an annotation or function name is proof that the behavior is actually enforced.

## 3. Identifying scope and risks before writing rules

An example product includes a multi-tenant API, an event-processing worker, an administration page, and a report export feature. Points to consider include HTTP input, messages from a queue, data stored in a database, content returned from partners, and background jobs.

Data coming from a database or internal service is not automatically safe in every context. It may originate from a user, be stale, or not yet be authorized for the current action. Origin and purpose must be traced instead of classifying data solely by where it was just read from.

| Risk ID | Scenario | Property to preserve |
| --- | --- | --- |
| R-01 | Input has invalid structure, values, or limits | Processing integrity and availability |
| R-02 | Spoofed identity, missing permissions, or cross-tenant access | Confidentiality and privilege separation |
| R-03 | Data is interpreted as SQL, command, HTML, or template | Execution and data integrity |
| R-04 | Secrets, sensitive data, or internal details are exposed | Confidentiality and safe investigation capability |
| R-05 | Parsers, files, or outbound connections have overly broad capabilities | Resource limits and system boundaries |
| R-06 | Non-atomic checks and updates, or errors creating partial state | Business integrity and recoverability |
| R-07 | Configuration, dependencies, or exceptions defeat controls | Consistency and security maintainability |

The standard's scope must specify languages/runtimes, frameworks, component types, and processing flows. A rule set for REST controllers does not automatically cover batch jobs, queue consumers, or generated code. For Java, [Oracle's Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html) is a specialized reference; language features do not eliminate authorization flaws, injection, or unbounded resource usage.

## 4. Structure of an enforceable rule

### 4.1. Minimum contents of a rule card

| Field | Purpose |
| --- | --- |
| Rule ID and version | Track the rule stably as documentation evolves |
| Related risks and requirements | Clarify why the rule exists and the target to achieve |
| Applicable scope | Components, operations, data types, and relevant conditions |
| Enforcement level | Distinguish mandatory requirements from conditional guidance |
| Rule statement | Observable behavior, avoiding vague words like "appropriate" unless defined |
| Accepted patterns | APIs, libraries, or control structures chosen by the project |
| Violating patterns | Implementations that fail even if they appear equivalent |
| Failure behavior | Reject, halt task, rollback, or recover within a defined scope |
| Verification method | Static checks, reviews, unit/integration tests, and required evidence |
| Exceptions and owner | Who may accept risk, the scope, and the expiration |

In this lesson, **MUST** means a mandatory condition under internal policy; **SHOULD** is the default to follow, where deviating requires justification and project approval; **MAY** is an optional choice under the stated conditions. Do not use SHOULD to evade an inherently mandatory business or security requirement.

A rule's enforcement level differs from the severity of a specific finding. The same pattern can have different consequences depending on the data, permissions, and accessibility. Triaging findings must be contextual, but that does not invalidate the rule itself.

### 4.2. Example rule card for object authorization

```yaml
id: SCS-AUTHZ-001
version: 1
level: MUST
title: Check resource permissions and tenant scope
appliesTo:
  - APIs reading and modifying multi-tenant resources
  - Workers executing actions on behalf of users
riskRefs:
  - R-02
requirementRef: REQ-INVOICE-ACCESS-01
statement: >-
  Before returning data or modifying a resource, the system must
  verify identity, action, and resource scope according to policy.
failureBehavior: Reject, return no data, create no unauthorized side effects
verification:
  - Review source of identity context and policy enforcement point
  - Test same-tenant authorized, insufficient permissions, and cross-tenant
exceptionProcess: Record with owner, compensating controls, and expiration
ownerRole: Application security owner
```

This is an illustrative structure, not an executable configuration. `requirementRef` must point to a real project requirement; merely declaring this field does not create a control. Tests must prove the actual behavior of the effective processing path.

## 5. Baseline rule set for common boundaries

### SCS-IN-001 — Parse and validate data against a contract

**MUST:** Input must have rules for type, structure, allowed fields, size limits, and necessary business conditions before use. Client-side checks only support user experience; the server entry point processing the data must enforce the corresponding contract.

For example, monetary amounts require clear units and value ranges; an update object only accepts user-modifiable fields; arrays and nested data require limits. Normalization rules must be consistent between validation and usage, avoiding multiple ways of parsing/decoding that yield different results. Do not ban all Unicode or quotation marks simply because a regex is hard to write.

**Verification:** Test boundary values, missing/null values, extra fields, deeply nested data, oversized payloads, and cross-field constraint violations. Confirm that errors are handled before side effects occur. [OWASP Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) distinguishes syntactic and semantic validation; validation does not replace authorization or safe APIs where data is consumed.

### SCS-ID-001 — Effective identity comes from a verified source

**MUST:** Business code uses the identity context produced by a trusted authentication mechanism. Do not take effective identity, roles, or tenant solely from client-supplied body, query parameters, or headers. For tokens or assertions, use the verification component per the system contract before trusting claims.

HTTP paths, background jobs, and service calls each need an explicit contract: who is the effective actor, which permissions are delegated, the scope, and the time of verification. A message containing a `userId` field does not by itself prove that user requested the action or still has permission to perform it.

**Verification:** Missing, invalid, policy-expired identities, or client-forged claims must not grant access. Check both new endpoints and workers; a request passing through a gateway does not allow the backend to blindly trust all headers if a direct path still exists.

### SCS-AUTHZ-001 — Authorization for actions and resources

**MUST:** Every sensitive read/write path must check permissions per policy, including tenant scope and necessary object conditions. Resources with valid or unguessable IDs still require authorization. Do not merely hide a UI button or check a coarse role while skipping checks on the actual resource.

The enforcement point must be server-side and cover detail reads, lists, exports, attachments, batch jobs, and background operations. When required permissions cannot be determined, do not default to allow. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) is a reference on deny-by-default, least privilege, and request/resource checks.

**Verification:** Include valid, insufficient-permission, cross-tenant, and ID/path-manipulation cases. For rejected cases, confirm no unauthorized data or side effects occur; error codes and resource existence disclosures must follow the defined contract.

### SCS-INJ-001 — Separate data from execution languages

**MUST:** Use parameterized APIs for values in SQL; do not concatenate input into SQL, shell commands, expressions, or executable templates. Non-parameterizable parts such as column names or sort directions must be mapped from a preconfigured set of choices.

Illustrative JDBC example for a schema using numeric IDs, with `authenticatedTenantId` obtained from a trusted context:

```java
String sql = "SELECT id, total_minor, currency FROM invoice "
        + "WHERE tenant_id = ? AND id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, authenticatedTenantId);
    statement.setLong(2, invoiceId);
    try (ResultSet rows = statement.executeQuery()) {
        // Map only the fields permitted to be returned for the current operation.
    }
}
```

The snippet assumes identity and action authorization checks have already been performed. A scoped query supports data separation but does not automatically decide all business permissions. [OWASP SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) describes parameterized queries and allowlisting for controllable query structure parts.

**Verification:** Data containing special syntax is still treated strictly as data; structural options outside the allowed set are rejected. Review ORM raw queries, dynamic sorting, and process invocation tools, not just direct JDBC calls.

### SCS-OUT-001 — Protect data in the right output context

**MUST:** Data output to a browser or interpreting environment must use safe APIs/sinks and context-appropriate encoding. Encoding for HTML text is not automatically safe for JavaScript, URLs, or CSS. Do not disable framework escaping merely because data passed input validation.

When business requirements allow rich HTML, use a sanitization mechanism with a managed policy and library rather than escaping and manually restoring certain tags. A string considered safe in one context must not be carried into another context without re-evaluation. [OWASP XSS Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) distinguishes context-aware encoding, HTML sanitization, and safe sinks.

**Verification:** Test data in the exact place it is rendered, including stored-and-reloaded data. Confirm unauthorized content does not execute and legitimate rendering still works; do not merely check that the response contains escaped characters anywhere.

### SCS-SEC-001 — Use approved secret management and cryptography mechanisms

**MUST:** Do not hardcode real credentials into source code, fixtures, or logs. Use provisioning channels scoped by identity and environment; code must not fall back to default credentials when provisioning fails. Code requiring cryptography must use project-approved APIs/libraries and configurations, and must not invent custom algorithms or security token schemes.

The standard should point to versioned technical profiles for password storage, key management, certificate validation, and secure randomness. Do not embed a static list of algorithms in documentation and neglect tracking support, configuration, and key lifecycles. Password hashing, data encryption, and channel authentication serve different purposes and do not replace one another.

**Verification:** Canary secrets do not appear in scoped outputs; missing secrets do not grant access or fall back to defaults. Cryptographic call paths use the right profiles and mandatory verification mechanisms; certificate/key failures are not resolved by disabling checks in code.

### SCS-ERR-001 — Errors and logs preserve confidentiality, traceability, and safe state

**MUST:** Error responses must not return stack traces, credentials, sensitive queries, or unauthorized data. Logs record investigative details using error codes, policy-compliant actor/resource identifiers, and correlation IDs, while excluding secret data, bounding lengths, and handling control characters.

Do not use a broad catch block to swallow authorization check errors and continue business processing. If auditing is a mandatory precondition for an action, specify halting or using a fallback channel when auditing fails; do not implicitly choose based on developer convenience. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) is a reference on event contents, sensitive data exclusion, and log protection.

**Verification:** Exercise error paths with canary secrets and inputs containing newlines. Responses/logs must not leak values or forge events; a rejected action must not continue creating side effects.

### SCS-IO-001 — Constrain file, parser, and outbound connection capabilities

**MUST:** APIs accepting paths, URLs, archives, or data that can steer parsing must enforce explicit capability and resource policies. Do not allow arbitrary input to select files outside permitted areas, call unauthorized network destinations, or instruct a parser to instantiate object types or escalate privileges outside the contract.

The standard must state upload file limits, content types, post-decompression size, nesting depth, and external resource resolution capabilities as needed. Do not trust file extensions, client-declared content types, or the fact that data is already stored in the database. Parsers and deserializers must be configured strictly for the formats, data types, and features actually needed.

For files, string-based path canonicalization alone may miss symlinks or time-of-check/time-of-use changes; use platform-appropriate access-time binding mechanisms. For URLs, checking a hostname string is insufficient if the actual connection can redirect or resolve elsewhere; use policy-enforcing components at the actual boundary.

**Verification:** Test out-of-bounds paths, oversized archives, deeply nested payloads, external resource references, and prohibited network destinations in a sandbox. Confirm no out-of-contract read/write/transmit occurs, not merely that a final error message is returned.

### SCS-STATE-001 — Preserve invariants under concurrency, failure, and retry

**MUST:** Security/business conditions tied to state changes must be enforced at the point of update, even with concurrent requests or workers. If atomicity is needed in the database, use appropriate transactions, constraints, or conditional updates; do not assume a prior read-then-check prevents interleaved modifications.

Retryable operations require a clear idempotency contract and validity scope. An idempotency key does not replace authentication/authorization; the same key from a different actor must not share sensitive results. For effects outside a transaction, such as partner calls, provide appropriate state tracking, partial-failure handling, and recovery orchestration.

Resources must have purpose-built limits: timeouts, retry counts, concurrency, size, and lifecycle. Close resources upon completion using language/framework mechanisms; do not create infinite retry loops or return success when a mandatory protection step has not completed.

**Verification:** Two concurrent operations do not violate protected invariants; mid-flight failures and retries do not create duplicate out-of-contract effects. Observe persisted state and test external targets rather than merely counting how many times a function was called.

### SCS-CONF-001 — Configuration and dependencies do not weaken protection

**MUST:** Default configurations, feature flags, dependencies, and security APIs must be managed per project profile. Code must not automatically enable debug mode, skip authorization checks, or disable connection verification when configuration is missing or invalid. Clearly distinguish test-only settings and how they are prevented from taking effect in production.

Recommended internal libraries, plugins, and wrappers must have an owner and an update lifecycle. "Used a shared helper" does not prove the helper is always correct or needs no patching. If a security behavior depends on framework configuration, that configuration must be verified alongside the code.

**Verification:** Test missing required configuration, wrong profiles, and sensitive feature flags. The system behaves by denying or disabling the feature per contract rather than silently degrading protection. Bypassed framework paths or non-compliant dependencies produce clear control failures.

### SCS-VERIFY-001 — Every mandatory rule has an appropriate verification method

**MUST:** A MUST rule requires at least one reliable verification method with a declared scope. SAST, reviews, integration tests, adversarial tests, or configuration checks may be combined; not every rule has to be solved by a single regex or a single unit test.

A scanner might detect string-concatenated SQL but typically does not understand full business permissions per tenant. A test mocking policy to always return allow likewise does not prove the real policy is enforced. A "no findings" result is only meaningful alongside the ruleset version, analysis scope, tool errors, and suppressions.

**Verification:** Evidence is bound to the revision, applied rules, tested cases, and results. A failed or unrun tool must not be reported as "passed verification." For release-blocking rules, missing evidence must follow the defined rejection/exception policy.

### SCS-GOV-001 — Maintain owner, versioning, and expiring exceptions

**MUST:** The standard is version-managed, with an owner for updates and a process for adoption when languages, frameworks, or threat models change. Modified rules must maintain traceability from historical evidence to the version that applied at the time.

Exceptions record rule ID, component/path, justification, risk, compensating controls, accepting owner, and review/expiration date. Tool suppressions must map to an approved exception or scoped false-positive decision; an `ignore security` comment is not self-approval.

Legacy and generated code still require risk evaluation. A scoped roadmap with deadlines, safe templates, or boundary controls can be established; do not exclude an entire repository or directory from checks just to hit metrics. When an exception expires, handle it per policy instead of keeping a PASS indefinitely.

**Verification:** Changes to the standard have reviews, source references, and migration plans. Exceptions affect only the approved rule/location; new violations outside that scope are still detected and handled.

## 6. End-to-end example: multi-tenant invoice read API

### 6.1. Translating requirements into invariants in the processing flow

Product requirement:

> A user may only read invoices within their authorized tenant scope and granted permissions. Unauthorized requests must not return invoice content or alter business state.

Conceptual flow:

```text
readInvoice(request):
    subject = requireVerifiedIdentity(request)
    invoiceId = parseAndValidateInvoiceId(request.path.id)
    action = "invoice:read"

    require authorizeAction(subject, action)
    invoice = repository.findWithinAuthorizedScope(
        id = invoiceId,
        tenant = subject.effectiveTenant,
        additionalScope = policyScopeFor(subject, action)
    )

    require invoice exists and policy permits this object
    response = mapOnlyPermittedFields(invoice, subject)
    recordSecurityEventIfRequiredWithoutSensitiveValues()
    return serializeUsingSafeResponseMechanism(response)
```

This is pseudocode illustrating responsibilities, not an implementation to copy directly. `effectiveTenant` must come from a verified context or an authorized tenant-selection flow, not an arbitrary request body. The `additionalScope` condition depends on policy: some systems let readers view the entire tenant, while others restrict access to a specific set of relationships or resources.

A query with `tenant_id` does not guarantee that every field on the invoice is permitted to be returned. A DTO/mapping is required for response data; do not serialize an entire entity containing internal information and rely on the UI to hide fields.

### 6.2. Variants that must be covered

The rule must extend to list endpoints, exports, invoice file downloads, and report-generation workers. If an export endpoint takes a list of IDs and calls an unscoped repository, a secure detail API still fails to satisfy the overall requirement.

With caching, keys and access checks must preserve the exact data scope. Caching an entire entity by invoice ID and returning it to another caller without checking current permissions can break the invariant. A prior request's authorization check must not be treated as permanent permission for cached data.

A valuable test uses two tenants, identities with and without read permission, and an invoice containing non-exportable fields. Results must observe the response, logs, and related state; mocking a repository to always return the right tenant will not detect an implementation that forgot to scope the query.

## 7. Embedding the standard into the development lifecycle

| Phase | How the standard is used | Appropriate evidence |
| --- | --- | --- |
| Specification | Select assets, risks, requirements, and applicable rules | Requirements list and acceptance criteria |
| Design | Choose enforcement points, identity source, libraries, and failure behavior | Boundary diagrams, API contracts, architectural decisions |
| Implementation | Use selected safe APIs, templates, and wrappers | Code/configuration with relevant standard version |
| Review | Inspect data flows, permissions, and errors against rules | Comments tagged with rule IDs and resolution decisions |
| CI | Run automated checks with clear scope | Results bound to revision, ruleset, and tool status |
| Testing | Test positive/negative behavior and less-used paths | Cross-permission, boundary input, failure, concurrency, and state checks |
| Release | Reconcile evidence, findings, and active exceptions | Release decision per policy |
| Operations | Use incidents and platform changes to update the standard | Root-cause fixes, regression rules/tests, and migration plans |

There is no need to create a performative automated check for every single rule. If a rule is only verifiable via review and integration tests, state that explicitly. One control can serve multiple rules, but evidence must be sufficient for each objective rather than simply citing "green CI."

### 7.1. Security Definition of Done

A change can be considered complete regarding secure coding requirements when:

- The rules applicable to the change scope have been identified.
- Security enforcement points and error branches have been reviewed.
- Meaningful tests exist for new or impacted behaviors and risks.
- Mandatory checks ran on the exact revision without unexplained errors or skips.
- Remaining findings are resolved or have valid policy-compliant exceptions.
- Necessary configuration, logging, and recovery details are updated alongside the change.

Do not treat test count or line-coverage percentage as an adequate proxy for security. A function with high line coverage may still never have been tested with the wrong actor, a different tenant, or concurrency.

## 8. Sample traceability matrix

| Rule | Primary risk | Enforcement point | Acceptance evidence |
| --- | --- | --- | --- |
| SCS-IN-001 | R-01 | Parser, DTO/schema, business validation | Invalid and out-of-bounds input handled before side effects |
| SCS-ID-001 | R-02 | Authenticator, trusted context, worker contract | Spoofed/missing identity is not trusted on any relevant path |
| SCS-AUTHZ-001 | R-02 | Policy and resource access | Authorized, insufficient-permission, cross-tenant, and alternate-path cases |
| SCS-INJ-001 | R-03 | Query/process/template APIs | Data never becomes commands; structural parts use allowlists |
| SCS-OUT-001 | R-03 | Serializer, template, output DOM/sink | Data does not produce unauthorized executable content in target context |
| SCS-SEC-001 | R-04, R-07 | Secret provider, crypto APIs, channel config | No secret leakage, no fallback, approved profiles used |
| SCS-ERR-001 | R-04, R-06 | Exception mapping, audit/logging | No detail leakage, operations do not continue when controls fail |
| SCS-IO-001 | R-05 | File APIs, parsers, outbound transport | No file/network scope escape; parse/resource limits enforced |
| SCS-STATE-001 | R-01, R-06 | Transactions, constraints, retry and resource lifecycle | Invariants hold under concurrency, failure, and retry |
| SCS-CONF-001 | R-07 | Configuration, wrappers, framework/dependency policy | Missing/wrong profile does not silently degrade protection |
| SCS-VERIFY-001 | R-07 | Review, tools, testing, and release gate | Scoped evidence on exact revision; tool errors distinguished from PASS |
| SCS-GOV-001 | R-07 | Standard governance, exceptions, suppressions | Ownership, versioning, scope, and expiration enforced |

The rule owner is not necessarily the sole implementer of the control. Application teams may control code while needing platform teams to provide secret stores, network policies, or audit permissions. A practical matrix must clarify shared responsibilities rather than dumping every risk onto an endpoint developer.

## 9. Standard acceptance test suite

The cases below verify the applicability and enforcement of the standard in the illustrative project. They must be concretized into tests at the right layers, inside controlled environments, using canary data/credentials. Do not claim a single test case covers every exploit variant of an entire vulnerability class.

| ID | Setup | Pass condition |
| --- | --- | --- |
| T-01 | New rule missing scope or verification method | Must not be published as a ready-to-enforce MUST without addressing the gap |
| T-02 | Wrong-type, missing/null, extra-field, and out-of-bounds input | Result follows contract with no unauthorized side effects |
| T-03 | Self-declared actor/role/tenant in request or message | Does not override verified effective identity and permissions |
| T-04 | Read/write by under-privileged actor or different tenant | No unauthorized data returned or action executed |
| T-05 | Access via list, export, attachment, or worker instead of detail endpoint | Permission invariant still holds on each in-scope path |
| T-06 | Values with SQL/command syntax and unlisted structural options | Values remain data only; unauthorized structural choices are rejected |
| T-07 | Untrusted data rendered in supported output contexts | No unauthorized execution; legitimate rendering is unbroken |
| T-08 | Missing secret or invalid channel/key verification profile | No default fallback or automatic disabling of mandatory checks |
| T-09 | Exception containing canary credential and input with newlines | Response/logs neither leak values nor forge log events |
| T-10 | Out-of-bounds path, archive/parser, or URL in sandbox | No out-of-contract access or resource consumption |
| T-11 | Two concurrent operations and retry after mid-flight error | Invariants hold with no duplicate out-of-contract effects |
| T-12 | Missing config, sensitive feature flag, or bypassed helper | Proper denial/limit behavior; no silent security downgrade |
| T-13 | Scanner did not run, errored, or used an out-of-scope ruleset | Not counted as passing verification evidence for mandatory release |
| T-14 | Valid suppression for one location and new violation elsewhere | Exception does not bleed into unapproved scope |
| T-15 | Expired exception or updated standard version | Action taken per policy; PASS is not kept indefinitely |
| T-16 | Security fix deployed to production with a rollback plan | Revision-accurate evidence with regression tests; rollback does not reintroduce known vulnerable paths outside risk decisions |

Reports must record the standard version, applied rules, source/config revision, environment, assumptions, results, and limitations. "No errors found" does not mean every rule was tested; a non-applicable rule must have a justification, not an unexplained N/A label.

## 10. Adopting in new and existing codebases

For new codebases, embed secure profiles into templates, shared libraries, and CI from the start. Developers should have small examples for common paths such as queries, identity context, response DTOs, and exception mapping. Examples need owners and tests; copying from an old example does not prove it remains suitable.

For existing codebases, define scope and risks before setting deadlines. Public paths, administrative privileges, sensitive data, and actively modified areas can be prioritized while tracking unresolved areas as owned backlog/exceptions. Do not use baseline findings to treat all legacy violations as safe.

Useful metrics include rules with in-scope evidence, overdue exceptions, remediation time against policy, and recurring defects with the same root cause. Page count of the standard, number of enabled scanner rules, or zero warnings alone are insufficient to conclude a product is secure.

When an incident occurs, fix the broken path, similar variants, and the reason the rule was not applied. If a shared helper or framework configuration is wrong, fixing only one endpoint may leave many paths with the same vulnerability.

## 11. Applied scenario: "sufficiently validated" yet still leaking data

A team has a rule "every ID must be a positive integer," uses prepared statements, and has unit tests for an invoice read API. The endpoint takes the tenant from the client-sent request body and queries by that tenant. The scanner detects no injection and single-tenant tests all pass.

Valid input and parameterized queries do not satisfy authorization requirements. The risk lies in the source of the effective tenant and resource scope. SCS-ID-001 requires using a trusted context; SCS-AUTHZ-001 requires object-level permission checks; SCS-VERIFY-001 requires evidence capable of detecting authorization failures.

The fix must redefine the context source, action policy, and scoped query. Tests use two tenants, an under-privileged actor, and related list/export paths. Results must prove no data leaks in responses, caches, or logs, rather than just adding an annotation while keeping the old tests.

If unauthorized data access is discovered to have already occurred, fixing the code does not replace investigation and incident response. During recovery or rollback, avoid redeploying a version with a known vulnerable path without an explicit decision and appropriate compensating controls.

## 12. Self-check questions

1. Turn "validate all input" into a rule card for an invoice creation API with specific fields, limits, and pass/fail criteria.
2. A query helper always uses prepared statements. What does it prove, and what evidence is still missing to protect against cross-tenant access?
3. A scanner finds no issues in a queue worker. What assumptions must be checked before concluding SCS-ID-001 and SCS-AUTHZ-001 are met?
4. How should a "do not log sensitive data" rule be expanded with scope, data types, and error-path testing?
5. An exception disables a rule for an entire directory due to one false positive. Rewrite its scope, owner, justification, and expiration so new violations are still caught.
6. Two requests both pass authorization checks before a resource changes state. What requirement must be applied at the update point to preserve invariants under concurrency?

Each answer should connect **risk → security requirement → coding rule → enforcement point → test evidence → exception and recovery**. This is the foundation for making a security coding standard a verifiable part of the development lifecycle.
