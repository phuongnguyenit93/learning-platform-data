# Tracing Data from Controller through Service to Repository

## 1. Objective: Knowing Where Request Data Goes

In a **Java/Spring** application, an HTTP request typically flows from the **Controller** to the **Service**, then to the **Repository** and the database management system. Each layer has different responsibilities, yet user-controlled data can traverse all three layers. In security analysis, reading a single SQL call line or an annotation on a Controller is usually not enough: you need to know where the data originates, how it is transformed, where it is used, and **which security controls are actually effective**.

For example, a search parameter passed through multiple methods may be concatenated directly into an SQL string at the Repository. Conversely, a parameter passed into a query with **parameter binding** may not cause SQL injection even though it starts as untrusted data. Another flaw such as **BOLA/IDOR** can still occur even when the SQL query is properly parameterized: the application allows student A to read student B's grades because record-level authorization checks are missing.

In the `DEVSECOPS_SAST_DAST` module, this knowledge serves the goal of distinguishing **SAST** (source code analysis) and **DAST** (testing a running application), reading and verifying alerts, reducing false positives, and integrating checks into CI/CD with **Semgrep**, **CodeQL**, and **OWASP ZAP** where appropriate.

After completing this lesson, you will be able to:

1. Map the Controller → Service → Repository data flow in a Spring MVC/Spring Boot project.
2. Identify **sources**, transformations, control points, **sinks**, and trust boundaries.
3. Distinguish an actual SQL injection flow from a query using safe parameter binding; detect object-level authorization risks.
4. Explain the capabilities and limitations of Semgrep/CodeQL when tracing data across methods, files, and frameworks.
5. Triage a SAST finding using source code evidence, controlled tests, and runtime results; build regression tests for CI/CD.

## 2. Three-Layer Architecture and Data Path

### 2.1. Role of Each Layer

| Layer | Common Responsibilities | Data It May Receive | Security Questions |
| --- | --- | --- | --- |
| **Controller** | Map URL/method; read parameters, body, headers; call Service; build response | `@RequestParam`, `@PathVariable`, `@RequestBody`, `@RequestHeader`, multipart | Who is allowed to call the endpoint? Is appropriate structure/format validation performed? From what trusted source is identity obtained? |
| **Service** | Orchestrate business logic, check policies, manage transactions, transform data | DTOs, IDs, search strings, information from SecurityContext | Who is allowed to act on the **specific object**? Which data flows are permitted to proceed? |
| **Repository** | Query or write to the DB via JPA/Hibernate, Spring Data, or JDBC | Search conditions, record keys, write data | Is the query properly bound? Is data concatenated into SQL/JPQL structure? Are access permissions and data limits enforced? |

Layers are a **way of organizing code**, not automatic trust boundaries. Even if a Controller calls `@Valid` on a DTO, the Service and Repository must still protect risky data-usage points. Even if the Service has verified that a user is logged in, it must still check whether that user is authorized to read/modify the **requested record**.

### 2.2. Flow Diagram to Trace

```mermaid
flowchart LR
    Client["HTTP Client<br/>untrusted data"] -->|"GET /api/grades/search?studentName=..."| C["GradeController<br/>@RequestParam"]
    C -->|"studentName"| S["GradeService<br/>business rules"]
    S -->|"studentName"| R["GradeSearchRepository<br/>build SQL / call ORM"]
    R -->|"SQL and parameters"| DB[("Database")]
    A["Spring Security<br/>Authentication / Principal"] -->|"authenticated identity"| C
    A -. "Authorization policy" .-> S
```

Along a specific flow, mark:

- **Source**: a value controllable by a client or external component, for example `studentName` obtained from a query string.
- **Propagation**: variable assignment, argument passing, method invocation, property retrieval, DTO → domain mapper, returning from a helper, or crossing multiple files.
- **Transformation**: data normalization/conversion/validation. Operations like `trim()` or `toLowerCase()` do not make a string safe for SQL.
- **Sink**: the point where the value affects a sensitive operation, such as `EntityManager.createNativeQuery(...)`, `JdbcTemplate.execute(...)`, executing an OS command, constructing a file path, or making an outbound HTTP call.
- **Security boundary**: from external data into the server; from a user's identity to another user's resources; from the application to the DB, filesystem, or internal services.

**Taint** is a way of representing "data from an untrusted source" in static analysis. "Tainted" does not mean definitely malicious; the key meaning is that a *possible path exists* from source to sink without controls appropriate for that sink.

