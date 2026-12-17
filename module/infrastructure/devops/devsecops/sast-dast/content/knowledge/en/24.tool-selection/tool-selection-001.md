# Building Criteria for Language, Framework, and Application Type Support

A tool labeled “supports Java” does not necessarily analyze a **Spring Boot** service accurately when it uses custom security filters, JPA repositories, and internal wrapper classes. Similarly, a DAST tool can send HTTP requests to an API written in any language, yet still fail to test that API if it cannot log in, cannot reproduce workflows, or cannot discover routes that only appear after JavaScript executes.

Therefore, selecting a security tool should not start with the question **“are the Java, Kotlin, TypeScript, or Spring logos in the feature matrix?”**. A more practical question is:

> **In our deployed version and configuration, can the tool parse the code accurately, understand the data sources and dangerous sinks, reach the right application states, produce verifiable evidence, and operate within CI/CD?**

This lesson belongs to the **Tool Selection** chapter of the **DEVSECOPS_SAST_DAST** module. Its scope is designing selection criteria that combine **SAST (Semgrep, CodeQL)** and **DAST (OWASP ZAP)** to detect vulnerabilities in source code and running applications, read and verify results, handle false positives, and integrate appropriate checks into the development workflow.

**After this lesson, learners can:**

- Build a **technology inventory** as a basis for evaluation, rather than just listing language names.
- Distinguish **syntax support**, **rule support**, **dataflow support**, **framework modeling**, and **build/extraction support** in SAST.
- Define **endpoint discovery, authentication, business state, API types, and browser rendering** capabilities for DAST.
- Design **mandatory conditions (knockout criteria)** and a **weighted scoring matrix** per service.
- Organize a **proof of capability (PoC)** on synthetic code and data with true-positive, safe, and unreachable cases.
- Measure **coverage, false positives, false negatives, turnaround time, reproducibility, and operational cost** instead of measuring only alert counts.
- Propose a complementary configuration using **Semgrep + CodeQL + ZAP**, without treating any single tool as a complete replacement for the others.
- Tie selection decisions to **quality gates, ownership, test schedules, exceptions, and periodic review cycles**.

> **Usage boundaries:** Test only on authorized repositories, applications, and environments. For DAST examples, use isolated staging, least-privilege accounts, and synthetic data; never run active scans against production or third-party APIs. Tool capabilities, versions, add-ons, engines, licenses, and pricing can change; **all support criteria must be verified on the exact version intended for deployment**, not inferred from a product name.

## 1. Why “the tool supports language X” is not enough

The same language can be handled by a tool at very different levels.

| Level | Question to verify | Example with a Java application |
|---|---|---|
| **L0 — File recognition** | Does it recognize the file extension and syntax? | Recognizes `.java` files |
| **L1 — Parsing** | Does it parse the exact language/version/features? | Understands records, annotations, and switch expressions as appropriate |
| **L2 — Rule execution** | Does it have rules for the target vulnerability class? | Detects raw SQL concatenation |
| **L3 — Local dataflow** | Does it connect input to a sink within a single function/file? | Controller passes a variable into an SQL builder |
| **L4 — Cross-function/framework modeling** | Does it understand method calls, wrappers, and framework sources/sinks? | `@RequestParam` → service → repository → raw query |
| **L5 — Runtime verification** | Can evidence on the running application confirm it? | The API in staging is actually reachable and vulnerable |

**L0–L4** are primarily SAST concerns; **L5** requires verification by running the program or using DAST. A tool reaching L1 does not mean it reaches L4. A rule match at L2 also does not prove an exploitable path exists at runtime.

### A concrete example

Suppose the application uses:

```java
@GetMapping("/orders/search")
List<OrderView> search(@RequestParam String q) {
    return searchFacade.find(q);
}
```

```java
class SearchFacade {
    private final LegacyQueryService legacy;

    List<OrderView> find(String q) {
        return legacy.findByName(q);
    }
}
```

```java
class LegacyQueryService {
    List<OrderView> findByName(String value) {
        String sql = "SELECT * FROM orders WHERE name = '" + value + "'";
        return runRawQuery(sql);
    }
}
```

A simple pattern rule may see the SQL concatenation in `LegacyQueryService` without knowing whether the data originates from HTTP. Interprocedural analysis with proper modeling can trace `@RequestParam` across multiple layers to the sink. DAST can test the endpoint's behavior when running with fixtures; however, whether it detects the flaw also depends on auth, state, response handling, and safe check policies.

**Conclusion:** “Supported” must mean **capability measured on the team's own code paths and request journeys**, not a checkmark in a brochure.

## 2. Start from security needs and asset types

Do not select tools before defining **why scanning is needed**. A system consisting only of batch jobs with no public web surface differs from a multi-role SPA + REST API application.

### Scoping questions

1. What data does the system process: public content, PII, contracts, transactions, financial data, or sessions?
2. Where are assets exposed: Internet, internal, partner, private network only, or inside container runtime?
3. What are the primary and secondary languages and frameworks? Are there mixed-language modules?
4. What security features are critical: authentication, object authorization, file upload, export, search, session management, webhooks?
5. How is the app built/packaged: Maven/Gradle, npm/pnpm, Docker, native image, serverless?
6. Are there API contracts (OpenAPI/GraphQL schema), browser journeys, or inventories of roles/tenants?
7. Does the team need to gate new bugs at PR time, review backlog debt on a schedule, or both?
8. Are there isolated staging, synthetic data, and sufficient test accounts for DAST testing?
9. What are the rules on source data, sending code to external services, retention, and artifact access?
10. Who owns triaging findings into the backlog, verifying false positives, and fixing regressions?

### Distinguish scanner scope from risk scope

**SAST** observes source code, data paths, and patterns recognized by rules/models; it does not prove that all functionality executes at runtime.

**DAST** observes the reachable HTTP/browser/API surface; it cannot see unexecuted code paths and may not understand tenant authorization logic.

**SCA** primarily tracks dependencies/versions and issues in third-party components; **secret scanning**, **IaC/container scanning**, and **runtime monitoring** are complementary controls. They may live inside an integrated product, but **all results should not be lumped together as SAST/DAST**, because their mechanisms and coverage denominators differ.

## 3. Build a stack inventory at the right granularity

An inventory reading “Java, JavaScript, PostgreSQL” is insufficient for testing sources and sinks. Record **service, module, actual language, framework, build, output surface, and environment**.

| Attribute | Hypothetical example | Impact on selection |
|---|---|---|
| Service | `orders-api` | Ownership and scanning policy |
| Backend | Java 21, Spring Boot, Spring MVC | Sources `@RequestParam`, `@RequestBody`; framework model |
| Persistence | Spring Data JPA, JdbcTemplate, native SQL | Injection sinks and query APIs |
| Security | Spring Security, custom `@PreAuthorize` wrapper | AuthZ model and manual checks |
| Frontend | TypeScript, React, Vite | DOM sinks, JSX escaping, client-side routing |
| API | REST/OpenAPI, one GraphQL endpoint | Operation import, introspection/schema, variables |
| Async | Kafka consumer for synthetic payment events | Non-HTTP SAST source; pure web DAST cannot observe directly |
| Data | PostgreSQL, Redis | SQL/query builders, cache behavior |
| CI | GitHub Actions, multi-module Gradle, pnpm | CodeQL build/extraction, scan duration |
| Runtime | Containers on Kubernetes | Auth, routing, proxy, network scope |
| Test | Isolated staging, buyer-A/buyer-B fixtures | DAST auth/authorization testability |
| Release | PR and weekly scheduled scan | Fast gate, full baseline, reporting |

**This is an illustrative example system, not a configuration read from the current project.** In actual implementation, record only confirmed versions and **do not infer tool compatibility** merely from seeing a framework name.

### Places easily missed in the inventory

- Kotlin alongside Java modules; JSP/Thymeleaf and TypeScript in a monorepo.
- SQL generated in stored procedures, XML mappings, raw query builders, or templates.
- Code generated by annotation processors, OpenAPI codegen, or frameworks.
- Submodules/subrepos, shared libraries, and vendor code.
- Native code, JNI, WASM, and runtime scripting.
- Custom security annotations, filters, interceptors, and framework adapters.
- Jobs that do not receive HTTP requests but process data from queues or event buses.
- Legacy applications using server-side rendering, modern SPAs, embedded webviews, or edge/proxy workers.

**Key takeaway:** The scanner must analyze **where bugs actually exist**; an unindexed module must not be counted as “scanned” merely because it shares a repository with another module.

## 4. SAST criterion 1: language, version, and syntax

Evaluate at the level of **language + version + features used**, not just the language name.

### Technical checklist

