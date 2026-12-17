# Impact of Frameworks, Reflection, and Generated Code on Analysis Results

**SAST (Static Application Security Testing)** detects weaknesses by analyzing code or intermediate representations **without sending requests to a running application**. However, SAST results depend heavily on how well the tool understands the language, libraries, frameworks, and how the program is actually wired at runtime. Code that looks safe because it does not directly invoke dangerous functions can still process untrusted data via a framework; conversely, a suspicious call may already be protected by a framework mechanism the tool does not recognize.

This lesson belongs to the **SAST Mechanisms** chapter of the **DEVSECOPS_SAST_DAST** module. After this lesson, learners can explain why **frameworks**, **reflection**, and **generated code** alter the visibility scope of Semgrep, CodeQL, and static analyzers; verify unclear alerts; reduce false positives/false negatives; and coordinate DAST via OWASP ZAP or API tests in authorized environments to cross-check actual behavior.

## 1. Why Can the Same Code Yield Different SAST Results?

Some analyzers rely primarily on **syntactic patterns**; others also model **control flow** and interprocedural **dataflow/taint**. Precision stems not only from algorithms, but also from the **framework and library models** known to the tool.

| Concept | What does the tool learn? | Example impact |
|---|---|---|
| **AST (Abstract Syntax Tree)** | Structure of statements, expressions, annotations, function calls | Sees SQL string concatenation yet cannot be sure whether the string came from a request |
| **CFG (Control-Flow Graph)** | Branches, loops, conditions, and possible execution paths | A dangerous statement lies behind an authorization check or only on an unreachable branch |
| **Call graph** | Which functions/methods can invoke others | Framework invokes handlers itself or reflection hides explicit call edges |
| **Dataflow / taint analysis** | Values flowing from *sources* through transforms to *sinks* | HTTP parameters reach a SQL query across services and repositories |
| **Framework/library model** | Special meaning of annotations, callbacks, APIs, sanitizers, and indirect calls | `@RequestParam` is an HTTP data source; parameterized query APIs differ from concatenation |
| **Build/extraction context** | Code and type info available at analysis time | Lombok, Java annotation processors, generated sources, or missing dependencies alter results |

Static analysis typically yields **approximations** of possible behavior. Broad approximations can generate false alerts; narrow approximations can miss paths. **No alerts** does not mean **no vulnerabilities**, especially when code extraction or framework models are incomplete.

### 1.1. Model: Source → Propagation → Sanitizer → Sink

A typical taint analysis result:

```mermaid
flowchart LR
    A["Source\nHTTP input"] --> B["Propagation\nController → Service"]
    B --> C{"Sanitizer / guard\nunderstood by tool?"}
    C -->|"No or unknown"| D["Sink\nSQL / command / template"]
    C -->|"Appropriate control present"| E["Path evaluated as safe"]
    D --> F["SAST alert\nneeds verification"]
```

- **Source:** where untrusted data enters the program: path variables, query parameters, request bodies, headers, messages, file uploads.
- **Propagation:** variable assignments, function calls, object passing, serialization, wrappers, streams, mappers.
- **Sink:** sensitive operations: dynamic SQL, OS commands, unescaped HTML rendering, file access, path construction, sensitive API calls.
- **Sanitizer or guard:** mechanism suited to the risk class, such as parameterized queries, context-appropriate encoding, or resource-based authorization checks. **Data-type validation is not automatically a sanitizer for every sink.**

SAST must understand both the **values** and **semantics** of a call. For instance, although both contain SQL strings, `jdbcTemplate.queryForList(sql)` with a string concatenated directly from a request differs substantially from a query using placeholders and parameters. Tools unaware of this overload/API may misflag or miss it.

## 2. How Do Frameworks Affect Analysis Results?

Modern frameworks commonly rely on **inversion of control (IoC)**: the application declares controllers, services, repositories, and annotations; the framework decides when to invoke code and how to wire dependencies. Many execution flows **do not appear as direct function calls** in application code.

### 2.1. Routing and Input Binding

Look at a Spring Boot controller (educational example):

```java
@RestController
@RequestMapping("/accounts")
class AccountController {
    private final AccountService service;

    AccountController(AccountService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Map<String, Object>> search(@RequestParam String username) {
        return service.searchByUsername(username);
    }
}
```