## 3. Identifying Sources in Spring MVC

Common sources include:

| Input Mechanism | Example | Notes |
| --- | --- | --- |
| Query parameter | `@RequestParam String keyword` | Client-controlled, even if the UI restricts input |
| Path parameter | `@PathVariable Long gradeId` | Type `Long` restricts to numeric format but does not prove the user has permission for the ID |
| JSON/form body | `@RequestBody SearchRequest request` | A DTO can be populated by the client with arbitrary values in bindable fields |
| Header/cookie | `@RequestHeader("X-Region") String region` | Client-sent headers and cookies are not trusted by default |
| File upload | `@RequestPart MultipartFile file` | Filename, content type, and file content must all be treated as untrusted |
| Non-HTTP inputs | Kafka/RabbitMQ messages, webhooks, CSV imports, batch jobs | Workers still have sources even without a direct HTTP Controller |

Example Controller receiving data:

```java
@RestController
@RequestMapping("/api/grades")
class GradeController {
    private final GradeService service;

    GradeController(GradeService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<GradeDto> search(@RequestParam String studentName) {
        return service.searchByStudentName(studentName);
    }
}
```

Here `studentName` is input from the URL. Spring maps and converts the value into a Java variable, but **mapping does not automatically prevent SQL injection** in downstream layers.

### 3.1. Validation and Sanitization Have Limits

`@Validated`, `@Valid`, `@NotBlank`, `@Size`, and Jakarta Validation constraints are useful for checking data structure, length limits, and business rules. However:

- `@Size(max = 100)` does not protect a string-concatenated SQL query on its own.
- A regex accepting only a subset of characters can reduce the input surface, but easily misses context, breaks valid data, and **does not replace parameter binding**.
- HTML escaping is an appropriate measure for an **HTML output context**, not a mechanism for handling SQL, file paths, or OS commands.
- Converting `String` to `Long` narrows the value domain, but record-level authorization is still required.

When describing a sanitizer in a SAST rule, you must ask: "Does this control eliminate the risk **at this sink**?" Never mark every function named `sanitize` as safe by default.

## 4. Practical Case: Tracing SQL Injection Across Three Layers

Consider a hypothetical learning application with a feature to look up grades by student name. The following code is **intentionally vulnerable** for learning how to trace; use only in an authorized lab environment.

### 4.1. Controller: Source from HTTP

```java
@RestController
@RequestMapping("/api/grades")
class GradeSearchController {
    private final GradeSearchService service;

    GradeSearchController(GradeSearchService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Grade> search(@RequestParam String studentName) {
        // (1) Source: caller controls studentName
        return service.search(studentName);
    }
}
```

### 4.2. Service: Passing Data Without Changing Trustworthiness

```java
@Service
class GradeSearchService {
    private final GradeSearchRepository repository;

    GradeSearchService(GradeSearchRepository repository) {
        this.repository = repository;
    }

    public List<Grade> search(String name) {
        String normalized = name.trim(); // (2) Not an SQL sanitizer
        return repository.searchByName(normalized);
    }
}
```

### 4.3. Repository: Dangerous Sink

```java
@Repository
class GradeSearchRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    public List<Grade> searchByName(String studentName) {
        // (3) SQL is directly concatenated with request data
        String sql = "SELECT * FROM grades WHERE student_name = '"
                   + studentName + "'";
        return entityManager.createNativeQuery(sql, Grade.class)
                            .getResultList();
    }
}
```

The data path can be summarized as follows:

```text
GET /api/grades/search?studentName=<user-controlled>
  └─ GradeSearchController.search(studentName)        [SOURCE]
      └─ GradeSearchService.search(name)
          └─ normalized = name.trim()                [PROPAGATION]
              └─ GradeSearchRepository.searchByName(normalized)
                  └─ sql = "... '" + studentName + "'" [UNSAFE CONCATENATION]
                      └─ EntityManager.createNativeQuery(sql) [SINK]
```

If the student's name contains a single quote or special characters, an SQL statement built via string concatenation can alter the query syntax or conditions. **The issue lies in how data is concatenated into SQL**, not in whether Spring routes calls through three layers. In a real scenario, the impact also depends on DB privileges, how the driver executes queries, the data, and other control layers.

The path from Controller to sink spans multiple methods and files. A SAST rule that only matches `createNativeQuery` or `"SELECT" + value` indicates "there is a spot to review," whereas only the **source–propagation–sink** model clearly explains why external input can reach the query.