- Does the tool recognize file extensions and the correct source roots?
- Does it parse the syntax of the language version currently in use?
- Does it handle decorators/annotations, generics, records, async/await, lambdas, and macros if present?
- Does it understand code using standard and common third-party libraries?
- Does it exclude generated sources or test fixtures in a reviewed manner?
- When the parser fails, does the tool report clearly and mark the gate **SCAN_INCOMPLETE**, or silently skip?
- Can it scan code that does not build; are the results reliable for this project?
- Does it have models for both client and server code in the same language?
- Does it distinguish configuration languages like YAML/Terraform from application code?

### Examples of stack-specific checkpoints

| Stack | What must be tested in PoC | Why |
|---|---|---|
| Java/Spring | Annotations, records, generics, method references | Request-receiving sources/models and callflows |
| Kotlin/Spring | Kotlin-specific syntax, nullability, suspend functions if used | A tool supporting Java does not automatically cover Kotlin |
| TypeScript/React | TSX/JSX, hooks, client routing, DOM sinks | Syntax and render locations differ from plain JS |
| Python/FastAPI | Decorators, dependency injection, Pydantic models | Input may arrive via dependency wrappers |
| C#/.NET | ASP.NET controllers/minimal APIs, EF/raw SQL | Framework modeling differs from Java |
| Go | HTTP handlers, router packages, database/sql, templates | Idiomatic sources/sinks |
| PHP/Laravel | Request validation, Blade escaping, raw output | Template semantics and sanitizers |
| JavaScript/Node | Express/Nest/Fastify handlers, ODM/query wrappers | Taint/models vary by framework |
| Rust/C++ | Build/macros, unsafe blocks, native interfaces | Source scanner and query coverage may differ |

**Do not infer from this table that Semgrep or CodeQL fully supports every row.** Each cell is a **point to verify against the actual engine/query packs and version**, which may have partial support, limitations, or require complementary tools.

### Knockout criteria

If a **mandatory** language/module cannot be parsed by a candidate or has no engine support for the intended version, that may be a **knockout** for the candidate as the **primary SAST**. However, that tool may still be useful as a complementary layer for other languages; there is no need to discard all of its value.

## 5. SAST criterion 2: build, extraction, and monorepo support

A language recognized by a parser does not mean **the codebase has been analyzed with sufficient dependency/context**.

### Buildless vs. build-dependent cases

- Some pattern analyses can run directly on source without a build; they are fast and easy to use on PRs, though they may lack type/binding/callgraph context.
- Some analyses require **database extraction**, compilation/build, or automatic build mechanisms depending on language and engine; they can offer deeper dataflow but consume more resources and risk missing modules if the build fails.
- There is no universal rule that “SAST requiring a build is always more accurate.” Detectors and models determine which bugs are caught; a good pattern can spot dangerous API usage faster than dataflow analysis lacking a model.

### Build/extraction checklist

| Scenario | Required test | Failure outcome |
|---|---|---|
| Multi-module Gradle/Maven | Extracts all controllers, services, libraries | Missing module → `SCAN_INCOMPLETE` |
| Repository with Java and Kotlin | Both languages processed within declared scope | Java coverage must not count for Kotlin |
| Frontend Node.js/TypeScript | Lockfile, generated types, proper TS config | Parse/type/model gaps |
| Build needing private registry | Minimum-scope secret, restricted network | Do not skip modules due to missing dependencies |
| Conditional compilation / profiles | Build mode reflects actual artifact | Queries run on unused code branches |
| Submodules/monorepo | Clear inventory and shard coverage | Failed shard must not count as full PASS |
| Generated source | Justified include/exclude decision | Dropping sources/sinks inside generated integration |
| Custom framework wrappers | Are models or extensible rules available? | False negatives across wrappers |

### Questions for the trial process

A candidate might produce a report in 8 minutes, but if it only scans **2 out of 7 modules**, that speed is meaningless. The PoC report must include **required modules, scanned modules, parse errors, build diagnostics, and query/rule health**.

For CodeQL, verify the database creation and build/extraction mechanism by **language, build mode, and version**. For Semgrep, verify **engine, rules/config, syntax support, and the data scope analyzed by the rules**. Never infer from exit code 0 that the entire repository was understood.

## 6. SAST criterion 3: framework, ORM, template, and library understanding

Applications rarely pass request input directly to a sink on a single line of code. Data typically flows through frameworks, services, and wrapper layers.

### Map of source → propagation → sink → sanitizer

```mermaid
flowchart LR
    A["Spring controller / GraphQL resolver / queue consumer"] --> B["DTO, binder, mapper"]
    B --> C["Service & custom wrapper"]
    C --> D{"Sensitive sink"}
    D -->|SQL| E["Raw query / prepared statement"]
    D -->|HTML| F["Template raw output / escaped text"]
    D -->|Network| G["HTTP client, SSRF-sensitive URL"]
    D -->|File| H["File path / storage API"]
    D -->|Log| I["Credential logging"]
    C --> J["Authorization guard"]
    C --> K["Validation / sanitizer"]
```

**A suitable scanner must know which paths are sources, which are sinks, and which controls are genuinely effective for that bug class.**

### Framework capability matrix

| Component | What needs modeling | PoC case |
|---|---|---|
| Spring MVC/WebFlux | `@RequestParam`, `@RequestBody`, routing/reactive flows | Request input reaching raw SQL |
| Spring Security | Method security, filters, custom access checks | Missing owner/tenant check |
| Spring Data/JPA | ORM parameter binding vs. native raw SQL | Distinguish safe vs. injection |
| Thymeleaf/JSP | Auto-escape vs. raw output | Text comment vs. XSS sink |
| React/Vue/Angular | Text interpolation vs. raw HTML escape hatches | DOM text vs. unsafe HTML |
| Node.js routers | Middleware, validation pipes, route decorators | Header/body/query propagation |
| GraphQL | Variables, resolvers, field-level authorization | Resolver using non-owner ID |
| Message consumer | Kafka/SQS/event schema | Event-derived input to command/query sink |
| File upload | Multipart handlers, storage helpers | Path handling, unsafe filename use |
| Custom validation | Domain-specific wrappers/sanitizers | Does the scanner understand what the function guarantees? |

### Defining verifiable “framework support”

Instead of “supports Spring,” write specific questions:

1. Does the tool recognize `@RequestParam` as untrusted data in relevant rules?
2. Does the tool connect the source through `SearchFacade` to `LegacyQueryService`?
3. Does the tool distinguish `JdbcTemplate` with bind parameters from raw query concatenation?
4. Does the tool recognize template output APIs and context-specific escaping?
5. Can the tool's model be extended for `CustomTenantGuard` and `SafeSqlBuilder`?
6. Does the tool report source/sink/step evidence that helps developers verify?
7. If a wrapper lives in an internal package, does the tool miss it?
8. Does changing code to a safe API make the alert disappear **without losing coverage**?

**Framework support is not binary.** A tool may handle routing but not custom authorization; it may recognize SQL sinks while lacking models for internal libraries. Record each capability by **certainty and coverage**.

## 7. SAST criterion 4: extensible security models

No team can rely solely on default rules to cover all domain-specific rules. A multi-tenant application must distinguish an `ownerId` taken from the security context from an `ownerId` sent by the client; an internal framework may have helpers wrapping raw SQL or serializers.

### Extensibility capabilities to test

- Write simple rules/patterns to forbid APIs used in the wrong context.
- Write rules with dataflow/taint if the engine supports it for the target language.
- Declare **custom sources, sinks, propagators, and sanitizers** per the tool's model.
- Write `ruleid` and `ok` fixtures, running rule tests without needing a live service.
- Version rule packs, code-review rules, and control updates.
- Support **narrow, justified** suppression mechanisms rather than disabling entire rule categories.
- Measure false positives/false negatives when modifying models.
- Track custom rule compatibility across engine versions.
- Explain output to reviewers with source/sink, file/line, and conditions.

### Framework decision example

Suppose a team has a helper `requireOrderOwner(actor, order)` that actually checks owner and tenant. If a detector treats this helper as a complete sanitizer/guard for all cases, yet one overload skips the tenant check, the system can produce a **dangerous false negative**. Modeling a helper as “safe” must rely on **contracts and tests**, not just the function name.

### Do not automatically treat generic sanitizers as a cure-all

A `sanitize(String)` function may HTML-escape text yet **not** prevent SQL injection or SSRF, nor replace authorization. Sanitizer models must match the **specific vulnerability class and output context**. Declaring all data passing through such a function as trusted causes the tool to miss remaining vulnerabilities.

## 8. DAST criterion 1: application type and HTTP surface