There is no explicit call such as `main() → search()`. **Spring MVC** registers the handler via `@RestController` and `@GetMapping`, and binds `@RequestParam` from the HTTP query into `username` when handling requests.

An analyzer that understands the framework can model that parameter as an **HTTP source**. A tool searching only for `request.getParameter(...)` will **miss** the untrusted data because no such call exists in the application source.

Similarly:

- In Spring, `@PathVariable`, `@RequestBody`, `@RequestHeader`, or DTO binding can carry client-supplied data.
- In Express, values commonly arrive through `req.params`, `req.query`, `req.body`, and middleware.
- In Django, Flask, or FastAPI, values can arrive via route decorators, dependency injection, and handler parameters.
- In GraphQL, data sources can be resolver arguments/variables rather than REST-style URLs.

**Impact:** if source models lack knowledge of framework binding, **false negatives** easily appear; if every parameter is marked untrusted without inspecting actual origins, false alerts can increase.

### 2.2. Flows Through Services, Interfaces, and Dependency Injection

Suppose a service invokes a repository via an interface:

```java
interface AccountRepository {
    List<Map<String, Object>> findByUsername(String username);
}

@Service
class AccountService {
    private final AccountRepository repository;

    AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    List<Map<String, Object>> searchByUsername(String username) {
        return repository.findByUsername(username);
    }
}
```

At runtime, Spring can select an implementation based on bean config, profiles, and conditions. A static call graph may recognize the call to the **interface**, yet fail to link to the concrete implementation. If the data path from controller to sink in the implementation stays disconnected, SAST can miss it.

One mitigation is ensuring **all code is within scan scope**, providing needed dependencies and suitable dispatch models; in tricky cases, write integration tests or dynamic checks to verify which implementation is actually wired.

### 2.3. Security Frameworks Placing Controls Outside Controllers

Consider:

```java
@GetMapping("/reports/{id}")
Report getReport(@PathVariable String id) {
    return reportService.load(id);
}
```

The snippet shows no authorization check. This is **insufficient** to conclude Broken Access Control, because controls may reside in:

- Spring Security filter chains or method security `@PreAuthorize`.
- Service/domain authorization, a policy engine, or an API gateway.
- Ownership constraints in repositories or database Row-Level Security (RLS).

Yet you also **must not assume** those mechanisms are enabled and cover every path. For instance, a method-security annotation may fail to fire if method security is misconfigured, if invocation bypasses the proxy, or if another endpoint omits checks.

To verify, trace **actual route → authorization control → service → data query**, then test with identities holding different privileges on staging. SAST helps localize; DAST/API tests provide behavioral runtime evidence.

### 2.4. Frameworks Performing Automatic Escaping or Parameterization

Distinguish **semantically safe APIs** from **strings that merely look safe**.

Common SQL injection example:

```java
// Unsafe: request data alters SQL statement content.
List<Map<String, Object>> searchUnsafe(String username) {
    String sql = "SELECT * FROM accounts WHERE username = '" + username + "'";
    return jdbcTemplate.queryForList(sql);
}
```

Parameterized query example:

```java
// With Spring JdbcTemplate, data is passed as a bind parameter.
List<Map<String, Object>> searchSafer(String username) {
    return jdbcTemplate.queryForList(
        "SELECT * FROM accounts WHERE username = ?",
        username
    );
}
```

Check **how the API executes queries**: does it truly use bind parameters, do placeholders match the driver, is there concatenation at another layer prior to the call? With ORMs, queries built through safe APIs normally parameterize values; however, **raw queries**, dynamic HQL/JPQL, or unsafely concatenated expressions can still create injection.

Another example is template engines:

| Context | Typical behavior | What to inspect |
|---|---|---|
| Thymeleaf `th:text` | Content is usually escaped as plain text | Correct template context, not switched to raw output |
| Thymeleaf `th:utext` | Outputs unescaped HTML | Whether input data is properly processed/sanitized |
| ORM query builder | Usually binds values via parameters | Whether raw SQL/dynamic fragments or client-supplied column names are used |
| Jackson/DTO binding | Builds objects from request JSON | Whether mass assignment into sensitive fields or missing validation/authorization exists |

**Context-specific sanitization:** HTML encoding does not fix SQL injection; parameterized queries do not solve XSS; filtering digits on a field does not replace object access control checks.