### 4.4. Fixing the Root Cause: Parameter Binding

With JPA/EntityManager, pass parameters using the binding API:

```java
@Repository
class GradeSearchRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    public List<Grade> searchByName(String studentName) {
        return entityManager
            .createNativeQuery(
                "SELECT * FROM grades WHERE student_name = ?1",
                Grade.class)
            .setParameter(1, studentName)
            .getResultList();
    }
}
```

The value `studentName` is now bound as **data** in the query condition. There is no need to manually try to "strip quotes." Even if a user enters a string with special characters, it remains a parameter value and does not become SQL command structure. Use the proper binding mechanism for your data access library/driver.

Spring Data JPA also supports queries with named parameters:

```java
interface GradeRepository extends JpaRepository<Grade, Long> {
    @Query("""
           select g
           from Grade g
           where g.studentName = :studentName
           """)
    List<Grade> findByStudentName(
        @Param("studentName") String studentName
    );
}
```

The example above assumes the `Grade` entity has a `studentName` attribute; adjust to match the actual entity model. Derived query methods such as `findByStudentName(...)` can also be appropriate when Spring Data JPA generates the query from declared properties. **Do not assume that using an ORM guarantees safety:** JPQL/HQL/native SQL can still suffer from injection if data is manually concatenated into the query string.

### 4.5. Column Names or SQL Structure Cannot Be Bound as Values

Parameter binding is for **values**, not for substituting table names, column names, or `ORDER BY` clauses. If the client chooses a sort field, restrict it with an allowlist:

```java
String column = switch (requestedSort) {
    case "name" -> "student_name";
    case "score" -> "score";
    default -> throw new IllegalArgumentException("Unsupported sort key");
};

String sql = "SELECT * FROM grades ORDER BY " + column;
// column only comes from server-controlled constants.
```

This is an example of a **query structure allowlist**; prefer the Criteria API, `Sort`/`Pageable`, or framework type-safe mechanisms when appropriate and property-restricted. Do not take column names directly from the request and append them to the query.

## 5. Same Data Path, Different Risk: BOLA/IDOR

Consider switching to an endpoint for viewing a grade:

```text
GET /api/grades/42
    Controller: @PathVariable id = 42
        Service: getGrade(id)
            Repository: findById(id)
                Database: grades.id = 42
```

`findById(42)` may be properly parameterized by Spring Data JPA and **free of SQL injection**. However, if the currently logged-in student is not the owner of grade 42 and can still read the data, the application suffers from **Broken Object Level Authorization (BOLA/IDOR)**.

A design that allows students to view only their own grades can bind both the requested ID and the authenticated identity:

```java
@RestController
@RequestMapping("/api/grades")
class GradeController {
    private final GradeService service;

    GradeController(GradeService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    GradeDto getOne(@PathVariable Long id, Authentication auth) {
        // auth is provided by Spring Security after the request is authenticated.
        return service.getGradeForStudent(id, auth.getName());
    }
}

@Service
class GradeService {
    private final GradeRepository repository;

    GradeService(GradeRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public GradeDto getGradeForStudent(Long id, String username) {
        Grade grade = repository
            .findByIdAndStudentUsername(id, username)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return new GradeDto(grade.getId(), grade.getScore());
    }
}

interface GradeRepository extends JpaRepository<Grade, Long> {
    Optional<Grade> findByIdAndStudentUsername(
        Long id, String username
    );
}

record GradeDto(Long id, BigDecimal score) {}
```

The illustration assumes `Grade` is linked to a `Student` entity with a `username` attribute and Spring Security is configured to require authentication for this route. If the system allows an instructor to view grades for their class, model a **separate policy**, verifying the instructor ↔ class ↔ record relationship and appropriate roles; do not loosely relax the student-facing method.

Things that must be checked:

- **Trusted identity source:** `Authentication`/`SecurityContext` provided by server-side authentication, never accepting `username` from a query parameter to decide ownership.
- **Record-level authorization:** queries scope results by `id` **and** the authorized viewer; additionally, `@PreAuthorize` or an appropriate policy service can be applied.
- **Restrict returned data:** DTOs contain only necessary fields, avoiding serializing entire entities and inadvertently exposing data relationships.
- **Other execution paths:** export APIs, batch jobs, instructor endpoints, and update operations must also have corresponding controls; protecting one Controller does not prove every access path is protected.