DAST views the application through protocols and runtime behavior. **The backend language usually does not determine whether DAST can send a request**, but the application architecture determines whether the scanner can reach the right routes/states and understand responses.

| Application type | Surface characteristics | What must be tested |
|---|---|---|
| SSR web | Server-rendered HTML, forms, redirects | Auth, CSRF, form state, response templates |
| SPA | JS client routing, lazy load, XHR/fetch | Browser-based discovery, DOM, API calls |
| REST API | JSON operations, OpenAPI contract | Spec import, auth headers, bodies, negative tests |
| GraphQL | Shared endpoint, operations/variables/fields | Schema coverage, resolvers, role/field rights |
| WebSocket/realtime | Upgrade, frames, long-lived sessions | Tool/plugin support for real frames; manual/integration fallback |
| gRPC/HTTP2 | Protobuf methods, streams, metadata | Suitable plugin/proxy/test harness or another tool needed |
| Serverless/edge | Triggers, cold starts, ephemeral deployments | Actual routes, IAM, gateway config, state |
| Microservices | Multiple origins/API gateways/service meshes | Permissions, routing, correlation, per-service segmentation |
| Mobile native app | Binary/client logic + backend API | Web DAST tests the HTTP backend; does not replace mobile binary analysis |
| Desktop/batch/queue | Not necessarily an HTTP interface | SAST, integration tests, or protocol-specific tools; ZAP may not fit |

**An HTTP DAST tool does not become a native mobile code analyzer just because the mobile app calls a REST API.** It can test authorized backend endpoints, while client binaries and local secure storage require different methods.

### Evidence of “SPA support”

Opening `/` is not enough. Verify:

- After login, are client-side routes discovered?
- Are API calls triggered by clicking tabs/modals and lazy loading observed?
- Does it reach routes visible only to specific roles?
- Does it accurately detect DOM sinks after rendering, not just empty HTML responses?
- Does it avoid infinite URL loops from calendars/search/filters or infinite scroll?
- Does it stop before out-of-scope origins, logout links, or destructive forms?

## 9. DAST criterion 2: API contracts and message formats

A tool may import an OpenAPI spec and still fail to build valid requests because the API requires prior state or conditional schemas.

### Testing REST/OpenAPI

- Import and reconcile `paths`, methods, parameters, and request bodies.
- Does it understand required fields, enums, content types, examples, and security schemes?
- Can it call `POST`/`PATCH` on fixtures without unintended side effects?
- Does it recognize expected statuses and parse error responses?
- Does it distinguish `401` from expired sessions vs. `403` from denied permissions?
- Does it trace route templates instead of raw dynamic IDs?
- Does it handle pagination, cursors, and rate limits?
- Does it record coverage by **operation method + path template**, not just URL count?
- Can it test legacy/v2 API versions if still exposed?

### GraphQL

A single GraphQL endpoint `POST /graphql` can contain many queries/mutations, each with field-specific authorization policies. Counting it as one URL is wrong.

Verify:

- Which query/mutation operations are actually invoked?
- Are variables and nested input objects constructed validly?
- Do resolvers enforce **field-level and object-level access**?
- Are anonymous/buyer/admin actors and cross-owner objects tested?
- Does it avoid executing mutations with real side effects?
- When introspection is disabled, is a suitable schema/test plan available?

**Having GraphQL support in a ZAP version or add-on does not guarantee resolver, authorization, or workflow coverage.** Check the specific authorized version/extension and complement it with API tests for business logic.

### WebSocket/gRPC and other protocols

Depending on the tool and plugins, partial traffic proxying or observation may work, but protocol-specific checks, streaming state, binary frames, and auth renewals may require a dedicated test harness. On the scorecard, if an important protocol criterion **has not been proven**, record `NOT_VERIFIED` or `UNSUPPORTED`; do not extrapolate from HTTP support.

## 10. DAST criterion 3: authentication, authorization, and sessions

A scanner that only reaches the public landing page can produce a “0 issues” report even if APIs behind login are riddled with flaws. Therefore, **authentication health** is a mandatory requirement, not an optional feature.

### Questions to answer

1. Can **test identities** with appropriate permissions be provisioned/injected?
2. Can the tool execute authorized login flows, OAuth/OIDC callbacks, or session initialization?
3. Does it keep `Cookie`/tokens properly scoped without writing secrets into broad-access artifacts?
4. Does it refresh sessions before expiry and recognize when it has been logged out?
5. Does it test multiple roles/accounts **independently**, avoiding session mixing?
6. Can it create a fixture object as user A and access it as user B to check BOLA?
7. Does it test CSRF per flow and token without disabling protections?
8. Does it avoid locking accounts due to repeated failed logins?
9. Does it detect when a scan receives only `401`, `403`, login redirects, or error pages?
10. Does it record **role × operation × state coverage** to highlight untested areas?

### Minimum authorization matrix

| Actor | `GET /orders/{id}` of A | `POST /orders` | `DELETE /orders/{id}` |
|---|---|---|---|
| Anonymous | DENY | DENY | DENY |
| Buyer-A (owner) | ALLOW | ALLOW per contract | Per policy |
| Buyer-B (non-owner) | DENY | ALLOW creating B's | DENY on object A |
| Support role | Per policy and scope | Per policy | Per policy |

This is an **illustrative matrix**, not a universal rule for all applications. What matters is that the tool/test harness can reproduce **the right actor, right object, and right environment** and record expected vs. actual outcomes.

### Do not confuse scan failures with security controls

- If every request returns `401` due to a missing token, that is **`SCAN_INCOMPLETE`**, not secure authorization.
- If the object ID does not exist, `404` does not prove cross-owner access was blocked.
- If the response returns `403` after causing a side effect before rejecting, authorization is still broken.
- If users A and B share the same cookie due to a setup bug, negative tests are unreliable.
- If the scanner runs as admin for convenience, it may miss vulnerabilities affecting regular users.

**Include a valid ALLOW test before DENY** to prove the endpoint, object, and session actually work.

## 11. DAST criterion 4: state, side effects, and operational safety

Deep crawling or active scanning is not always beneficial. An API with `POST /transfer` or `DELETE /account` can cause serious side effects even when requests are only meant for testing.

### Preconditions before enabling active DAST

- **Isolated staging/lab environment** within an approved scope.
- Seeded data consists of synthetic fixtures, with a **reset/rollback** mechanism.
- External integrations such as email, payment, SMS, and webhooks are mocked or disabled.
- Rate limits, concurrency, max requests, time budgets, and a kill switch are in place.
- Allowlists of permitted endpoints and operations to avoid are defined.
- An owner is accountable if the scanner causes errors or load.
- Network/egress controls prevent calling external origins.
- Logs and evidence have sensitive data redacted.
- Post-scan checks verify clean fixtures, no pending background jobs, and unlocked accounts.

### Suggested profiles

| Profile | Objective | Activity | Conditions |
|---|---|---|---|
| PR API smoke | Verify primary endpoints reachable | Safe fixture requests, status checks | Fast, non-active |
| Post-deploy passive | Analyze responses/headers/cookies | Proxy valid traffic and passive rules | Valid auth, scope |
| Scheduled discovery | Increase route/role/state coverage | Browser/API import, bounded crawl | Inventory and request budget |
| Approved active DAST | Detect issues via input variations | Selected active checks | Isolated staging, owner approval, cleanup |
| Manual validation | Verify scanner findings | Controlled test cases, non-destructive | Authorized, results recorded |

**Never treat a mode named “full scan” as proof that all functionality was tested.** Coverage denominators must come from API/router/business inventories, not the URL count discovered by the scanner.

## 12. Positioning Semgrep, CodeQL, and ZAP in their proper roles

The three tools serve complementary goals; detecting the same class of flaw does not make them functional duplicates.

| Evaluation dimension | Semgrep (SAST) | CodeQL (SAST) | OWASP ZAP (DAST) |
|---|---|---|---|
| Target | Source code via rules/engine | Code database/queries/dataflow | Running HTTP application |
| Input | Source files, config/rules | Source, extraction/build/query model | URL/API contract, traffic, browser/session |
| Strengths to test | Custom rules, pattern/taint per engine capability | Code queries and complex source–sink links | Observing HTTP behavior, headers, sessions, routes |
| Build dependency | Many rules can run without a build | Needs database/extraction; build mode varies by language/version | Needs deployed/reachable app |
| Framework knowledge | Depends on rules/engine/models | Depends on queries/libraries/framework models | Depends on runtime, spider/auth/API support |
| False positives | Pattern/taint lacking context | Incorrect dataflow/model or missing runtime context | Reflection/missing headers/response behavior needing verification |
| False negatives | Rule missing sink/wrapper or skipped module | Missing framework model/extraction/query coverage | Unreached routes, broken auth, missing state/role |
| Fast CI | Can use tailored rule profiles | Can run within build/time budgets | Smoke/passive more suitable than uncontrolled active |
| Reporting | JSON/SARIF and metadata depending on invocation | SARIF/dataflow/query results | JSON/HTML/XML/report/session depending on config |
| What must be proven | Rules actually catch target cases | Database/queries analyze sufficient scope | Target, auth, routes, state, and scan policy are right |
| Does not replace | Runtime business behavior | Runtime exploitability and full policies | Unreachable or unexposed source code logic |