### 2.5. Middleware, Interceptors, and Conditional Branches

Frameworks can attach middleware for token validation, rate limiting, data normalization, or response transformation. This cuts both ways:

- **False positive:** SAST sees a direct data path to a sensitive operation without realizing a valid guard protects the entire route.
- **False negative:** the tool assumes middleware always executes; in practice there are route exceptions, different profiles, disabled configs, internal call paths, or APIs bypassing that interceptor.

Never close an alert solely by saying “we have middleware”. Verify that middleware is **actually bound to the exact route in runtime config** and that its safeguard matches the reported weakness.

## 3. Reflection and Dynamic Calls Make Execution Paths Harder for SAST

**Reflection** allows a program to look up types, methods, or properties and invoke them at runtime. In Java this includes `Class.forName`, `Method.invoke`, or dynamic proxies; in JavaScript/Python, similar behavior arises from dynamic property lookups, `getattr`, dynamic imports, and plugin registries.

### 3.1. Direct Calls vs. Reflective Calls

Compare:

```java
// Call target is explicitly shown in source.
processor.process(input);
```

with:

```java
// Call target depends on class name resolved at runtime.
Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();
Method method = type.getMethod("process", String.class);
method.invoke(instance, input);
```

In the second snippet, the tool needs to know **possible values of `className`** and loaded classes to add edges to the call graph. If `className` comes from configuration, a container, or external input, the set of possible call targets can be huge or indeterminable.

From a security standpoint, if class/method names come directly from requests without an allowlist, that is also a **separate design-risk review point**. Do not conclude all reflection is dangerous: reflection is legitimately used by frameworks and many libraries.

### 3.2. Reflection Causes Two Kinds of Skew

**Misses (false negatives):** a data path from HTTP to a sink sits inside a method invoked only via reflection, yet the call graph lacks that call edge. The analyzer may fail to detect the `source → sink` flow.

**False alerts (false positives):** the tool approximates that a reflective call could reach many methods, including dangerous ones, even though runtime config and allowlists restrict it to a few safe implementations.

Thus, when reading reflection alerts, separate **known actual call targets** from **targets that are merely possibilities from analysis approximation**.

### 3.3. Constraining Reflection with an Explicit Registry

One way to increase controllability:

```java
interface ReportHandler {
    Report run(String reportId);
}

// Application-configured registry; holds only approved handlers.
Map<String, ReportHandler> handlers = Map.of(
    "summary", summaryHandler,
    "detail", detailHandler
);

ReportHandler chosen = handlers.get(requestedType);
if (chosen == null) {
    throw new IllegalArgumentException("Unsupported report type");
}

Report report = chosen.run(reportId);
```

This example depicts a **handler allowlist**, preventing arbitrary class instantiation from client values. Access controls and data classification must still be enforced inside the respective handler/service. Using a registry helps human reviewers trace call targets and often makes analysis clearer for tools, yet **does not guarantee** every tool version will infer full flows across interfaces.

### 3.4. Dynamic Dispatch Is Not Only Reflection

| Mechanism | Example | Risk to SAST coverage |
|---|---|---|
| Reflection / proxies | `Method.invoke`, `Proxy.newProxyInstance` | Hard to determine exact runtime method |
| Plugins / service loaders | `ServiceLoader` or loading plugins from config | Implementation depends on artifacts and environment |
| Dependency injection | Beans chosen by profile/condition | Source analysis may not know which bean is selected |
| Events/callbacks | Message handlers, event subscribers | Indirect invocation flow via framework |
| Dynamic imports | Importing modules from config/runtime | Loaded code may lie outside initial source set |
| Template/route generation | Routes declared via DSL/config | Entry points do not appear as directly called functions |

Programs using Spring AOP, interface proxies, or event buses can still be analyzed well by SAST if the tool provides suitable models. **Do not conclude “with reflection, SAST is useless”.** The accurate conclusion is to inspect specific modeling capabilities and coverage.

## 4. Generated Code Changes Scan Scope

**Generated code** is code produced from annotations, schemas, DSLs, templates, or build steps instead of being hand-written by developers. Examples:

- **Lombok:** generates getters/setters, constructors, builders, and other methods during Java compilation.
- **MapStruct:** generates mapper implementations from annotations.
- **OpenAPI Generator:** generates DTOs, client SDKs, or server stubs.
- **Protocol Buffers/gRPC:** generates classes, serializers, and client/server bindings.
- **JPA/ORM, QueryDSL, jOOQ:** generates or builds query/mapping classes from schemas or metadata.
- **Framework route/code generation:** creates route files, loaders, and API bindings from conventions or declarative definitions.

Generated code may **not exist in the repository when the scanner runs**, appearing only in `target/generated-sources` or `build/generated` after a build step.

### 4.1. Scanning Before vs. After Code Generation

```mermaid
flowchart LR
    A["Developer-written source\nannotations, templates, schemas"] --> B["Code generation\nannotation processors / generators"]
    B --> C["Generated sources\nand classes/IR"]
    C --> D["Compile/build"]
    A --> E["Pre-build SAST source scan"]
    C --> F["Post-generation SAST source scan"]
    D --> G["Build/IR-based analysis if tool supports it"]
    E --> H["Results depend on code scope"]
    F --> H
    G --> H
```

There is no universal ordering for all tools:

- Scanners relying on source files can miss **un-generated** files if run before build.
- Scanners run after generation can read auto-generated code, yet create **noise**, duplicate alerts, or findings in places that should not be hand-edited.
- A CodeQL workflow for compiled languages may need to build a database via extractors/build to model the program. Visibility into annotation processors, generated classes, and libraries **depends on language, build method, extractor, and actual config**; never assume the tool always sees all generated code.
- Some behavior is built only at runtime (runtime proxies, bytecode enhancement); even post-build file scanning may not capture everything.

### 4.2. Lombok Example: Source Looks Different from Compiled Code

```java
import lombok.Data;

@Data
class UserProfile {
    private String displayName;
    private boolean admin;
}
```

In source, readers see no getters/setters; when compiled with Lombok, accessors can be generated. If a framework auto-binds a request body to a DTO and a service calls `profile.isAdmin()`, the reviewer must evaluate **which fields can receive client data** and whether privileges could inadvertently come from a client-controlled object.

Remember: **generated code does not by itself cause mass assignment**. Risk arises when the app lets clients set privileged fields without a separate DTO, field allowlist, or server-side controls. SAST tools supporting Lombok/frameworks differently will yield different coverage.

### 4.3. OpenAPI/GraphQL/gRPC: Entry Points May Live in Schemas

Suppose an API is defined in OpenAPI, and a generator produces server stubs. Real handlers are written separately or overridden by the team:

```text
openapi.yaml
    ↓ generator
generated interface/controller stub
    ↓ implementation / delegate
order-service.java
    ↓ repository
database
```

If you only scan the implementation directory and skip the mapping between **routes** and **generated interfaces**, the tool may struggle to recognize where HTTP data enters. If you only scan generated controllers without implementations, you may see routes without seeing sinks. Trace how **API definitions, generated files, and business logic** link together.

Similarly, gRPC messages received from clients are untrusted data even though objects are built via generated classes; strict schema typing alone does not satisfy authorization or prevent all injection risks.

### 4.4. Should Generated Code Be Excluded from Scans?

There is no single answer fitting every project.

| Decision | Benefit | Risk |
|---|---|---|
| Scan generated code too | Opportunity to see execution paths and bugs inside generated artifacts | Duplicate alerts, high noise, unclear fix locations, longer scan time |
| Exclude generated code from simple pattern rules | Fewer repetitive alerts and focus on developer-written code | May miss sinks/sources appearing only in generated files |
| Scan implementations and schemas, model generated APIs | Focuses where developers have control while still understanding routes | Requires setting up models and verifying coverage is not lost |
| Scan after codegen/build in appropriate mode | Covers existing generated code | Resource cost; some runtime-generated code still absent from source |

**Practical recommendation:** classify generated code by path and origin, distinguishing **not scanned**, **suppressed from rule alerts**, and **retained as analysis context**. File-ignore configurations can prevent a tool from using those files as source/sink context, depending on the scanner mechanism. Before excluding, test with a known case (*canary*) to verify data paths through generated code are still detected.

### 4.5. Does the Fix Belong in Schema, Template, or Implementation?

Suppose a SAST alert points to `target/generated-sources/.../OrderMapperImpl.java`. Do not edit that file directly if the next build overwrites it. Determine:

1. Which **template/schema/annotation** generated the file?
2. Did the risky line stem from **configuration input** or developer **implementation logic**?
3. Can it be fixed in the generator/template or mapping config?
4. Do you need to upgrade the generator/library or switch APIs?
5. After fixing, **regenerate the code**, rescan, and verify at runtime.

Recording traceability back to the **code generation origin** in tickets saves developers from patching files that get regenerated on the next build.

## 5. Common Skews When Combining the Three Factors

| Situation | What the tool may report | Possible skew | How to gather evidence |
|---|---|---|---|
| `@RequestParam` through service to SQL | Source or sink not seen | **False negative** due to missing framework binding/dataflow model | Trace route, input, method/service, and query |
| Spring Security filter protects endpoint | Missing authorization alert on controller | **False positive** if filter genuinely covers the route/policy | Inspect security config and test roles on staging |
| JPA/raw query using string concatenation | No alert due to assuming ORM is always safe | **False negative** | Inspect specific query API and parameter binding |
| Reflection picks class by runtime config | Some paths disconnected or too many paths | **False negative/false positive** | Check registries, config, classpath, and authorized logs/traces |
| Lombok/MapStruct generates methods post-build | Missing setters/mappers or alerts in generated files | **Coverage gap** or noise | Check build, generated outputs, and source mapping |
| OpenAPI generator creates routes/controllers | Scanning implementations misses HTTP entry points | **False negative** | Reconcile schema, generated stubs, and handlers |
| Guard annotation exists yet feature is disabled | Tool assumes permissions are enforced | **False negative** | Inspect runtime config and run authorization tests |
| Generated code belongs to third-party dependency | Alert in code not directly editable | Unclear fix site and owner | Identify package/version, upgrade dependency, or handle at integration |

**False positive** means the tool flagged suspicion yet verification shows no violation in the evaluated context. **False negative** means a real issue exists yet the tool missed it. Both differ from a **coverage gap** (component unscanned/unanalyzed), even though a coverage gap can lead to false negatives.

## 6. Reading a SAST Finding in Framework and Generated-Code Context

Suppose Semgrep or CodeQL reports:

```text
Finding: Possible SQL injection
Source: AccountController.search(@RequestParam username)
Flow: AccountController → AccountService → AccountRepository
Sink: JdbcTemplate.queryForList(sql)
File: src/main/java/.../JdbcAccountRepository.java
Severity: High (per rule)
Confidence: unverified
```

This is **illustrative output**, not verbatim output from a specific tool. How to handle it:

1. **Determine scope:** which commit did the scanner run on, under which rule/query pack version, and did build/codegen succeed?
2. **Inspect source:** is `username` actually bound from the request? Are route parameters framework-populated?
3. **Trace propagation:** from controller through service/interface to which implementation? Do dynamic dispatch/reflection or mappers break any flow segment?
4. **Inspect sink:** is SQL built via concatenation or proper API bind parameters?
5. **Check safeguards:** are validation, sanitizers, and query builders suitable for **SQL injection**? Are there other database controls?
6. **Assess reachability:** in which build/environment is the endpoint actually exposed; what guards and access permissions protect the route?
7. **Authorized verification:** on staging with synthetic data, run allowed valid and anomalous tests to observe behavior. Do not rely solely on HTTP 500 to conclude successful injection.
8. **Conclude and remediate:** `TRUE_POSITIVE`, `FALSE_POSITIVE`, or `INCONCLUSIVE`; attach evidence, owner, and regression tests.

If a flow lacks a step because the tool did not understand framework mapping, document the **analysis model limitation** instead of inventing missing evidence. Once a bug is confirmed, fix at the root source, rescan, and run tests to ensure both code and runtime changed.

### 6.1. Examples Distinguishing False Positive from False Negative

**Possible false-positive scenario:** a simple rule matches `"SELECT" + requestParam` inside a helper, yet the data never reaches an executed SQL query and is only used in a test-environment log message. Still check the whole flow, because variable names or similar APIs are not proof.

**Possible false-negative scenario:** a route takes HTTP input via annotations, calls a service via an interface, and reflection chooses an implementation building raw SQL; SAST knowing only direct calls cannot connect source to sink. Zero alerts **does not prove** code is safe. Targeted regression tests and improved models help catch it later.