**SAST can help flag** a service branch that only calls `findById(id)` without visible authorization checks, but generic rules struggle to confirm all business policies. **DAST/API tests** with two test accounts A/B serve as essential complementary evidence.

## 6. Tracing Data Flow Through Transformations and Complex Calls

In large projects, a flow is not necessarily three consecutive calls. There may be DTO mappers, interfaces, Spring proxies, nested Services, generic repositories, asynchronous events, or internal libraries.

### 6.1. Common Challenges

| Code Pattern | Impact on Tracing | Approach |
| --- | --- | --- |
| `dto.getKeyword()`, mapper/mapstruct | Source is encapsulated inside another object | Follow the data fields and actual mapper functions |
| Service called via interface/DI | Must determine which implementation is injected | Cross-reference beans, annotations, and runtime configuration |
| Spring AOP/`@Transactional` proxy | Execution logic may be wrapped by a proxy | Inspect permissions/transactions at the appropriate layer, do not infer from a single annotation |
| Spring Data method query | SQL may be generated by the framework from the method name | Understand query semantics, entity relationships, method names, and authorization conditions |
| Native query, `@Query`, `JdbcTemplate` | Query may be dynamically built or parameterized | Distinguish SQL structure from bound values |
| Reflection, dynamic invocation, custom ORM wrapper | SAST may lack data-flow models | Add custom rules/models and runtime tests |
| Queue/event or background processing | Data leaves the HTTP request yet remains untrusted | Trace event payload to consumer, Repository, or other sinks |
| Cache, transaction, batch | Data may pass through intermediate state | Inspect the entire read/write and invalidation path |

### 6.2. Example with a DTO Containing Input

```java
record GradeSearchRequest(String name, Integer minScore) {}

@PostMapping("/search")
List<GradeDto> search(@Valid @RequestBody GradeSearchRequest request) {
    return service.search(request);
}
```

If the Service calls `repository.search(request.name())`, the original source is a **field of the JSON body**, not a standalone `name` argument appearing in the Repository. A taint/data-flow tool needs to understand that `request.name()` carries an untrusted value. `@Valid` is only meaningful when the DTO declares corresponding constraints, and those constraints do not replace query safety.

### 6.3. Tracing Outbound Data as Well

The flow to inspect does not stop once the SQL executes successfully:

```text
Repository.find...  →  Grade entity
                       ↓
Service checks permissions, filters fields, computes business logic
                       ↓
Controller returns GradeDto via Jackson JSON serialization
                       ↓
Client receives response
```

Sometimes the issue is **data exposure or broken authorization** when returning results, rather than injection during the query. SAST focused solely on query sinks can miss returning an entire entity containing internal fields, or a code path missing an authorization check.

## 7. Using Semgrep to Locate and Trace

### 7.1. Starting with Language and Framework Configurations

From the authorized Java/Spring repository directory, after installing Semgrep according to your team's process:

```bash
# Survey available security rules for the language and actual codebase.
semgrep scan --config auto --json --output semgrep-java.json .
```

`--config auto` may fetch rules from configurations/registries depending on the CLI environment. In internal systems, you need to control rule sources, versions, and how scan data is handled; prefer approved rulesets and pin versions when exact reproducibility is needed. After running, inspect the rule ID, path, line, finding category, source/sink details if provided in the report, and confidence level.

### 7.2. Sample Rule Detecting Concatenation Right at the Sink

Minimal Semgrep rule example for Java:

```yaml
rules:
  - id: java-jpa-native-query-concatenation
    languages: [java]
    severity: WARNING
    message: >-
      Native SQL is constructed with string concatenation.
      Review whether user-controlled data reaches this query.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern: $EM.createNativeQuery($LEFT + $RIGHT, ...)
```

This rule detects **direct string concatenation in the argument** of `createNativeQuery(...)`. It is **not** guaranteed to detect the example in section 4.3, because the SQL string was assigned to the `sql` variable before calling the method. The rule may also trigger when both operands are constant strings, so context verification is required. This is an illustration of *syntax pattern* limits, not a complete production ruleset.

Rule test cases:

```java
// ruleid: java-jpa-native-query-concatenation
entityManager.createNativeQuery("SELECT * FROM grades WHERE name = '" + name + "'");

// ok: java-jpa-native-query-concatenation
entityManager.createNativeQuery(
    "SELECT * FROM grades WHERE name = ?1", Grade.class
).setParameter(1, name);
```