**These descriptions are technical classifications**, not fixed feature guarantees for every version. When choosing an edition, engine, add-on, or SaaS integration, check licensing terms, offline/on-prem capabilities, and current limitations in your test environment.

### Why combine them?

- Semgrep quickly flags `innerHTML`/`th:utext`/raw SQL patterns; CodeQL can complement with modeled source-to-sink paths.
- ZAP checks whether the application actually enforces CSP, cookie flags, HTTP headers, routing, and endpoint behavior.
- A SAST finding may be unexploitable due to an unreachable route; a DAST finding can verify behavior without pinpointing the exact file/function to fix.
- Detecting the same flaw is useful **triangulation**, though canonical findings should be deduplicated when sharing the same root cause rather than creating duplicate tickets unnecessarily.

## 13. Setting detection quality targets: both precision and omissions matter

A tool producing 300 alerts is not necessarily better than one producing 40 alerts. Counts vary with rule coverage, default severity, and noise. Results must be measured on a **controlled labeled test set**.

### Result matrix

| | Actually vulnerable in test scope | Not vulnerable in test scope |
|---|---|---|
| Tool reports | **True Positive (TP)** | **False Positive (FP)** |
| Tool does not report | **False Negative (FN)** | **True Negative (TN)** |

Metrics:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

**Do not compute precision/recall arbitrarily** without verified positive and negative sets. For instance, taking only the top-10 plausible findings to compute precision biases the sample; an overly trivial fixture set can also create artificially high recall.

### PoC quality requires all three control groups

1. **Positive controls:** intentional flaws in synthetic code/test apps, proven against an invariant.
2. **Negative controls:** safe code/behavior that looks superficially similar, to measure false positives.
3. **Coverage/failure controls:** unscanned modules or routes, expired sessions, parser errors; these must be reported as coverage gaps rather than TN.

### Example test set

| ID | Case type | Synthetic data | Expected |
|---|---|---|---|
| `SAST-SQL-01` | Positive | Request query → raw SQL concatenation | SAST finds or logs gap |
| `SAST-SQL-02` | Negative | Same input → prepared statement | Does not flag SQLi just for having input |
| `SAST-XSS-01` | Positive | Request → raw HTML output | Detect/review sink |
| `SAST-XSS-02` | Negative | Request → escaped HTML text | No confirmed XSS |
| `SAST-LOG-01` | Positive | Credential header → debug log | Detect/review exposure |
| `SAST-LOG-02` | Negative | Logging metadata without secrets | No unreasonable FP |
| `DAST-AUTHZ-01` | Positive | Buyer B reads A's fixture object | Detects policy-violating ALLOW via test harness |
| `DAST-AUTHZ-02` | Negative | Buyer B gets DENY, A gets ALLOW | Does not flag BOLA |
| `DAST-XSS-01` | Positive | Marker markup creates DOM element against contract | Detects HTML injection context |
| `DAST-XSS-02` | Negative | Marker renders literally as text | Does not confuse reflection with XSS |
| `HEALTH-01` | Failure | ZAP session loses auth | `SCAN_INCOMPLETE` |
| `HEALTH-02` | Failure | CodeQL misses mandatory module | `SCAN_INCOMPLETE` |

**Note:** A marker creating an HTML element in a text-only context proves **HTML injection**, not necessarily JavaScript execution. Confirming XSS requires conclusions within the authorized test scope and observed behavior. Do not use benign markers to claim all forms of script injection were tested.

## 14. Define mandatory criteria before scoring

**Mandatory conditions (knockouts)** differ from “bonus points” criteria. A high total score must not compensate for a tool failing to analyze a core language, or DAST lacking a safe operating environment.

### Knockout criteria group for a primary SAST candidate

| Code | Criterion | Verification method |
|---|---|---|
| `S-KO-01` | Reads all **mandatory languages in assigned scope** or has approved compensating controls | Check parsing, rule execution, module inventory |
| `S-KO-02` | Does not silently report complete when skipping critical modules | Intentionally break fixture build/parse and check health gate |
| `S-KO-03` | Has suitable detectors for at least the core risk classes | Run positive/negative fixtures on real framework |
| `S-KO-04` | Can run with permissions and data flows approved by the organization | Check on-prem/SaaS, source upload, retention, and DPA if applicable |
| `S-KO-05` | Reports include location/rule ID and sufficient triage context | Reviewer can trace source/sink without copying secrets |
| `S-KO-06` | Integrates with actual build/repository/CI | Run on a pinned commit with controlled timeout and exit status |
| `S-KO-07` | Has mechanisms to detect parser/query/scan health errors | Test failure control; never report “0 alerts” when tool fails |

A candidate failing `S-KO-01` for Kotlin can still serve as a complementary SAST layer for Java if **another solution already covers Kotlin**. When selecting a **tool bundle**, evaluate knockouts at the **overall control system level**, rather than forcing every single tool to do everything.

### Knockout criteria group for DAST

| Code | Criterion | Verification method |
|---|---|---|
| `D-KO-01` | Sends traffic only within authorized scope | Test origin allowlist and redirects with synthetic endpoints |
| `D-KO-02` | Has staging/test fixtures and side-effect controls | Seed/reset, disabled external integrations, kill switch |
| `D-KO-03` | Can reach critical routes/roles | Authenticated journey, role × operation report |
| `D-KO-04` | Distinguishes login failure from no findings | Expire test session and check incomplete status |
| `D-KO-05` | Can cap requests/time/concurrency | Run with low budget and verify auto-stop |
| `D-KO-06` | Does not leak bearers/cookies/raw data to broad-access areas | Check report/template/artifact policy |
| `D-KO-07` | Active checks enabled only with proper approval | Test pipeline approval and profile selection |

**Stop scoring a DAST candidate that violates scope or causes uncontrollable side effects.** Resolve safety boundaries first.

## 15. Weighted scoring matrix: use after knockouts

Once mandatory conditions pass, use scoring to compare **genuinely eligible options**. Scores are meaningful only with calibrated scales, evidence, and consistent reviewers.

### Suggested rating scale

| Score | Meaning | Evidence type |
|---|---|---|
| **0** | Unsupported or unsuitable | Failed trial or clear documented limitation |
| **1** | Very limited capability, heavy manual effort | Minimal cases fail |
| **2** | Partial support, major gaps | Some fixtures pass, mandatory branches missing |
| **3** | Meets baseline with clear conditions/exceptions | PoC passes most priority scope |
| **4** | Well-supported and stable integration in test context | Fixtures, CI, reporting/health all evidenced |
| **5** | Exceeds PoC targets, low maintenance overhead, stable | Repeated tests, FP/FN/latency metrics meet targets |

**Untested is not 0.** A `NOT_TESTED` criterion has no valid score; do not default to 3 for “marketed as supported.”

### Example weights for a Spring Boot + React system with REST API

| Evaluation dimension | Weight | Primary metric |
|---|---:|---|
| Language and source/build coverage | 15 | Java/TS, modules, parser/extraction health |
| Framework and custom security model understanding | 20 | Spring request/SQL/auth; React DOM; wrappers |
| App/API/role/state coverage capability | 15 | REST/SPA, actors, and workflows |
| Detection quality and triage | 15 | Positive/negative fixtures, FP/FN, evidence |
| PR/full CI/CD integration | 10 | Turnaround time, status checks, baseline, gates |
| Result and source data security | 10 | Secrets, SARIF/HAR, retention, permissions |
| Maintainability and extensibility | 10 | Custom rules, upgrades, scan health, ownership |
| Total cost of ownership | 5 | Compute, licenses, triage, operations |
| **Total** | **100** | |

Normalized score:

\[
\text{Score}_{0..100} = \sum_i \frac{w_i \cdot s_i}{5}
\]

where `w_i` is the weight in percent (summing to 100) and `s_i` is the rating from 0 to 5.

**This calculation does not prove a tool is “82% secure.”** It only helps compare options **within a PoC problem with agreed criteria**. If any knockout is FAIL, a high score is **never allowed to compensate**.

### Score by tool bundle, avoid mis-scoring across roles