## 7. Using Semgrep, CodeQL, and DAST to Close Gaps

No single tool covers every framework, language, and runtime. Choose methods by required evidence:

| Need | Semgrep (SAST) | CodeQL (SAST) | DAST / API tests / ZAP |
|---|---|---|---|
| Local rules on annotations or dangerous APIs | Suited for pattern rules; taint rules possible per config/version | Can build queries/library models to check structure and flow | Tests behavior after deploy |
| Cross-function data flows | Taint/dataflow capability varies by engine, rules, language, and scope | Dataflow/taint queries with suitable library models; depends on database/extractor | Does not directly know flawed file/line |
| Reflection, dynamic dispatch | Can catch risky patterns; cannot inherently know all runtime targets | Depends on call graph and dynamic-target modeling | Observes paths actually triggerable |
| Generated sources | Depends on scanned paths and generation timing | Depends on build/extractor/database and language config | Tests running endpoints/app regardless of code origin |
| Framework security filters | Can inspect configs/annotations via rules | Can write framework-specific queries | Verifies across multiple roles and resources |
| Proving absence of flaws | Not possible from `0 findings` alone | Not possible from `0 findings` alone | Not possible from `0 findings` alone |

### 7.1. Improving Framework Understanding

Commonly helpful options:

- **Add source models:** mark HTTP parameters, event messages, and request DTO bindings not recognized by default rules.
- **Add sink models:** recognize wrappers like `databaseClient.executeUnsafe(...)` or custom query APIs.
- **Add sanitizer/guard models:** recognize only protections genuinely matching the risk class; never treat every `validate*` function as a sanitizer.
- **Keep related code in scope:** controllers, services, repositories, interfaces, framework configs, schemas, and needed generated interfaces.
- **Verify extraction/build:** dependencies, compilers, annotation processors, generated sources, and exact profiles when required.
- **Create rule/query test fixtures:** one vulnerable snippet and one fixed snippet to check accuracy and prevent model edits from introducing new false negatives.

**Warning:** a rule “ignoring all data passing through validation” can turn a false positive into a false negative. For SQL injection, the standard defense remains bind parameters / safe query APIs, not trusting a generic string-validation function.

### 7.2. When Is DAST Needed?

SAST sees what code **can do**; DAST sees how a specific deployment **actually responds**. DAST is especially useful when:

- Routes are dynamically generated and tools fail to identify entry points.
- Security filters/annotations operate based on runtime configuration.
- Multiple implementations exist per profile/tenant/feature flag.
- HTML rendering needs checking how the framework renders and escapes in browsers.
- Role-, ownership-, or tenant-based authorization needs verification.
- A sink depends on proxies, headers, or runtime application settings.

However, **DAST does not automatically prove the absence of flaws on uncrawled paths**, and a scanner like OWASP ZAP baseline focuses primarily on passive checks. For logic flaws or BOLA/IDOR, supplement with API/integration tests using multiple identities and synthetic data.

## 8. Designing a Controlled Experiment for a Difficult Alert

Consider a Spring app with three conditions:

1. Controller receives `@RequestParam username`.
2. Service calls `AccountRepository` through an interface, with runtime implementation configured via Spring profile.
3. Repository uses `JdbcTemplate`; staging and production may select different implementations.

### 8.1. Verification Plan

| Step | Question to answer | Evidence to retain |
|---|---|---|
| 1. Pin build | Which commit and profile are being analyzed? | Commit, build ID, profile, tool and rule versions |
| 2. Find route | How do annotations and framework bind inputs? | Controller, mapping, actual URL |
| 3. Find implementation | Which bean does DI select in the evaluated environment? | Profile config, authorized bean wiring/trace |
| 4. Inspect query | Does the query concatenate input or use placeholders? | Source snippet and API signature |
| 5. Run SAST | Can the tool connect `source → sink`? | SARIF/JSON with trace, file/line locations |
| 6. Run dynamic check | Does the endpoint show flawed behavior on authorized staging? | Redacted requests/responses, synthetic data, safe logs |
| 7. Fix and verify | Fix in the actual implementation and recheck | Diff, post-fix scan, and test results |

### 8.2. Conclusion Criteria