To find paths from Controller to Repository, consider **taint mode** rules modeling:

- Source: values from `@RequestParam`, `@RequestBody`, `HttpServletRequest.getParameter(...)`, and other external data sources.
- Propagator: argument passing, field assignments, returns, mappers/helpers.
- Sink: concatenated SQL/JPQL/HQL reaching `createNativeQuery`, `createQuery`, and JDBC SQL execution APIs.
- Sanitizer: mechanisms **appropriate for the sink**, such as parameter binding; do not mark `trim()` or arbitrary regexes as default sanitizers.

**Important limitation:** Interprocedural/cross-file analysis capability, source/sink accuracy, and library models depend on the rules, version, and Semgrep product mode in use. Do not claim a simple taint rule can always trace from Controller to Repository across three files. Where analysis is unsupported, supplement with custom sink rules, manual review, unit/integration tests, and runtime checks.

## 8. Using CodeQL for Data-Path Analysis

CodeQL uses a language extractor to build a **database from source code/build**, then executes queries, including security queries based on data flow/taint tracking. Appropriate Java queries can help identify untrusted data reaching SQL or OS command sinks, even across multiple methods when data models permit.

### 8.1. Conditions for Meaningful Results

1. **Select the exact repo, commit, and language** (`Java`; if Kotlin is present, verify the supported scope of the corresponding configuration).
2. **Create the database with the appropriate build mode.** For Maven/Gradle projects, verify CodeQL captures the necessary source files, modules, and generated sources.
3. **Choose a security query suite** suited to processing capacity, from the default suite to extended queries if needed; record the query pack version.
4. **Read results by path/flow:** source in the Controller or similar entry, intermediate steps in Service/helpers, and sink in the Repository.
5. **Verify query assumptions:** how it models Spring annotations, mappers, ORM libraries, and sanitizers, especially in custom wrappers.

Conceptual example of reading a path-based alert:

```text
Source: GradeSearchController.search(@RequestParam studentName)
  step 1: GradeSearchService.search(studentName)
  step 2: normalized = name.trim()
  step 3: GradeSearchRepository.searchByName(normalized)
  step 4: sql = prefix + studentName + suffix
Sink:   EntityManager.createNativeQuery(sql)
Risk:   SQL injection, if input is client-controlled
```

This is a **conceptual path pattern for learning triage**, not a guarantee that every CodeQL version/query will emit those exact steps. Actual results depend on code processing capabilities, build configuration, and bundled models.

### 8.2. Distinguishing Sources and Sinks by Query

An SQL injection query may model `HttpServletRequest` and `EntityManager`. An SSRF query instead cares about input forming a URL that reaches `HttpClient`. A path traversal query tracks data to `Files.readString(...)`, `Path.resolve(...)`, or file write APIs. **Not every client → Repository path is SQL injection**, and **not every query string/search input is vulnerable**.

When an actual path passes through an internal framework/DSL that CodeQL does not yet recognize, you may need to extend data extensions/model packs or write tool-appropriate custom queries; before doing so, pinpoint exact coverage gaps so you do not add ungrounded rules.

## 9. Verifying Findings and Handling False Positives

### 9.1. Triage Workflow for an SQL Injection Finding

| Step | Question | Evidence to Record |
| --- | --- | --- |
| 1. Confirm target code | Which commit, branch, module, and environment does the finding belong to? | Commit, file path, line, rule/query ID |
| 2. Identify source | Does the parameter come from a request, webhook, queue, or internal constant? | Controller/consumer, how data is assigned |
| 3. Follow each step | How is the input passed/transformed across Service, helpers, and repository? | Traceable calls and intermediate variables |
| 4. Inspect sink | Is SQL/JPQL, a command, a URL, or a file path being concatenated? | API call and how arguments are passed |
| 5. Check defenses | Is there appropriate parameter binding/allowlist/protection? | Framework configuration and runtime execution code |
| 6. Assess risk | Is the code path executed and reachable? Which privileges are affected? | Route, role, data source, DB privileges |
| 7. Controlled retesting | Do pre/post-fix results match expectations? | Regression tests, logs with sensitive data redacted |

An example **false positive**: a pattern rule alerts because `createNativeQuery(...)` receives an SQL string built from server-side **fixed constants**, with no untrusted data. Or the tool may not recognize a custom parameter-binding API being used correctly. Mark as false positive only after verifying evidence and scope; **do not** dismiss an alert because "the code runs fine" or "@Valid is already present."