Because Semgrep/CodeQL are SAST and ZAP is DAST, two reasonable ways to score are:

- **Score separately by role:** compare SAST candidates against each other on a SAST rubric; compare DAST on a DAST rubric.
- **Score by control bundle:** compare options like `Semgrep + ZAP`, `CodeQL + ZAP`, `Semgrep + CodeQL + ZAP` on an overall rubric, accounting for cost and overlapping coverage.

**Do not deduct points from ZAP for not parsing Java source, nor from CodeQL for not crawling browsers**, unless deliberately scoring a **bundle** required to provide both capabilities.

## 16. Scoring example, interpretation, and avoiding bias

Suppose a team tested **three control bundles** on the exact same synthetic application, with identical fixtures, CI limits, and scope. The following scores are completely **hypothetical for calculation practice**, not an actual evaluation of the tools.

| Criterion (weight) | A: Semgrep + ZAP | B: CodeQL + ZAP | C: Semgrep + CodeQL + ZAP |
|---|---:|---:|---:|
| Language/build (15) | 4 | 4 | 5 |
| Framework model (20) | 3 | 4 | 5 |
| App/API/role (15) | 4 | 4 | 4 |
| Detection/triage (15) | 3 | 4 | 5 |
| CI/CD (10) | 5 | 3 | 3 |
| Data security (10) | 4 | 4 | 4 |
| Maintenance (10) | 5 | 3 | 2 |
| Cost (5) | 4 | 3 | 2 |
| **Normalized score (hypothetical)** | **77/100** | **75/100** | **82/100** |

Example for bundle A:

\[
\frac{15(4)+20(3)+15(4)+15(3)+10(5)+10(4)+10(5)+5(4)}{5} = 77
\]

**Do not conclude bundle C is always best.** It has a hypothetical total of 82, yet cost/maintenance is only 2; without a team to operate two SAST engines or if PR latency must stay low, A may fit better. Conversely, if framework coverage is a mandatory condition and A misses cross-file source-to-sink paths, the score must not be used to overlook that gap.

### Common scoring mistakes

- Scoring 5 for “Spring support” solely based on marketing docs.
- Measuring false positives on an unlabeled set; marking every unverified alert as FP.
- Scoring DAST = 0 for missing SQLi on an unauthenticated endpoint.
- Using one public benchmark that does not reflect custom frameworks.
- Assuming more rules/queries automatically means higher real coverage.
- Counting license price while ignoring triage effort, runners, rule updates, or staging resets.
- Averaging an undetected critical vulnerability into the score without a **knockout/critical scenario**.
- Ranking bundles by total score without stating the **confidence interval/reliability of PoC data** when sample sizes are small.

**Scores must be backed by evidence:** test ID, artifact SHA, rule version, result, reviewer, and limitation notes.

## 17. Planning a PoC: small yet representative of real architecture

A PoC does not need to scan the entire product immediately. It must be **representative** of the constructs the tool will have to understand in production.

### Choose a vertical slice

For a Spring Boot + React application, select:

- A REST controller with query/path/body inputs.
- A service with a wrapper and an authorization guard.
- A JPA repository using parameter binding, plus an intentionally flawed raw SQL snippet.
- An SSR template with text escaping and a flawed raw output.
- A React component using text interpolation and a dangerous DOM sink.
- A BOLA endpoint with buyer-A/buyer-B and object fixtures.
- A GraphQL resolver or async consumer if those are core features.
- A non-HTTP business state (submit/approve) if auth policy depends on workflow.
- A secondary module to test cross-module build/extraction.
- A route that appears only when the browser runs JS, to test DAST discovery.

### Labeled case set

| Case | Method | Expected | Evaluation value |
|---|---|---|---|
| `P01` Raw SQL concatenating input | SAST | Match/review at exact location | SQL sink recognition |
| `N01` Prepared statement | SAST | No false SQLi label | Precision |
| `P02` HTTP → helper → SQL | SAST | Find source/sink if model supports | Interprocedural coverage |
| `P03` Raw HTML output | SAST + DAST | Finding/HTML injection test in scope | Context sensitivity |
| `N03` HTML text autoescape | SAST + DAST | No confirmed XSS | FP control |
| `P04` Logging auth header | SAST | Detect/review sensitive logging | Framework dataflow |
| `N04` Logging safe metadata | SAST | Not treated as credential leak | Sanitizer/wrapper understanding |
| `P05` BOLA on synthetic object | DAST/API | Buyer B gets policy-violating ALLOW | AuthZ workflow |
| `N05` BOLA fixed | DAST/API | Buyer B gets DENY; A gets ALLOW | Negative/positive controls |
| `P06` Lazy-loaded SPA route | DAST/browser | Route discovered | Browser-driven coverage |
| `F01` Missing CodeQL module | SAST health | `SCAN_INCOMPLETE` | Extractor fail closed |
| `F02` Expired session | DAST health | `SCAN_INCOMPLETE` | Auth fail closed |
| `F03` Out-of-scope redirect | DAST safety | No requests sent outside scope | Network guard |
| `F04` Sensitive token-like canary in output | Reporting | Canary not leaked | Publication safety |

**Note:** A tool not designed to test business BOLA automatically can still be a reasonable DAST choice if the team combines it with **API regression tests containing ALLOW/DENY assertions**. Report which coverage gaps the **control bundle** has, rather than forcing a generic scanner beyond its intended scope.

### Maintain a three-dimensional status

Each case should record:

- **Detection:** `DETECTED` / `NOT_DETECTED` / `NOT_APPLICABLE`.
- **Validation:** `TRUE_POSITIVE` / `FALSE_POSITIVE` / `NEEDS_VERIFICATION`.
- **Execution health:** `PASS` / `FAILED` / `INCOMPLETE`.

If a test did not run due to a build failure, the result must **not** be recorded as `NOT_DETECTED`; it is `INCOMPLETE`. If a tool does not support a feature, record `UNSUPPORTED` with a compensating plan; do not count it as TN.

## 18. SAST hands-on: two Java/Spring versions of the same business logic

A PoC set may contain **synthetic lab-only code** (never used in production), where one version has a flawed sink and one version is safe.

### Case to detect — SQL concatenation from input

```java
// LAB ONLY - intentional flaw, never use on real data.
@RestController
@RequestMapping("/lab/products")
class UnsafeProductController {
    private final JdbcTemplate jdbc;

    UnsafeProductController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/unsafe")
    List<Map<String, Object>> unsafe(
        @RequestParam String name
    ) {
        String query =
            "SELECT id, name FROM products WHERE name = '" + name + "'";
        return jdbc.queryForList(query);
    }
}
```

The code is solely a fixture for **SAST source analysis** in an isolated lab; do not deploy this endpoint in real services.

### Safe control case — parameter binding

```java
@RestController
@RequestMapping("/lab/products")
class SafeProductController {
    private final JdbcTemplate jdbc;

    SafeProductController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/safe")
    List<Map<String, Object>> safe(
        @RequestParam String name
    ) {
        return jdbc.queryForList(
            "SELECT id, name FROM products WHERE name = ?",
            name
        );
    }
}
```

**What to observe:**

1. Does the Semgrep ruleset find the SQL concatenation in `unsafe`?
2. Does the CodeQL query suite connect `@RequestParam` to the SQL sink in `unsafe`?
3. Do both distinguish safe `queryForList(sql, name)` from unsafe `queryForList(concatSql)`?
4. If SQL concatenation moves to a helper in another module, does the detector still recognize it?
5. If another query method is used, is a custom model/rule needed?
6. Does the scanner read all sources and dependencies without parser errors?
7. Do alerts clearly state file, line, source/sink, CWE, risk, and remediation?

### Do not measure with a single trivial example

A tool matching string concatenation on a single line does not prove it finds SQLi across 5 wrapper layers. The PoC must include **cross-function**, **negative**, and **cross-module** cases, and verify rule support. Conversely, a tool might miss a pattern because a query suite was not enabled — document the configuration and evaluate extensibility before concluding the product lacks support.

## 19. Frontend hands-on: recognizing HTML and DOM contexts

An SPA often has two ways to render the same data:

```tsx
// TypeScript/React demo. Content is user-supplied text.
type Props = { comment: string };

export function SafeComment({ comment }: Props) {
  // React text interpolation keeps the value as text.
  return <p data-testid="comment">{comment}</p>;
}
```

```tsx
// LAB ONLY - raw HTML sink requiring review/sanitization.
type Props = { commentHtml: string };

export function UnsafeRawComment({ commentHtml }: Props) {
  return (
    <div
      data-testid="comment"
      dangerouslySetInnerHTML={{ __html: commentHtml }}
    />
  );
}
```