- **Evidence of real risk:** query uses string concatenation from untrusted input and the path is reachable → fix needed, prioritize parameterization and behavioral verification.
- **Insufficient evidence:** call graph cannot resolve the bean or sees only generated stubs → mark `INCONCLUSIVE`, supply missing sources, and run runtime checks.
- **No issue in evaluated context:** implementation uses bind parameters properly and no dangerous path exists as reported → mark `FALSE_POSITIVE` with clear evidence.
- **Missed due to missing model:** tests reveal risk yet SAST stays silent → record `FALSE_NEGATIVE`/coverage gap, improve models, or add rules with rule tests.

Never mark PASS merely because a tool returned exit code 0 if the build missed generated sources, lacked dependencies, or the scanner could not reach the application.

## 9. Integrating into CI/CD and Managing Results

Place checks at points aligned with how the app generates and loads code:

```mermaid
flowchart TD
    A["Pull request\nsource + schema + config"] --> B["Fast SAST\nmatching patterns + taint"]
    A --> C["Build/code generation\nannotation processors, API stubs"]
    C --> D["Deep SAST / CodeQL\nexact build scope"]
    B --> E["Triage + consolidate findings"]
    D --> E
    C --> F["Deploy staging\nrecorded runtime profile"]
    F --> G["DAST/API tests\nZAP + authenticated scenarios"]
    G --> E
    E --> H["Evidence + coverage + policy gate"]
    H --> I["Fix, rescan, regression test"]
```

### 9.1. Suggested CI/CD Steps

| Execution point | Actions performed | Conditions to verify |
|---|---|---|
| On PR creation | Semgrep / fast SAST rules on developer source and configs | Rules match language, scan paths, changed code |
| At build | Annotation processors, code generation, compilation, analysis database creation if needed | Build does not skip codegen; generator errors are not swallowed |
| Post-build/analysis | CodeQL queries or full context-aware scan | Critical files/codepaths present; alerts not lost to ignores |
| Post-staging deploy | ZAP baseline, authenticated API tests, framework route checks | Right build/profile, scanner logs in, endpoints covered |
| Pre-release / scheduled | Deep testing and false-negative/false-positive reviews | List of unchecked cases, exceptions with reasons and expiration |

**Gate thresholds** can prioritize newly verified high-severity flaws and failed regressions. Report **scan completed**, **coverage**, and **security outcome** separately: tool completion does not mean the entire application was tested successfully.

### 9.2. Managing Generated Files Without Hiding Risk

When configuring ignore paths:

1. Explicitly document which generated directories are excluded from **emitting alerts** and why.
2. Verify the tool still retains sufficient info on needed routes and data flows.
3. Use a canary case passing through generated interfaces/mappers to ensure detection remains intact.
4. Separate flaws fixable in source from flaws coming from dependencies/generators.
5. Re-review config when upgrading frameworks, generators, Semgrep, CodeQL, or changing build systems.

To reduce noise, group duplicate alerts sharing the same **root cause** in templates/annotations/implementations rather than patching individual lines of generated files.

### 9.3. Contextual Scan Report Sample

```yaml
lessonExample: true
findingId: SAST-2026-045
service: account-api
commit: abc1234
framework: Spring Boot
entrypoint: "GET /accounts/search"
generatedCodePresent: true
dynamicDispatch: "AccountRepository selected by Spring profile"
analysisScope:
  sourceIncluded: true
  generatedIncluded: "the necessary interfaces; verify implementation"
  buildExtraction: "successful in tested profile"
tool: "SAST engine; rule/query ID recorded separately"
source: "AccountController.search(username)"
sink: "JdbcTemplate.queryForList(sql)"
status: INCONCLUSIVE
missingEvidence: "which repository bean handles this route at runtime"
nextAction: "verify active bean and bound SQL arguments on staging"
```

This is illustrative data, not an actual scan result. In real reports, store evidence free of tokens, cookies, private keys, personal data, or out-of-scope sensitive environment details.

## 10. Exercises and Answer Guidance

### Exercise 1 — Framework Hiding Data Source

A rule only treats `request.getParameter(...)` as a source, while a controller accepts `@RequestBody CreateOrderRequest request` and calls a repository.

**Question:** what might the scanner miss? What information needs to be added?

**Hint:** the HTTP body is deserialized by Spring into a DTO and passed to the service, even though the source has no `getParameter` call. Declare/model `@RequestBody` bindings and relevant fields, trace propagation to sinks, and test with positive/negative fixtures.