An example **false negative**: a query is built through multiple helpers or an unmodeled framework wrapper; the scanner stays silent even though a request still has a path to concatenated SQL. In that case, improve the rule/model or add tests; do not interpret "0 findings" as "SQL injection is impossible."

### 9.2. Differences Between SAST and DAST Results

| SAST Observes | DAST/Testing Can Assist With | Limitations to Note |
| --- | --- | --- |
| `@RequestParam` data concatenated into `createNativeQuery` | Check staging endpoint response and behavior using test data with special characters | Run only against authorized targets; an SQL error response alone does not prove full impact |
| Service uses `findById(id)` without visible user check | Test two accounts A/B on the same record type | Authorization logic may reside elsewhere; review all middleware/services |
| Repository uses value binding | Verify the query returns correct results with input containing special characters | Does not prove data access permissions are correct |
| Scanner finds no Controller → Repository path | Write integration tests and inspect sanitized logs/traces | "Not found" may be due to missing rules or coverage |

**OWASP ZAP** observes a running web application over HTTP. It cannot automatically infer every Java code path, every Service method, or queue contents. When using ZAP, log in with the right role, select an authorized staging target, know the data state, and apply rate limits; active scans can alter application state, so run them only when the scope is approved.

## 10. Writing Regression Tests for Both Bug Classes

### 10.1. Testing Parameter Binding at the Repository

In integration tests, create a sample record and pass a name containing a single quote or special characters as **valid data**; verify that the Repository finds the exact value without altering SQL syntax. This test should use a database whose behavior matches the target environment (or a sufficiently equivalent test environment), especially when using native SQL.

Conceptual template:

```java
@Test
void searchTreatsQuoteAsData() {
    // Fixture contains a record with studentName = "O'Neil".
    List<Grade> grades = repository.searchByName("O'Neil");

    assertThat(grades)
        .extracting(Grade::getStudentName)
        .contains("O'Neil");
}
```

This is a test skeleton; you need to set up fixture data, transactions, test database configuration, and corresponding imports. The goal of the test is expected behavior, **not** firing a destructive payload to prove a flaw in production.

### 10.2. Testing BOLA/IDOR Using A/B Accounts

With Spring Boot/Spring Security Test, you can build API tests using two students' data:

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCannotReadOtherStudentsGrade() throws Exception {
    // bobGradeId is the ID of a record owned by account studentB.
    mockMvc.perform(get("/api/grades/{id}", bobGradeId))
           .andExpect(status().isNotFound());
}
```

The example assumes the endpoint returns `404` to avoid revealing record existence. Another system might return `403` if specified by its API contract. **The security criterion is returning no unauthorized data and performing no unauthorized actions**, not necessarily a single status code. Ensure tests load the full Spring Security filters/middleware and fixtures have proper ownership; if security is disabled in tests, results do not represent the application.

## 11. Integrating Data Paths into CI/CD

### 11.1. Stage-by-Stage Verification Matrix

| Stage | Activity | Completion Criteria |
| --- | --- | --- |
| Pull request | Run Semgrep on Java/Spring code; run CodeQL when workflow fits; inspect diffs in Controller/Service/Repository | Rules/queries run on the right modules; new findings have an owner and triage basis |
| Unit/integration tests | Test query binding, A/B authorization, and business error paths | Tests fail when code lacks proper protection; sample data is reproducible |
| Build/merge | CodeQL analyzes required Java modules, stores reports tagged with commit and pack version | No skipped modules or failed builds/analyses reported as pass |
| Staging | ZAP or role-based API tests with clear scope; test endpoints matching findings | Behavioral evidence collected, requests/responses sanitized |
| Post-fix | Re-scan and run regressions, comparing pre/post source–sink paths | Root cause fixed, not merely rule-disabled or report-hidden |

Example Semgrep command on a CI runner with tools and rules configured:

```bash
semgrep scan --config auto --json --output semgrep-java-results.json .
```

For reproducible results, organizations should vet and pin rule sources/versions rather than blindly relying on an auto ruleset that may change. With CodeQL, configure **language, build mode, query suite, branch, and commit** to match the build under test; verify actual database/build success messages before concluding coverage.

### 11.2. Quality Gate Mechanism

Do not block every PR merely because of any syntax alert in legacy code. You can:

- Start with a **baseline** for in-scope repositories and modules; record existing technical debt.
- Prioritize **new findings**, high severity, adequate confidence, backed by real source–sink paths and assigned owners.
- Require triage before suppressing alerts. For exceptions, store rationale, approver, review deadline, and linked finding.
- Track **false positive rate**, scan duration, and successfully analyzed modules; do not make "0 findings" the sole condition.
- Gradually expand from clear SQLi/command injection to SSRF, path traversal, deserialization, and authorization based on application risk.

Example sanitized finding tracking record:

```yaml
finding_id: JAVA-SQLI-001
service: learning-api-example
commit: "commit-id-under-test"
entry_point: "GET /api/grades/search"
source: "GradeSearchController.studentName"
data_flow:
  - "GradeSearchService.search"
  - "GradeSearchRepository.searchByName"