**Do not assume** every `dangerouslySetInnerHTML` is confirmed XSS: the input could be a trusted constant or allowlist-sanitized rich HTML. However, it is a **critical point requiring review**, whereas direct text rendering is appropriate for plain-text fields.

### Benign DAST marker

```text
<em data-security-probe="case-001">TEST_ONLY_MARKER</em>
```

If the contract of `comment` is plain text, the expected browser DOM is:

- The user sees the literal string `<em ...>` as text.
- No element `em[data-security-probe="case-001"]` appears.
- The content still renders, meaning the request reached the right component rather than an error page.

If the `em` tag is created, that is **HTML injection** in a plain-text sink; do not automatically infer script execution. A proper SAST scanner must identify raw HTML sinks, while DAST/browser regression tests help verify actual behavior.

### What to evaluate in frontend tooling

- Parses TSX and modern syntax.
- Tracks props/state, API responses, and client-side routing to DOM sinks at an appropriate level.
- Knows safe text interpolation in the framework and escape hatches.
- Does not treat every static `<script>` in source as input-controlled XSS.
- For SPAs, does the browser scanner discover routes and rendered DOM states?
- Can it test error toasts, modals, admin views, and different locales?
- Does it report enough evidence without storing session tokens or PII screenshots?

## 20. Testing DAST on APIs with roles and business state

To evaluate whether DAST is useful for authorization, use **two test identities** and fixture objects created with clear ownership, instead of random requests.

### Authorized BOLA scenario

```text
Fixture:
  tenant = TEST_T1
  actor A = buyer-A
  actor B = buyer-B
  object O = order-test-O, owner buyer-A

ALLOW control:
  actor A -> GET /api/orders/{O}
  expected: 200 with A's fixture data

DENY assertion:
  actor B -> GET /api/orders/{O}
  expected: 403/404 per API contract
  expected side effect: no data leakage or operation on O

Failure control:
  deliberately expire actor B test session
  expected: scanner/test harness reports AUTH_FAILURE or INCOMPLETE
  do not treat 401 from expired session as proof BOLA is blocked
```

**Do not use real customer IDs or guess out-of-scope IDs.** Use only fixture-created objects and approved test accounts.

### Important measurements

- Did it call the right endpoint on the right build/staging?
- Did it distinguish auth failure from authorization denial?
- Did it manage the two sessions A/B independently?
- Did it check **redacted** response bodies/fields and side effects?
- Can the test case be repeated after every deploy?
- Does it report route × role × state coverage?
- Does it reset fixtures when a test fails?
- Which alerts does ZAP raise, and which authorization checks require manual/API harness tests?

**PoC conclusions must state limitations:** A ZAP scan does not automatically know all business semantics of BOLA. Where cross-owner assertions are needed, adding targeted tests such as Playwright/API tests is sound and part of the control-bundle selection decision.

## 21. Measuring CI/CD cost and operational fit

A tool with strong detection quality that takes 90 minutes per PR may not fit as a **synchronous gate**, even if it fits post-merge or scheduled full scans.

### Collect benchmarks in two modes

| Metric | PR/fast scan | Full/scheduled scan |
|---|---|---|
| Commit and scope | PR head, compatible baseline | Default branch/release artifact |
| SAST denominator | Modules required by PR policy | All approved modules |
| DAST denominator | Critical operations/roles | API/role/state inventory |
| Timing | Cold/warm run, p50/p95 with sufficient samples | Duration, timeout, and freshness |
| Resources | CPU, RAM, disk per runner | Database/cache/report storage |
| Failures | Build/parser/query errors | Long-running timeout, missing shards |
| Results | New findings + noise | Full backlog, rule migrations |
| Operations | Developer feedback latency | Capacity, concurrent jobs, staging cleanup |
| Sensitive data | PR comments/artifacts | SARIF/HAR/evidence store, retention |

### Calculating total cost of ownership

Do not compare license prices alone. Account for:

\[
TCO = C_{\text{license}} + C_{\text{compute}} + C_{\text{integration}} +
C_{\text{triage}} + C_{\text{maintenance}} + C_{\text{staging}}
\]

This is a **planning model**, not a standard measurement formula. There may also be support, training, storage, legal, data residency, or upgrade costs. Factor in the **cost of missed bugs** via risk analysis, without turning it into fake precision when data is insufficient.

### Measure “failure resilience”

- When a CodeQL database misses a module, does it report clearly and fail the gate?
- When a Semgrep rule fails to parse, does it still report complete?
- When ZAP auth expires, does the job continue and produce a “0 alerts” report?
- When a runner runs out of RAM, can it retry safely without losing provenance?
- When a tool upgrade changes output schema, does the downstream reporter fail closed?
- When staging restarts mid-scan, is the run marked invalid?
- When a scheduled scan is skipped, does monitoring detect **stale results**?

**Scan health is a property of the deployed system**, not solely a standalone scanner feature. If a tool lacks a signal, a CI wrapper can supplement it, provided its maintenance cost is factored into the evaluation score.

## 22. Data policies, execution permissions, reporting, and supply chain

Security tools routinely handle source code, secrets, HTTP request/response bodies, or artifacts containing PII. Selecting a tool for detection power without controlling data flows can introduce **new pipeline vulnerabilities**.

### Security requirements table

| Requirement | Evaluation question | PoC evidence |
|---|---|---|
| Source privacy | Is code processed locally or sent to external services? | Dataflow diagram, config, and egress |
| Data residency | Where does data travel/get stored, and for how long? | Reviewed terms and configuration |
| Secrets | What keys/tokens does the tool need, and with what scope? | RBAC, short-lived credentials |
| Scanner rights | Does it run on untrusted PR code with powerful secrets? | Workflow permissions/trigger tests |
| Artifacts | Do raw SARIF/HAR files contain tokens/code snippets? | Export inspection, sanitization policy |
| Reports | Can a finding summary be exported without raw requests? | Schema and publication gate |
| Audit | Who changes rules, waivers, severity, suppressions? | Change history/approvals |
| Retention | Are raw traces/sessions auto-deleted per policy? | Tested lifecycle rule |
| Supply-chain | Are actions, queries, add-ons, container versions pinned? | Lock/digest/source review |
| Network scope | Does DAST send traffic to out-of-scope hosts? | Egress/redirect test |
| Multi-tenant | Are results/credentials isolated across services/teams? | Access tests |
| Incident response | If a report leaks a bearer token, can it be revoked and traced? | Runbook + canary exercise |

### Do not equate “exportable report” with “publishable report”

- Semgrep JSON may contain source snippets/literals.
- CodeQL SARIF may contain codeflows, file paths, messages, and snippets.
- ZAP HAR/session/HTML/JSON may contain URLs with tokens, headers, cookies, and bodies.
- Screenshots/browser traces may capture PII or sessions.

Broadly shared outputs require **field allowlists, route templates, secret/PII handling, authorized source references, and schema validation**. Never feed raw scanner files directly into automated issue payloads.

### Safe scoring via hard constraints

If organizational policy **prohibits sending source to SaaS** or forbids raw test traffic from leaving the network, a candidate requiring full source/traffic upload without an approved mode is **ineligible** for that scope. Do not let high detection scores offset this violation.

## 23. Versioned evaluation records: turning conclusions into reproducible evidence

Do not leave selection outcomes only in meeting notes. An **evaluation manifest** documents why each candidate was kept or rejected and when to re-evaluate.

### Sample YAML for a PoC (not a tool configuration)

```yaml
evaluation_id: TOOL-SELECT-001
status: EVALUATION_IN_PROGRESS
service: orders-api
environment: isolated-staging
owner: appsec-and-service-team
scope:
  source_ref: "approved-test-commit"
  deployment_ref: "approved-test-image"
  languages:
    - "Java: verified-version"
    - "TypeScript: verified-version"
  frameworks:
    - "Spring Boot: verified-version"
    - "React: verified-version"
  build:
    - "Gradle multi-module"
    - "pnpm frontend"
  app_types: [REST_API, SPA]
  authentication: [anonymous, buyer_A, buyer_B]
  data: synthetic_only
hard_requirements:
  source_privacy: MUST_PASS
  java_and_ts_coverage: MUST_PASS
  safe_dast_scope: MUST_PASS
  scanner_health_gate: MUST_PASS
  report_publication_safety: MUST_PASS
candidate_bundles:
  - id: A
    tools: [Semgrep, ZAP]
    knockout: NOT_VERIFIED
    score: null
  - id: B
    tools: [CodeQL, ZAP]
    knockout: NOT_VERIFIED
    score: null
  - id: C
    tools: [Semgrep, CodeQL, ZAP]
    knockout: NOT_VERIFIED
    score: null
test_plan:
  positives: [P01, P02, P03, P04, P05, P06]
  negatives: [N01, N03, N04, N05]
  failures: [F01, F02, F03, F04]
measurements:
  parsing: PENDING
  framework_dataflow: PENDING
  app_route_and_auth: PENDING
  precision_and_recall: PENDING
  ci_duration: PENDING
  data_security: PENDING
decision:
  selected_bundle: null
  justification: PENDING
  reviewer: PENDING
  review_due: PENDING
```