### Exercise 2 — Reflection and Reachability

An app executes `Class.forName(handlerName)` and invokes `run()`; `handlerName` is picked only from a registry per staging config. SAST alerts that every class with `run()` could be called.

**Question:** can all alerts be closed immediately?

**Hint:** no. Check the origin of `handlerName`, the allowlist, runtime config, and loadable class scope; verify actual targets and evaluate each sink. Some alerts may be overly broad approximations, yet a registry does not automatically ensure every handler is safe.

### Exercise 3 — Generated Code Outside Scope

An API is defined in OpenAPI; controller stubs are generated during build. Semgrep runs **before** code generation and does not see the dangerous endpoint.

**Question:** what does `0 alerts` mean? How can it be improved?

**Hint:** it only means the scanner found nothing within the scanned files/rules. Inspect OpenAPI schemas and implementations; consider post-generation scanning or adding entry-point models. Test with a canary case to catch coverage gaps.

### Exercise 4 — Distinguishing Framework-Based False Alerts

A controller lacks `@PreAuthorize`, yet a security filter chain has a URL protection rule, and staging uses a dedicated profile.

**Question:** can the “missing authorization” alert be closed right away?

**Hint:** verify whether the filter rule covers the exact URL/method on the **deployed profile**; run API tests with authorized and unauthorized users. Only classify as false positive once evidence shows the policy is properly enforced.

### Exercise 5 — Choosing Tools and Evidence

A CodeQL alert flags a SQL query inside a method called via an interface; ZAP baseline reports no SQL injection.

**Question:** is there a contradiction?

**Hint:** no. ZAP baseline primarily performs passive checks; it also may not have reached the endpoint or proper authentication. Triage source/sink against the build and run targeted, authorized testing on staging. Results do not contradict when two tools observe different scopes.

## 11. Checklist for Evaluating SAST Quality in Framework-Heavy Projects

- [ ] Identified language, framework versions, and security libraries in use.
- [ ] Listed how entry points are declared: annotations, decorators, route DSLs, message handlers, GraphQL/gRPC.
- [ ] Does the tool have suitable source models for request/query/body/headers/DTO bindings?
- [ ] Checked flows through services, interfaces, DI, callbacks, mappers, and repositories?
- [ ] Identified reflection, dynamic dispatch, and profiles/configs affecting implementations?
- [ ] Distinguished parameterized query APIs from concatenated dynamic SQL/commands/queries?
- [ ] Verified framework security guards are enabled, effective, and cover the exact routes?
- [ ] Identified at which step generated code appears, and whether it is scanned or retained as context?
- [ ] If ignoring generated files, verified with a canary that critical sources/sinks are not lost?
- [ ] Recorded commit, rule/query versions, build/extractor, scope, and scan evidence?
- [ ] Triaged alerts by source–flow–sink–sanitizer–reachability, avoiding disabling entire rules over one alert?
- [ ] Used DAST/API tests on authorized staging to verify unclear runtime behaviors?
- [ ] Distinguished false positive, false negative, inconclusive, and coverage gaps?
- [ ] Rescanned and re-ran regressions after fixing source/templates/generators or configs?

**Conclusion:** Frameworks make input/output flows and security controls indirect; reflection makes call targets runtime-dependent; generated code makes visible code **change by build timing**. These factors determine whether SAST accurately connects `source–sink`, understands guards/sanitizers, and emits useful alerts. For evidence-backed conclusions, read **execution paths alongside framework and build configurations**, improve models, verify in runtime environments with suitable DAST/API tests, and feed evidence and coverage limits into CI/CD.

## References

- [Semgrep Documentation](https://semgrep.dev/docs/) – rules, taint analysis, pattern matching, and scan scope configuration.
- [CodeQL Documentation](https://codeql.github.com/docs/) – code analysis, data flow, queries, and language-specific databases/extractors.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) – reading code to verify weaknesses and root causes.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) – runtime/API testing and interpreting evidence.
- [Spring Framework Reference](https://docs.spring.io/spring-framework/reference/) – MVC, binding, and dependency injection.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/) – filter chains, authorization, and method security.
- [Project Lombok](https://projectlombok.org/features/) and [MapStruct Documentation](https://mapstruct.org/documentation/stable/reference/html/) – examples of generated code in Java.