sink: "EntityManager.createNativeQuery"
weakness: "CWE-89"
validation: confirmed
remediation: "Use parameter binding"
retest: pending
owner: "backend-team"
evidence_sanitized: true
```

In practice, reports should record the rule ID, tool/version, environment, and concrete evidence; never put passwords, session IDs, access tokens, or real personal data into CI artifacts.

## 12. Hands-on Exercise: Tracing a Spring Change Yourself

A team adds a submission lookup API:

```java
@GetMapping("/api/submissions")
List<SubmissionDto> find(
        @RequestParam String courseId,
        Authentication auth) {
    return submissionService.find(courseId, auth.getName());
}

// In Service:
List<SubmissionDto> find(String courseId, String username) {
    return submissionRepository.search(courseId);
}

// In Repository:
String sql = "SELECT * FROM submissions WHERE course_id = '" +
             courseId + "'";
```

**Tasks:**

1. Identify the source: `courseId` from the query parameter. `auth.getName()` is identity information from the server's authentication context when Spring Security protects the route.
2. Trace the path: Controller → Service → Repository → SQL statement. Point out that `courseId` does not become trusted data through method parameter passing.
3. Identify **two independent issues**: concatenating `courseId` directly into SQL (injection risk) and ignoring the `username` variable in Service/Repository (risk of missing data scoping by authorized user).
4. Propose a fix: bind `courseId` as a query parameter; constrain results by `username`/role/student–course relationship per business policy.
5. Design tests: valid input containing quotes does not alter syntax; student A cannot read B's private submissions; tests use the same authentication/authorization configuration as production.
6. Choose tools: use Semgrep/CodeQL to check source–sink paths and authorization code; use API tests/ZAP in authorized staging to verify behavior without relying on a single scan result.

**Key takeaway:** Changing how the SQL is built is insufficient if the service continues ignoring `username`. Conversely, adding only an authorization check does not fix the string-concatenated SQL query. SAST helps locate positions and propagation paths; behavioral testing verifies business conditions at runtime.

## 13. Tracing Checklist Before Confirming Safety

- [ ] Identified the repo, module, commit, and endpoint/consumer to analyze.
- [ ] Know whether data comes from `@RequestParam`, `@PathVariable`, `@RequestBody`, headers, uploads, or non-HTTP events.
- [ ] Traced arguments, DTOs, mappers, and helpers from Controller through Service to Repository.
- [ ] Distinguished data transformation steps from **sink-appropriate sanitizers**.
- [ ] Identified all SQL/JPQL/HQL concatenation points or other relevant sinks.
- [ ] Query values use parameter binding; table/column/sort names only use controlled allowlist values.
- [ ] Service/Repository enforces permissions on the exact record, tenant, class, or relevant business scope.
- [ ] Safe search results are not used as sole proof of correct authorization.
- [ ] Semgrep/CodeQL findings include data paths and evidence; cross-file/framework analysis limitations are documented.
- [ ] Regression tests exist with special-character data and A/B test accounts; if DAST is used, scope is approved and results are sanitized.
- [ ] CI/CD ties results to code version, ruleset, and build; does not report "pass" for unanalyzed code.
- [ ] Recorded assignee, triage conclusion, remediation, and retest results.

**Key takeaway:** To understand a SAST alert in Spring, follow the **data value** across Controller, Service, and Repository, identify **source – propagation – sink – controls**, and distinguish **query safety** from **proper access control**. Combining Semgrep/CodeQL, authorization tests, and DAST/API verification in an authorized environment turns static alerts into well-founded security conclusions.