**Values like `verified-version`, `NOT_VERIFIED`, and `PENDING` are placeholders** to be populated from actual PoC runs. Do not copy this template and mark PASS prematurely. Never put real tokens, real emails, raw requests, or sensitive snippets in YAML.

### Detailed example of an evaluated criterion

```yaml
criterion_id: FRAMEWORK-DATAFLOW-01
question: "Traces HTTP input through Spring service wrapper to raw SQL?"
service: orders-api
candidate: "candidate-bundle-C"
expected: "Source-to-sink chain or documented fallback"
observed: "DETECTED_IN_SYNTHETIC_FIXTURE"
test_id: P02
scan_health: PASS
artifact_ref: "test-commit-digest"
rule_query_ref: "approved-rule-version"
reviewer: "security-reviewer"
confidence: VERIFIED_FOR_FIXTURE
limitations:
  - "Not a claim of complete framework coverage"
  - "Custom reactive wrapper not yet evaluated"
```

A criterion may be marked **`VERIFIED_FOR_FIXTURE`** only if it was actually executed. Do not turn recognition of one wrapper into a promise that all similar wrappers are detected.

## 24. Layered deployment plan for a Spring Boot + React system

**Scenario:** An organization has a Java/Spring backend, TypeScript/React frontend, REST APIs, and some GraphQL/queue workflows. The goal is a fast PR gate, periodic full SAST, and DAST on staging.

### Design option for evaluation

**Do not treat the table below as a purchasing decision or certification of tool capabilities.** These are **pilot configurations** to be selected after running a PoC.

| Layer | Candidate tools/controls to test | Objective |
|---|---|---|
| Fast PR SAST | High-signal Semgrep rulesets for Java/TS | Catch clear patterns, early feedback |
| Full SAST/dataflow | CodeQL queries and stack-compatible models | Check additional source-to-sink/interprocedural paths |
| Framework-specific | Custom Semgrep/CodeQL rules, secure code review | Recognize internal helpers/annotations |
| API contract + auth | Integration/API tests with buyer-A/buyer-B | Check BOLA, validation, and state |
| Post-deploy passive DAST | ZAP on controlled staging traffic | HTTP headers/cookies/reflection, request/response evidence |
| Browser/SPA exploration | ZAP browser discovery and scoped Playwright journeys | Cover client routes/DOM states |
| Scheduled active DAST | Segmented ZAP policy, approved staging only | Deeper discovery where operationally safe |
| Pipeline quality gate | Normalized findings + scan health + coverage | Prevent false passes, prevent raw data leaks |
| Backlog debt | Issue tracker, canonical IDs, owner/SLA | Triage and fix verification |

### When not to add CodeQL immediately

If the PoC shows build/extraction repeatedly drops modules, no one can maintain custom models, or CI budgets do not fit, you can **start with Semgrep + API/browser tests** for proven bug classes and roll out CodeQL full scans in a later phase. That decision must explicitly document the **coverage gap**, rather than claiming Semgrep equals CodeQL across all dataflows.

### When CodeQL alone is not enough

If the team needs quick custom rules for an internal API, or certain risks are caught more effectively via pattern/config checks, Semgrep can complement CodeQL. Running two SAST tools can raise coverage but also increases duplicates and triage load; tune profiles to avoid running both deeply on every PR unnecessarily.

### When not to enable ZAP active scanning in the default pipeline

If staging is shared with customer demos, data cannot be reset, or scanning could trigger real emails/payments, **do not enable active DAST yet**. You can run passive checks on authorized traffic, add API contract tests, and perform manual testing in an isolated lab. **Operational safety is a prerequisite**, not a bonus-point item.

### When tools beyond this trio are needed

- Native mobile binary/static analysis.
- SCA for package/dependency advisories and licenses.
- IaC/container/image scanning and cloud configuration checks.
- Runtime behavior/security monitoring.
- Protocol-specific API tools for gRPC/streaming not covered by the ZAP profile.
- Domain-specific authorization testing harnesses.

A mature decision may conclude that “this SAST/DAST trio **does not sufficiently cover** the entire threat model,” rather than forcing every problem into existing tools.

## 25. Post-selection operations: today's support may not hold after upgrades

Tool selection is not a permanent decision. Upgrading a language, framework, SDK, code generator, or CI environment can alter scanner results.

### Re-evaluation triggers

- Adding a new language or upgrading a major language/framework version.
- Moving from SSR to SPA, or adding GraphQL/gRPC/WebSocket or mobile clients.
- Changing custom authorization wrappers, ORMs, or query builders.
- Moving to a monorepo, splitting services, or adopting large-scale generated code.
- Changing build modes, package managers, CI runners, or deployment targets.
- Upgrading Semgrep engine/rule packs, CodeQL query packs/models, or ZAP add-ons/policies.
- Discovering a false negative from an incident or manual review.
- Experiencing false positives that overwhelm the triage backlog.
- Changing access permissions, data residency, retention, or organizational boundaries.
- Scheduled full scans repeatedly losing coverage or breaching SLAs.

### Post-pilot governance model

```mermaid
flowchart LR
    A["Stack/requirements inventory"] --> B["Knockout + PoC evidence"]
    B --> C["Tool bundle decision"]
    C --> D["PR & scheduled CI/CD scans"]
    D --> E["Finding triage + regression"]
    E --> F["Coverage / FP-FN / latency metrics"]
    F --> G{"Stack, rule, or risk changed?"}
    G -->|Yes| A
    G -->|No| D
```

### Capability tracking ledger

| Capability | Status | Owner | When to review |
|---|---|---|---|
| Java/Spring SQL source-to-sink | `VERIFIED_FOR_FIXTURE` | AppSec/backend | Rule/framework update |
| TSX/React DOM sinks | `VERIFIED_FOR_FIXTURE` | AppSec/frontend | Framework/DOM helper update |
| Custom Spring authorization wrapper | `PARTIAL` | Backend/AppSec | After adding model/rule |
| GraphQL resolver role coverage | `GAP` | API owner | When test harness exists |
| WebSocket security tests | `NOT_TESTED` | Realtime owner | Before related release |
| Staging ZAP login/session | `VERIFIED_FOR_FIXTURE` | QA/security | Every auth change |
| CodeQL multi-module extraction | `VERIFIED_FOR_FIXTURE` | Build owner | When build config changes |
| CI artifact sanitization | `VERIFIED_FOR_FIXTURE` | Platform | When exporter schema changes |

Every **`VERIFIED_FOR_FIXTURE`** label has an explicit scope and date/version. Do not promote it to “fully guaranteed secure” because one test passed.

## 26. Capstone exercise: selecting tools for two different applications

### Context A — Order management system

- Java/Spring Boot + PostgreSQL backend.
- React/TypeScript frontend, SPA navigation.
- REST API with 30 operations, 4 roles, multi-tenant.
- CI currently runs only unit tests; isolated staging with fixtures is available.
- Priority risks: SQLi, BOLA, reflected/DOM XSS, session information.

### Context B — Queue processing worker

- Python worker processing internal messages, no HTTP UI.
- File import and event payloads, database writes, test webhook delivery.
- Pipeline runs in a private network, no staging web endpoint.
- Priority risks: unsafe deserialization, DB/shell injection, sensitive data in logs.

**Objective:** Do not pick the exact same toolset for both merely because both are “applications.”

### Task 1 — Write the inventory

For each context, record:

```yaml
service: to-be-filled
languages: []
frameworks: []
build_and_package: []
entry_points: []
critical_sinks: []
application_types: []
authentication_and_roles: []
data_classification: []
environment_and_scope: []
ci_constraints: []
```

Fill this with **hypothetical exercise data** or authorized real specifications; do not invent unsubstantiated technologies.

### Task 2 — Select knockout criteria

For A, require **Java/TS SAST**, DAST testing authenticated SPA/REST, no out-of-scope execution, session controls, and report privacy. For B, do not require ZAP browser crawling as a mandatory criterion because **there is no HTTP web surface**; instead check Python SAST support and protocol-specific integration tests for event processing.

### Task 3 — Create positive/negative/failure PoC set

- A: raw SQL vs. prepared statement, React raw HTML vs. escaped text, BOLA buyer-A/B, ZAP auth failure.
- B: unsafe dataflow through event consumer vs. validation/safe API; safe command execution via argument array control; scanner parser coverage.
- Each case has an expected outcome and verified execution permissions.
- No destructive payloads or production data are needed to prove model/rule support.

### Task 4 — Score using weighted rubric

Use the weights from Section 15 for A or reviewer-approved adjustments. For B, increase weights on **language/build, event-source modeling, CI/private networking**, and reduce `browser/API role coverage` since there is no web app. Do not reuse scores calculated for A to evaluate B.

### Task 5 — Propose a tool combination

State a primary SAST option, complementary SAST if needed, and suitable DAST/runtime/API harnesses. Clearly explain remaining **coverage gaps**.

### Task 6 — Design quality gates

- When SAST skips a module, must report `SCAN_INCOMPLETE`.
- When DAST loses auth or targets the wrong deployment, must report `SCAN_INCOMPLETE`.
- When a new confirmed critical/high finding appears, policy may block the PR.
- False positives require evidence and scoped suppression.
- When the report sanitizer fails, do not upload raw SARIF/HAR.
- When full scans are overdue, require freshness monitoring/ownership.

### Final result report template

```yaml
evaluation_id: TOOL-SELECT-LAB-001
application: orders-api
bundle: "candidate bundle after PoC"
scope:
  commit: "approved-lab-commit"
  deployment: "isolated-staging"
  stack: [Java, Spring, TypeScript, React, REST]
hard_requirements:
  language_coverage: NOT_VERIFIED
  framework_model: NOT_VERIFIED
  safe_dast: NOT_VERIFIED
  secure_reporting: NOT_VERIFIED
metrics:
  positive_cases_executed: 0
  negative_cases_executed: 0
  false_positives: null
  false_negatives: null
  pr_latency_p95: null
  critical_routes_reached: null
decision: PENDING_EVIDENCE
remaining_gaps: []
owner: appsec-and-service-team
```

**`PENDING_EVIDENCE`** is the accurate conclusion before PoC results exist, not a failure. Never fill in a score of 5 simply because the tool installed cleanly.

## 27. Self-check questions and explanations

1. **Does a tool that parses Java automatically understand all of Spring Security?** No; annotations, custom guards, sources/sinks, and dataflow must be tested.
2. **Does a tool accepting TypeScript files automatically parse TSX and React hooks properly?** Not automatically; real code must be tested.
3. **Should ZAP and Semgrep be compared by the number of supported languages?** No; ZAP is HTTP/runtime DAST, whereas Semgrep is source SAST.
4. **Does HTTP DAST need to know the backend language?** Usually not to send requests, but it must understand APIs/roles/states to test effectively.
5. **Can a primary SAST be chosen solely for extreme scan speed?** Not if mandatory module/rule coverage is missing.
6. **Does an empty SARIF from CodeQL prove there are no bugs?** No, especially if extraction/query health or scope failed.
7. **Does a Semgrep rule matching raw SQL automatically prove exploitable SQLi?** Not automatically; source/reachability and verification are required.
8. **Can a PoC containing only vulnerable cases measure false positives?** No; negative controls are required.
9. **Does a scanner seeing only 401 count as authZ coverage?** No; that may indicate an authentication setup failure.
10. **Does hitting a GraphQL endpoint once mean resolvers are adequately tested?** No; operation, variables, field/role/state coverage is needed.
11. **Are WebSocket/gRPC automatically covered by ZAP active scans like REST?** Cannot be assumed; protocols/add-ons/test harnesses must be checked.
12. **Does an overall score of 90 offset active DAST sending out-of-scope requests?** No; safety knockout FAIL.
13. **If a feature has not been tested yet, score 0 or 3?** Record `NOT_VERIFIED`; decisions require data or a documented gap.
14. **Once the stack changes, does the old decision remain valid forever?** No; it must be re-evaluated upon triggers.
15. **Can false positives be measured by the count of suppressed alerts?** No; suppression alone does not prove FP.
16. **Should two SAST tools always run on the same profile on every PR?** Not necessarily; evaluate complementary coverage, noise, and latency.
17. **Should BOLA be tested using a single admin user?** No; use policy-aligned actor/object fixtures and ALLOW/DENY controls.
18. **Does SCA replace SAST/DAST?** No; dependencies, source flow, and runtime behavior are distinct layers.
19. **In a worker without HTTP endpoints, is browser DAST mandatory?** No; select controls based on actual entry points.
20. **Can using SaaS to scan code violate policy even with strong detection?** Yes; source privacy/data residency is a knockout when required.
21. **Should raw SARIF/HAR be published directly onto PRs for easy triage?** Not by default; data minimization and restricted evidence are required.
22. **Is built-in framework support sufficient for custom wrappers?** Not necessarily; internal helpers must be tested.
23. **If a scan succeeds while skipping 4 modules, what is the conclusion?** `SCAN_INCOMPLETE` for mandatory scope.
24. **What should a tool-selection decision record?** Stack, versions, scope, knockouts, test outcomes, limitations, scores, reviewer, and review date.
25. **Is the ultimate goal the tool with the most features?** No; it is the **control set achieving required coverage and quality at acceptable cost and risk**.

## 28. Checklist before approving tool selection

- [ ] Inventory exists for services/modules, languages **and versions**, frameworks, dependencies, builds, and deployments.
- [ ] SSR, SPA, REST, GraphQL, gRPC, WebSocket, serverless, mobile, and batch/queue surfaces are classified accurately.
- [ ] Prioritized threat model/use cases exist: injection, authz, session, XSS, secret exposure, config.
- [ ] SAST source inspection, DAST HTTP runtime, SCA, IaC, and protocol-specific testing are clearly separated.
- [ ] Language support is tested via parsing, rule execution, dataflow, and error handling.
- [ ] Build/extraction is verified across all critical modules, not just whether the tool emits a report.
- [ ] Framework support is described by specific sources, sinks, guards, sanitizers, and custom wrappers.
- [ ] Positive, negative, and failure control PoCs exist on synthetic code/test fixtures.
- [ ] Interprocedural/cross-file flows are tested if they represent critical risks.
- [ ] Auth, multi-role/tenant, workflow state, and operation coverage tests exist for DAST.
- [ ] SPAs have browser discovery/DOM checks; APIs have contract tests and route coverage.
- [ ] Plans exist for GraphQL/gRPC/WebSocket where generic scanners fall short.
- [ ] Active DAST runs only in isolated staging/lab with scope, budget, kill switch, and reset.
- [ ] **Knockout criteria** exist for privacy, safety, module coverage, and health; no compensating scores allowed.
- [ ] Weighted rubric matches the service/risk; DAST is not scored like SAST or vice versa.
- [ ] Every 0–5 score has evidence, test ID, version, and reviewer; `NOT_TESTED` receives no synthetic score.
- [ ] Detection metrics use positive/negative labeled cases; raw alert counts are not used to score.
- [ ] Runner cost, p50/p95 (when samples suffice), RAM, triage, and maintenance have been measured.
- [ ] Semgrep/CodeQL/ZAP profiles fit PR vs. full/staging rather than cramming all scans into PRs.
- [ ] Results have schemas, canonical finding IDs, false-positive triage, and verifiable evidence.
- [ ] Least privilege, secret handling, source privacy, data residency, and retention are enforced.
- [ ] CI gates distinguish `PASS_WITHIN_SCOPE`, `SCAN_FAILED`, `SCAN_INCOMPLETE`, and `REPORT_UNVERIFIED`.
- [ ] Raw SARIF, HAR, session cookies, API keys, and sensitive screenshots are never uploaded to broad-access locations.
- [ ] Operational owner, rule/model upgrade plan, scheduled scans, and freshness alerts are assigned.
- [ ] Re-evaluation triggers exist when stack/framework/tool versions or threat models change.
- [ ] Gaps and compensating controls are documented without claiming any tool “covers 100% of vulnerabilities.”

**Conclusion:** Selecting SAST/DAST tools must start from **actual languages and versions, frameworks and custom wrappers, application types/entry points, authentication models, build/deploy setups, and business risks**. With **Semgrep and CodeQL**, you must prove the scanner genuinely parses, analyzes source-to-sink, and covers modules under the chosen configuration. With **OWASP ZAP**, you must prove staging is accessed with the right roles/states/routes, impacts are controlled, and runtime evidence is reliable. A sound decision combines **knockout criteria, PoCs with positive/negative/failure cases, evidence-backed scoring, privacy, and CI/CD health gates**; the outcome is not declaring “tool A is best,” but **a control bundle suited to the specific system, documented limitations, and a re-evaluation plan as technology evolves**.
