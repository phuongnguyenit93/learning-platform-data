# Remediate One Vulnerability, Add Regression Tests, and Rescan

A SAST tool flags a potential **SQL injection** risk in Java code using `JdbcTemplate`. The developer replaces the concatenated SQL string with a parameterized query, reruns unit tests, and sees green results. Can the finding be closed yet? **Not necessarily.** If tests supply only valid input, the patch may preserve functional behavior while failing to prove request data cannot alter SQL syntax. If the next scan stays silent because a directory was excluded, "zero remaining alerts" is not proof the vulnerability was fixed.

The hands-on exercise **"Remediate One Vulnerability, Add Regression Tests, and Rescan"** belongs to the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module. Using a simple, reproducible SQL injection scenario with synthetic data in a **Spring Boot + JdbcTemplate + H2** application, it walks through the complete lifecycle:

**Detect → verify → reproduce via a failing test → fix root cause → add regression → rerun SAST/DAST → correlate evidence → decide finding closure.**

We use:

- **Semgrep:** a local heuristic rule to spot direct SQL string concatenation at `JdbcTemplate.query` call sites.
- **CodeQL:** data-flow analysis from HTTP input to database sink where queries/models apply, alongside checking source extraction health.
- **JUnit 5 + Spring MockMvc:** a regression suite with **positive, negative, and invalid-setup controls**, serving as the primary verification evidence in this example.
- **OWASP ZAP:** passive DAST checks against the running lab app; reporting only what was genuinely observed, **never claiming ZAP Baseline proves full SQL injection absence**.
- **CI/CD:** tying tests, scanner health, findings, retests, and evidence into an auditable quality gate.

**After this lesson, you can:**

1. Read a SAST finding without automatically equating severity/confidence with a confirmed vulnerability.
2. Create an **isolated lab with synthetic data and authorized test scope**.
3. Prove the SQL injection case inside that lab using a **red** test.
4. Identify the root cause as concatenating untrusted data into SQL syntax.
5. Remediate properly with **parameter binding**, avoiding blacklists or manual escaping.
6. Build regression tests covering valid inputs, inputs carrying SQL syntax significance, missing inputs, and application build identity.
7. Rescan with Semgrep and CodeQL, comparing **target/rule/query coverage** rather than alert counts alone.
8. Run a ZAP Baseline/passive smoke test on authorized staging/lab and understand its limits.
9. Define **FIX_CANDIDATE**, **FIXED_VERIFIED**, **SCAN_INCOMPLETE**, and **REOPEN** criteria.
10. Submit a report containing before–after evidence, scan provenance, false-positive handling, and unmeasured risks.

> **Safety scope:** Test only against the sample app, in-memory H2 database, and authorized targets. Inputs illustrating SQL injection **are sent solely via MockMvc to the lab**. Never use these examples to query real databases or third-party systems; never run active ZAP scans against production. Commands below are learner instructions, **not claims that an environment has already been executed or scanners have produced results**.

## 1. Problem Statement and Completion Criteria

**User story:** A product-search-by-name API constructs a SQL query via string concatenation. A user could pass a value containing SQL syntax characters and alter the query predicate. The team must fix the root cause, prove the outcome via regression tests and rescans, and retain a CI/CD-ready report.

### Inputs

- A lab Spring Boot application exposing `GET /api/products?name=...`.
- An H2 database containing two synthetic products, `ALPHA` and `BETA`.
- Vulnerable query code in `ProductRepository`.
- A JUnit/MockMvc test suite to verify actual behavior.
- A local Semgrep ruleset, plus CodeQL CLI/query suite if provisioned.
- A ZAP container or approved ZAP instance for passive inspection.
- A finding/evidence ledger template to compare before and after the fix.

### Expected outputs

| Output | Mandatory evidence |
|---|---|
| Vulnerability baseline confirmed | Test case runs **FAIL before fix** against synthetic DB, clear reason |
| Root-cause analysis | Shows data from `@RequestParam` entering SQL syntax |
| Patch | Query uses placeholder and bind parameter |
| Regression suite | Positive/negative/invalid-input cases run **PASS after fix** |
| SAST retest | Semgrep/CodeQL run on new commit with intact file/rule/query coverage |
| DAST smoke | ZAP sees running app, passive report restricted, limits stated accurately |
| Security decision | `FIXED_VERIFIED` only when evidence/health are valid |
| Audit trail | Before/after commit/digest, tool versions, test IDs, owner, timestamps |

**Cannot be considered complete** if code was patched without testing, CI appears green while tests never executed, or closure relies solely on a ZAP Baseline report having zero SQLi alerts.

## 2. Overall Lab Flow: Red → Green → Rescan → Review

```mermaid
flowchart TD
    A["Lab and synthetic H2 data"] --> B["Isolate one SQL injection flaw"]
    B --> C["Write test encoding the invariant"]
    C --> D["Run baseline: test FAILS as expected"]
    D --> E["Inspect source–sink and scanner evidence"]
    E --> F["Fix using parameter binding"]
    F --> G["Rerun regression: PASS"]
    G --> H["Semgrep + CodeQL rescan"]
    H --> I["Scoped ZAP passive smoke"]
    I --> J{"Build/coverage/report all valid?"}
    J -->|No| K["SCAN_INCOMPLETE / REOPEN"]
    J -->|Yes| L["Triage findings and review residual risks"]
    L --> M{"Invariant verified?"}
    M -->|No| N["NEEDS_VERIFICATION"]
    M -->|Yes| O["FIXED_VERIFIED + store evidence"]
```

### Why must the test fail **before** the fix?

If a test is written only **after patching** and always passes, it might lack the sensitivity to catch the original flaw again. Red→green evidence proves **the exact same test** distinguishes the faulty version from the fixed version under unchanged fixtures and expected behavior.

**Yet red→green alone is insufficient:** if a test passes because the route became unreachable or data was not seeded, false confidence arises. That is why the exercise adds **ALLOW controls** and health verification.

## 3. Environment Boundaries and Authorization

This lesson picks a **read-only** API to avoid business side effects. It needs no real accounts, no production database, and no active scans against shared services.

| Asset | In scope | Out of scope |
|---|---|---|
| Source | Self-created Spring Boot lab or approved repo | Other repositories |
| Database | In-memory H2 with `ALPHA`/`BETA` | Customer databases |
| Test runner | JUnit/MockMvc on developer machine or CI sandbox | Direct HTTP tests against production |
| API | `/api/products` in origin-verified lab | Endpoints outside lab |
| Semgrep/CodeQL | Only approved source snapshot and rules/query suite | Unauthorized code/secret fetching |
| ZAP | Baseline/passive scan on scoped staging/lab | Active attacks against production |
| Evidence | Sanitized summary + restricted raw artifacts | Raw cookies, PII, or keys in public PRs |

### Safety invariant

> Whether tests FAIL or PASS, no data outside the `products` fixture is read/modified, no requests leave the approved origin, no secrets are disclosed, and every run is repeatable from identical inputs.

If the environment cannot uphold those conditions, **stop at source/test-harness analysis** and log the blocker. Never widen scan scope just to "get enough evidence" at any cost.

## 4. Tools and Explicit Assumptions

To follow along, the lesson assumes learners have:

- **JDK 17 or a JDK version compatible with the pinned Spring Boot** in the lab.
- Spring Boot with Web, JDBC, H2, and Starter Test dependencies; Maven Wrapper `mvnw`.
- Maven build and JUnit 5.
- Semgrep CLI from an approved source, with a local YAML rule.
- Approved CodeQL CLI/bundle if practicing the advanced portion.
- Docker/ZAP or an authorized ZAP instance to run the DAST portion.
- Access to read scanner reports in restricted storage.
- A staging/lab origin and valid test account/authorization.

**Never claim a tool version is "latest."** Record real `java -version`, `./mvnw -version`, `semgrep --version`, `codeql version`, and ZAP image digest during actual execution. This lesson does not download or auto-upgrade tools.

### Note on runnability

The Java/SQL/YAML files below form a **fairly complete illustrative lab project**, not direct edits inside the user's workspace. You must create a **separate lab project** using your organization's supported Spring Boot template, add the dependencies below, and place the files properly. Copy code only in authorized environments; **never ship seed data, H2, or the vulnerable repository to production**.

## 5. Lab Project Structure

```text
product-security-lab/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/wrapper/...                 # generated by project scaffold
├── src/main/java/lab/
│   ├── LabApplication.java
│   ├── Product.java
│   ├── ProductRepository.java
│   └── ProductController.java
├── src/main/resources/
│   ├── application.properties
│   ├── schema.sql
│   ├── data.sql
│   └── static/index.html
├── src/test/java/lab/
│   └── ProductQuerySecurityIT.java
└── rules/
    └── sql-concat.yaml
```

**Important point:** all files above exist purely as an **in-lesson structure** for learners to build a fresh project. The documentation author does **not create or modify** any lab files inside the assigned repository.

### Dependencies in `pom.xml`

Assuming the project already declares an approved `spring-boot-starter-parent` version and compatible Java compiler config, `<dependencies>` requires:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Dependency versions are managed by the project's pinned Spring Boot BOM. This is a **`pom.xml` fragment**, not a full POM file; use your organization's Maven scaffold without assuming existing real projects already bundle these dependencies.

## 6. In-Memory-Only Lab Configuration

Inside the **dedicated practice project**, create `src/main/resources/application.properties`:

```properties
# FOR H2 LAB USE ONLY; never copy into production config.
server.address=127.0.0.1
server.port=8080

spring.datasource.url=jdbc:h2:mem:product_lab;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=
spring.sql.init.mode=always

# Keep debug SQL logging off to avoid logging sensitive inputs.
spring.jpa.show-sql=false
```

**Constraint:** `server.address=127.0.0.1` restricts access to loopback on the host machine. If running a separate Docker container as ZAP scanner, the container may not reach host loopback; never "fix" this by binding `0.0.0.0` on a shared network. Use a controlled **isolated Docker network** or a local ZAP desktop proxy with explicit scope.

### Seed schema in `schema.sql`

```sql
DROP TABLE IF EXISTS products;

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

### Seed data in `data.sql`

```sql
INSERT INTO products (id, name) VALUES (1, 'ALPHA');
INSERT INTO products (id, name) VALUES (2, 'BETA');
```

**All data is synthetic.** In-memory data reinitializes on lab app startup. This lesson needs no user identities/tenants because it focuses on **one SQL injection flaw**; do not infer from this that authorization/BOLA was tested.

## 7. Minimal Spring Boot Application

`src/main/java/lab/LabApplication.java`:

```java
package lab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LabApplication {
    public static void main(String[] args) {
        SpringApplication.run(LabApplication.class, args);
    }
}
```

`src/main/java/lab/Product.java`:

```java
package lab;

public record Product(long id, String name) {}
```

`src/main/java/lab/ProductController.java`:

```java
package lab;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/products")
public class ProductController {
    private final ProductRepository repository;

    public ProductController(ProductRepository repository) {
        this.repository = repository;
    }

    @GetMapping
    public List<Product> findByName(@RequestParam String name) {
        return repository.findByName(name);
    }
}
```

### A discoverable link for the ZAP spider

For API-only projects, ZAP's traditional spider may not discover `/api/products` starting solely from `/`. In the lab, `src/main/resources/static/index.html` provides a **read-only** link:

```html
<!doctype html>
<html lang="en">
<head><meta charset="UTF-8"><title>Product Security Lab</title></head>
<body>
  <main>
    <h1>Isolated product lab</h1>
    <a href="/api/products?name=ALPHA">Find product ALPHA</a>
  </main>
</body>
</html>
```

The link supports **discovery**, not proof that ZAP executed SQL injection checks. Never add real logout/delete/payment links just to "boost coverage."

## 8. Vulnerable Version: Concatenating Request Data into SQL

`src/main/java/lab/ProductRepository.java` — **INTENTIONALLY VULNERABLE VERSION, LAB USE ONLY**:

```java
package lab;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRepository {
    private final JdbcTemplate jdbc;

    public ProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Product> findByName(String name) {
        return jdbc.query(
            "SELECT id, name FROM products WHERE name = '" + name +
            "' ORDER BY id",
            (rs, rowNum) ->
                new Product(rs.getLong("id"), rs.getString("name"))
        );
    }
}
```

### Data flow path

```mermaid
flowchart LR
    A["HTTP ?name=..."] --> B["Controller @RequestParam"]
    B --> C["ProductRepository.findByName"]
    C --> D["Java string concatenation"]
    D --> E["JdbcTemplate.query SQL string"]
    E --> F["H2 SQL parser"]
```

**Violated trust boundary:** the value from an HTTP query parameter is concatenated directly into **SQL syntax**. Regardless of the variable name `name` or benign intent of the caller, the server cannot assume input is trusted SQL syntax.

### Why is this a design flaw?

In SQL, quotes and boolean operators carry syntactic meaning. If untrusted values are merged into the statement string, those values can turn from **data to compare against** into **part of the command itself**.

Fix objective: keep the SQL statement **fixed**, passing `name` as a separate **bind parameter**.

## 9. Writing the Security Invariant Before Testing

**Lab invariant:**

> `GET /api/products?name=X` returns only products whose name **equals exact string X**, without letting input X alter the SQL predicate. Invalid/unmatched inputs return an empty list or validation error per contract, never unrequested products.

Three test groups:

| ID | Input | Expected |
|---|---|---|
| `LAB-ALLOW-01` | `ALPHA` | Exactly one ALPHA product |
| `LAB-ALLOW-02` | `BETA` | Exactly one BETA product |
| `LAB-NEG-01` | `missing' OR '1'='1` | Empty list; does not expose ALPHA/BETA |
| `LAB-NEG-02` | `O'Neil` | Empty list; does not return 500 due to SQL syntax |
| `LAB-FAIL-01` | Missing `name` parameter | HTTP 400 from Spring request validation |
| `LAB-HEALTH-01` | Verify app context and seed fixture | App ready, both rows present |

These are **test-suite inputs for the H2 lab only**, not instructions to attack unauthorized databases. **Never pull real row IDs/names** or run queries against real users.

### What does `LAB-NEG-01` prove?

On the buggy repository, the concatenated string makes the `WHERE` predicate evaluate true across multiple rows, causing the test to fail. On the fixed repository, the string is treated as **an intact comparison value**, matching neither synthetic product.

It proves the **invariant along the tested code path**, not that every query/endpoint across the entire app is free of SQL injection.

## 10. JUnit/MockMvc: Test Must Turn Red on the Vulnerable Version

`src/test/java/lab/ProductQuerySecurityIT.java`:

```java
package lab;

import static org.hamcrest.Matchers.hasSize;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ProductQuerySecurityIT {
    @Autowired
    MockMvc mvc;

    @Test
    void allowExactNameAlpha() throws Exception {
        mvc.perform(get("/api/products").param("name", "ALPHA"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(1)))
           .andExpect(jsonPath("$[0].name").value("ALPHA"));
    }

    @Test
    void allowExactNameBeta() throws Exception {
        mvc.perform(get("/api/products").param("name", "BETA"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(1)))
           .andExpect(jsonPath("$[0].name").value("BETA"));
    }

    @Test
    void inputCannotChangeSqlPredicate() throws Exception {
        // LAB ONLY: runs solely via MockMvc against H2 memory fixture.
        mvc.perform(get("/api/products")
             .param("name", "missing' OR '1'='1"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(0)));
    }

    @Test
    void apostropheIsHandledAsData() throws Exception {
        mvc.perform(get("/api/products").param("name", "O'Neil"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(0)));
    }

    @Test
    void missingNameIsRejected() throws Exception {
        mvc.perform(get("/api/products"))
           .andExpect(status().isBadRequest());
    }
}
```

### Expected behavior **before the fix**

- `allowExactNameAlpha` / `Beta` expected to PASS.
- `inputCannotChangeSqlPredicate` expected to **FAIL** because unrequested rows return.
- `apostropheIsHandledAsData` may **FAIL** due to SQL syntax exception/HTTP 5xx.
- `missingNameIsRejected` expected to PASS when `@RequestParam` is required.

**Do not hardcode an "expected failure count"** because framework/H2 error behavior can vary across versions. What matters is evidence that **at least the security test catches the flawed behavior**, health/normal-input tests remain intact, and every failure is inspected rather than swallowed.

### Running in the Maven lab project

```bash
# Linux/macOS in the lab project with Maven Wrapper created:
./mvnw -B -Dtest=ProductQuerySecurityIT test

# Windows PowerShell can run:
# .\mvnw.cmd -B -Dtest=ProductQuerySecurityIT test
```

**Do not pass `-DskipTests` in this step.** Failing before the fix is expected baseline evidence; never skip tests just because CI is red.

## 11. Baseline Evidence: Failing for the Right Reason or Failing Due to Environment?

A red test can fail for many reasons: unseeded H2, app failing to boot, broken classpath, bad matcher, or a real vulnerability. Classify before asserting a finding.

### Distinction checklist

| Observation | What it proves | Required action |
|---|---|---|
| `ALPHA` returns exactly one row | Controller/DB fixture works | Keep as ALLOW control |
| Special input returns multiple rows | Sign the predicate was altered | Check SQL construction and fixtures |
| Quoted input causes HTTP 500 | Query parser likely broke on input | Check source; do not call SQLi confirmed from 500 alone |
| Every test returns 500 | Lab setup failed | Fix environment before triage |
| Test class not found | Maven test discovery skipped | Fix build/test runner config |
| Test ran under wrong profile | May be hitting wrong DB | **Stop**, verify H2-only |
| Test returns 404 | Route/Controller not loaded | Do not mark security PASS/FAIL |
| Only a subset of tests ran | Insufficient coverage | Check logs and expected test IDs |

### Measuring a "proper red"

1. Confirm database contains only `ALPHA/BETA`.
2. Confirm `LAB-ALLOW-01` and `LAB-ALLOW-02` PASS.
3. `LAB-NEG-01` must catch an **invariant violation**.
4. Read the exact failing assertion and request input used.
5. Confirm query code performs direct string concatenation.
6. Record source commit/file path and JDK/Boot/H2 versions.
7. **Never** capture raw SQL containing real data; the lab holds synthetic fixtures only.
8. Stamp status `BASELINE_REPRODUCED` if and only if evidence is complete.

### Baseline evidence template

```yaml
exercise: SAST-DAST-FIX-008
phase: BEFORE_FIX
source_ref: "lab-commit-vulnerable"
db: "H2 memory / synthetic products"
test:
  id: LAB-NEG-01
  expected: "zero matched products"
  observed: "TO_RECORD_FROM_ACTUAL_RUN"
  status: "TO_RECORD_FROM_ACTUAL_RUN"
allow_controls:
  alpha: "TO_RECORD"
  beta: "TO_RECORD"
environment_health: "TO_VERIFY"
evidence_ref: "restricted-lab-run-id"
```

Never fill in `FAIL`/`PASS` before actually running. `TO_RECORD` placeholders exist deliberately so learners populate them from logs.

## 12. Root-Cause Reading at Source Level: Never Patch Symptoms

Data-flow breakdown:

1. **Source:** HTTP query parameter `name` controlled by the client.
2. **Entry:** `ProductController.findByName`.
3. **Dataflow:** `ProductRepository.findByName(name)`.
4. **Unsafe operation:** Java string concatenation places `name` into SQL.
5. **Sink:** `JdbcTemplate.query` passes the assembled SQL string to H2.
6. **Missing control:** parameter binding; the SQL parser cannot tell trusted structure apart at the concatenation point.
7. **Lab impact:** query returns products outside exact-match semantics.
8. **Fix boundary:** keep the SQL string constant, binding `name` as a single parameter.

### Flawed "quick fixes"

- **Blocking quote characters** in input: can break valid data like `O'Neil` and fails to guarantee blocking all injection variants.
- **Allowing letters only via regex**: may suit a specific business field yet **does not replace parameterization**, especially for names containing punctuation/diacritics.
- **Manual quote escaping**: brittle across SQL dialects and easily misses contexts.
- **Hiding the API in the frontend**: clients can still dispatch HTTP requests.
- **Enabling a WAF**: provides defense in depth without fixing the server-side root cause.
- **Changing test expectation to 2 rows**: legalizes broken behavior.
- **Deleting the failing test**: discards the regression guardrail.
- **Suppressing Semgrep/CodeQL rules**: drops dashboard alert counts while leaving code vulnerable.

**The proper fix here is parameter binding**, not filtering or rejecting inputs that break the query.

## 13. Pre-Fix Semgrep: Fast Pattern Check with Explicit Limits

Semgrep can help detect SQL concatenation. To illustrate the check cleanly, create **a lab-only heuristic rule**, without pretending it is a comprehensive SQL injection detector.

`rules/sql-concat.yaml`:

```yaml
rules:
  - id: lab.jdbc-template-concat
    languages: [java]
    severity: ERROR
    message: "String concatenation detected in JdbcTemplate.query SQL argument; review input and parameter binding."
    patterns:
      - pattern: $JDBC.query($LEFT + $RIGHT, ...)
```

### Why this rule is useful yet insufficient

- It targets SQL arguments **written as direct concatenation expressions** inside `query(...)`.
- It can false-positive on **constant-only concatenation**.
- It can miss SQL assembled in a variable/helper before passing to `query`.
- It does not prove `$RIGHT` is attacker-controlled.
- It does not cover all ORMs, named queries, native queries, or stored procedures.
- Semgrep parser/version and pattern semantics affect matching, so **test the rule directly** against fixtures.

### Scan command in the lab project

```bash
# Run in the lab project with an approved Semgrep CLI available.
semgrep --version

semgrep scan \
  --config ./rules/sql-concat.yaml \
  --json --output restricted-semgrep-before.json \
  ./src/main/java
```

**Learning expectation:** the rule should detect the concatenated query expression in the vulnerable source when grammar and tool version align. If it does not match, check rule loading, selected targets, parse errors, and patterns first; never declare vulnerable code safe.

### How to turn a rule into a gate

- Test positive fixture using the vulnerable `ProductRepository`.
- Test negative fixture using the parameterized version (in the lab or a dedicated rule test suite).
- Require rule coverage across mandatory source targets.
- Enable `--error` to exit non-zero on matching findings only after rule tests pass.
- Document false positives and limitations in rule metadata.
- Never replace CodeQL taint analysis or code review with this heuristic rule.

## 14. Pre-Fix CodeQL: Tracing Source-to-Sink When Models Support It

CodeQL can trace **dataflow** from HTTP inputs to SQL sinks in Java/Kotlin. Still, **never promise** every version/query suite will always flag an example: verify models for Spring controllers, `JdbcTemplate`, query packs, build/extraction, and rule selection.

### Procedure

1. Pin the CodeQL CLI/bundle and approved query suite or pack revision.
2. Confirm Java module `lab` is extracted by the database extractor.
3. Create the database on the **vulnerable baseline commit**.
4. Run mandatory approved Java security queries/suites.
5. Check query execution errors/timeouts and SARIF integrity.
6. If findings appear, read the **source → sink path**, distinguishing Java concatenation from placeholders.
7. If no finding appears, record **"CodeQL did not detect under executed suite/profile"**, never labeling another finding `FALSE_POSITIVE`.
8. Use the red JUnit test to prove runtime behavior in the lab regardless of CodeQL alert count.

### Illustrative command example

```bash
# POSIX shell in the lab where Maven Wrapper is present.
codeql version

codeql database create codeql-db-before \
  --language=java-kotlin \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze codeql-db-before codeql/java-queries \
  --format=sarif-latest \
  --output=restricted-codeql-before.sarif
```

Commands run only if the environment's CLI/query pack/Java build are installed and authorized. In Windows PowerShell, line-continuation syntax differs and build commands may invoke `mvnw.cmd`. CodeQL also supports multiple build/extraction modes; **never switch modes arbitrarily and compare findings as an identical measurement**.

### What to retain

```text
CodeQL baseline evidence:
  codeql_cli_version
  query_pack/suite_version
  database build/extraction logs
  required Java source inventory
  executed queries / errors / timeouts
  original SARIF (restricted)
  source-to-sink paths if found
  normalized candidate findings
```

**If CodeQL reports nothing:** that is a detector evidence limitation, not refutation of the red test and verified string concatenation. Log any custom model/query gaps if services use specialized helpers.

## 15. Distinguishing Three Initial Types of Evidence

| Source | Proves | Does NOT prove alone |
|---|---|---|
| **JUnit red** | Lab API violates exact-match invariant against fixture | Every SQLi case across the whole project |
| **Semgrep heuristic alert** | Query argument contains a concatenation expression | Input is definitely attacker-controlled or exploitable |
| **CodeQL dataflow** | Source-to-sink path modeled under matching query suite | Production runtime has all exploit conditions |
| **ZAP passive report** | Observed HTTP headers/cookies/responses for crawled paths | SQL injection comprehensively found or absent |
| **Source review** | Identifies untrusted data concatenated into SQL syntax | Patch deployed and regression PASS |

The **confirmed-in-lab** verdict rests on **source + fixture reproduction matching the invariant**. On external systems, corresponding owner, scope, synthetic data, and security testing authorization are required.

## 16. Minimal Patch: Replacing String Concatenation with a Bind Parameter

**Replace only `findByName` in `ProductRepository`** with the following version:

```java
package lab;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRepository {
    private final JdbcTemplate jdbc;

    public ProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Product> findByName(String name) {
        // SQL statement is fixed; the request value is bound as data.
        return jdbc.query(
            "SELECT id, name FROM products WHERE name = ? ORDER BY id",
            (rs, rowNum) ->
                new Product(rs.getLong("id"), rs.getString("name")),
            name
        );
    }
}
```

### What changed?

| Before fix | After fix |
|---|---|
| SQL syntax contained `+ name +` expression | Fixed SQL text with `?` placeholder |
| Database parser read text injected via HTTP input | JDBC binds `name` as a predicate value |
| Quotes inside `name` could break SQL statements | Quotes are treated as literal string value |
| Input could cause predicate to return extra out-of-contract rows | Input only compares against `products.name` |
| Semgrep heuristic expected to flag direct concat | No direct concat remains at `JdbcTemplate.query` call site |

In Spring `JdbcTemplate`, the `query(String sql, RowMapper<T> rowMapper, Object... args)` overload accepts bind parameters after the mapper. As a result, `name` is separated from SQL statement structure.

**Note:** If a real application lets users pick table names, columns, or `ORDER BY` targets, `?` placeholders **cannot substitute a SQL identifier**; use a server-side allowlist mapping onto fixed server-chosen identifiers. In this lab, only the **value of `name`** is user input.

## 17. Why This Patch Remediates the Root Cause

A sound remediation addresses:

1. **Input source:** the HTTP caller controls `name`.
2. **Trust boundary:** the Java server must treat that value as untrusted data.
3. **Sink:** JDBC sends the statement to the SQL parser.
4. **Prior flaw:** concatenating input into the **statement string** prior to parsing.
5. **New control:** immutable SQL syntax with driver-handled binding.
6. **Expected contract:** exact-name comparison unaltered by input.
7. **Other effects:** response never leaks non-matching products.
8. **Verification:** identical regression suite fails before fix, passes after fix.
9. **Coverage:** only methods/queries using this pattern are covered; other sinks must be audited individually.

### Checking secondary paths as well

If the controller exposes another API calling a raw SQL helper, fixing `findByName` does not secure the whole repository. Watch for paths such as:

- `JdbcTemplate.execute(String)` using user-influenced SQL.
- Direct JDBC `Statement.executeQuery(String)`.
- JPA `createNativeQuery` with string concatenation.
- Dynamic SQL builders inside internal wrappers.
- Other URL/JSON fields flowing into SQL syntax.
- `LIKE`, `IN`, `ORDER BY`, or table names built from user input.

Avoid unsolicited broad refactors beyond exercise scope. In real projects, open targeted remediation tasks or dedicated code reviews for additional sinks discovered.

## 18. Rerunning Regression: Green Only When All Invariants Hold

After patching, rerun **the exact same test suite** from Section 10 against the same H2 database and expected behaviors:

```bash
./mvnw -B -Dtest=ProductQuerySecurityIT test
```

### Expected behavior after fix

| Test | Valid outcome | Meaning |
|---|---|---|
| `allowExactNameAlpha` | PASS | Core functionality intact |
| `allowExactNameBeta` | PASS | Not merely hardcoded to one value |
| `inputCannotChangeSqlPredicate` | PASS | SQL syntax string treated strictly as data |
| `apostropheIsHandledAsData` | PASS | Normal apostrophes cause no query error |
| `missingNameIsRejected` | PASS | Validation contract remains clear |
| App/H2 health | PASS | Test not green falsely due to dead app/DB |

**Never report "5/5 PASS" without executing it.** These are expected outcomes per example logic; real evidence must come from actual JUnit output on the created project.

### Tests can still fail for unrelated reasons

- H2 dependency missing from classpath.
- `schema.sql` or `data.sql` failed to load.
- Test package not scanned properly by Spring.
- Wrong profile active or pointing at a non-lab database.
- Maven Wrapper missing execute permissions on Linux.
- Test class name/`-Dtest` filter causing Maven to skip the intended test.
- Runtime Java version incompatible with project scaffold.

**On environment failure:** retain status `TEST_BLOCKED`/`SCAN_INCOMPLETE`; never assume code is fixed or unfixed based on an aborted job alone.

## 19. Strengthening the Regression Suite Safely

A single special-string test can miss behavior shifts. Expand **in line with the contract** without adding harmful payloads.

### Additional test matrix

| Case | Idea | Expected |
|---|---|---|
| `LAB-NEG-03` | Nonexistent names with spaces or Unicode characters | Empty list |
| `LAB-NEG-04` | Name containing a single quote `O'Neil` | No HTTP 500 from SQL syntax |
| `LAB-NEG-05` | Name resembling SQL wildcard `%` | Under exact match, does not behave as LIKE wildcard |
| `LAB-NEG-06` | Long input within contract bounds | No crash/leak; validated per policy |
| `LAB-ALLOW-03` | Name matching a synthetic row | Exact row, matching id/name |
| `LAB-FAIL-02` | Missing `name` | HTTP 400, query not executed |
| `LAB-MONITOR-01` | Logs contain no sensitive inputs | Canary log test leaks no tokens |
| `LAB-SCOPE-01` | Database strictly H2 lab | No external database calls |

### Should `name` length be bounded?

Yes if the business contract calls for it, though **length validation does not replace SQL binding**. An app may reject overly long values with HTTP 400 while still binding all valid inputs safely.

### What should be tested at which layer?

- **Repository integration test:** uses real queries against H2 to verify binding.
- **Controller/MockMvc test:** verifies HTTP mapping, validation, and JSON responses.
- **Static rule fixture:** proves the Semgrep rule catches the vulnerable form and stays silent on the fixed form.
- **CodeQL database/query:** confirms extractor/query suite health and traces source–sink paths when supported.
- **DAST passive:** confirms app availability and inspects HTTP headers/cookies or errors under the chosen mode.

Do not cram everything into one test. **Overly composite tests** fail due to network/browser noise and obscure root causes.

## 20. Rescanning with Semgrep: Compare Both Detector Health and Finding State

Against the patched source, use the **same Semgrep CLI/ruleset/config/target** as baseline when proving a fix:

```bash
semgrep --version

semgrep scan \
  --config ./rules/sql-concat.yaml \
  --json --output restricted-semgrep-after.json \
  ./src/main/java
```

### Fields to compare

| Field | Baseline | After fix |
|---|---|---|
| Source commit | `vulnerable-ref` | `patched-ref` |
| Semgrep CLI/version | Record actual | Keep equivalent if possible |
| Rule revision | `lab.jdbc-template-concat` ref | **Identical rule ref** |
| Target scope | `./src/main/java` | **Identical scope** |
| Parse errors | Record actual | No critical regressions |
| Rule loaded | Confirmed | Confirmed |
| Finding in `ProductRepository` | Expected heuristic match | Expected no direct concat |
| Other findings | Retained for triage | Never auto-delete/suppress |
| Test suite | Red before fix | Green after fix |

### Explaining why an alert disappeared

**Valid:** the rule remained loaded, the source was still scanned, the patch eliminated SQL concatenation, and tests proved input cannot alter the predicate.

**Insufficient:** `results: []` without checking whether files were excluded or rules disabled. **Zero findings holds value only alongside scan health.**

### If Semgrep still reports

- Is another SQL concatenation unpatched?
- Did the heuristic rule match constant-only concatenation?
- Was `ProductRepository` edited improperly?
- Does the scanned source artifact/branch match the patch?
- Did a new rule introduce another ID/severity?
- Does the alert point to a different `$JDBC.query(...)` call?

Move to `NEEDS_VERIFICATION`; never `IGNORE` or downgrade severity just to get green.

## 21. Rescanning with CodeQL: Database Must Reflect the Patched Commit

Never reuse a **database extracted from the vulnerable commit** to evaluate a new patch. Rebuild the database on the **patched source ref**, keeping the same query suite/CLI whenever possible:

```bash
codeql database create codeql-db-after \
  --language=java-kotlin \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze codeql-db-after codeql/java-queries \
  --format=sarif-latest \
  --output=restricted-codeql-after.sarif
```

### Why `after = 0 alerts` cannot stand alone

- The original CodeQL query suite might not detect this pattern.
- The build command could skip a module via caching/skip flags.
- Query packs/rules may have changed between runs.
- A SARIF parser failure could drop `results` from the dashboard.
- A finding could vanish due to model/sink changes rather than source parameterization.
- Scanners might look clean while regression tests still FAIL — investigate rather than bending tests to match tool output.

### Structured comparison

```yaml
# Illustrative internal schema; populate with real observations when run.
codeql_retest:
  before_source_ref: vulnerable-lab-commit
  after_source_ref: patched-lab-commit
  cli_version: RECORD_REAL_VALUE
  query_pack_ref: RECORD_REAL_VALUE
  required_source_files:
    - src/main/java/lab/ProductController.java
    - src/main/java/lab/ProductRepository.java
  before_database_health: TO_VERIFY
  after_database_health: TO_VERIFY
  before_alert_ref: OPTIONAL_IF_DETECTED
  after_alert_ref: OPTIONAL_IF_DETECTED
  source_to_sink_review: PENDING
  regression_test: PENDING
  decision: NOT_EVALUATED
```

**If there was no pre-fix CodeQL finding, there is no "CodeQL finding to close."** Document this explicitly as a **detector gap or not detected within suite**, anchoring remediation verification on code/test evidence.

## 22. DAST with ZAP: What Goal Does Baseline/Passive Serve?

**OWASP ZAP Baseline Scan** runs a time-bounded spider and passive analysis over requests/responses ZAP observes. It is helpful to confirm a running web app is reachable, whether response headers/cookies changed, or whether passive warnings arise. **It does not send active SQL injection probes like an active scanner**, so never use a Baseline `0 SQLi` report to declare SQLi `FIXED_VERIFIED`.

### Three clearly separated checks

1. **Primary regression:** JUnit/MockMvc + H2 proves `name` cannot alter the SQL predicate.
2. **SAST review:** Semgrep/CodeQL checks code paths and detector/rule coverage.
3. **DAST passive smoke:** ZAP inspects scoped lab traffic/runtime; triage any other alerts surfaced.

**Never treat `1+2+3` as "100% comprehensive."** Testing one SQLi endpoint answers nothing about CORS, BOLA, CSRF, XSS, or business logic on other endpoints.

### Illustrative ZAP Baseline command

```bash
# Docker Desktop example; USE ONLY in an authorized lab/staging setup.
# First verify target URL is safely reachable from the container.
# Create restricted-reports with tight permissions beforehand.
docker run --rm \
  -v "$(pwd)/restricted-reports:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t http://host.docker.internal:8080/ \
  -m 1 \
  -r passive-after.html \
  -J passive-after.json
```

**Critical conditions:**

- `host.docker.internal` typically works on Docker Desktop, **not uniformly across all Linux/CI setups**. Verify Docker→host networking and `server.address` inside an **isolated lab**; never bind the app to public networks just to make scanning convenient.
- Tag `stable` is for training illustration. Production CI **pins image digests and records add-on inventories**.
- Never upload raw `passive-after.html`/`json` to public PR artifacts: they can expose URLs/parameter values, headers, or data.
- Baseline may return **exit 2 on WARN**, or exit 1 on configured FAIL. Exit 3 denotes other errors; interpret per version/docs and scan health rather than calling every non-zero exit "scan failed due to SQLi."
- `/api/products` must be discovered by the spider via `/index.html` links or approved seed requests. Seeing only `/` means **discovery incomplete**.
- **Spidering still sends real HTTP requests.** Unless the target is a read-only lab app, configure proper Context/URL restrictions and approvals.
- Never toggle ZAP Full Scan or active API mode just to "scan for SQLi so the report feels complete."

### Seeing no SQLi in ZAP Baseline is expected

ZAP Baseline generally performs no active SQLi attacks. Both **before** and **after** patching, passive reports will likely show zero SQLi alerts. That is **not a culpable false negative** for a passive scanner lacking the corresponding probe. What matters is stating the **mode's limits** honestly.

## 23. What If DAST Verification of SQLi Is Needed in a Live Environment?

Escalate from MockMvc/integration tests to dynamic SQLi verification only when **explicitly authorized with rollback and isolated data**.

### Tiered safety workflow

| Tier | Check | Risk |
|---|---|---|
| **T0 — Source review** | Inspect SQL statements/binding, Semgrep/CodeQL | Dispatches zero HTTP requests |
| **T1 — MockMvc + H2** | Send significant inputs to in-memory app context | Lab process/fixtures only |
| **T2 — Local integration API** | Call read-only API on created lab instance | Real HTTP; origin must be verified |
| **T3 — Passive ZAP** | Observe HTTP messages/headers/cookies | Spider/traffic still affects target |
| **T4 — Approved active DAST** | Bounded active testing on isolated staging | Creates load/side effects; needs separate approval |

**This lesson stops at T3.** T4 is strictly an AppSec process extension; learners are not expected to launch active probes or pull unapproved software/extensions.

### An anti-pattern

"ZAP reported no SQLi, so crank up active scan strength against production." This is both **flawed evidence logic** and likely violates scope and safety.

**Alternative:** prove the fix via `JdbcTemplate` parameter binding + regression tests. When deployment DAST corroboration is needed, establish **staging isolation, read-only fixtures, target allowlists, run budgets, and approval** beforehand.

## 24. Calling the Lab HTTP API to Inspect Contract Without Exploit Payloads

While the lab app runs on loopback, a **benign normal request** verifies endpoint reachability:

```bash
# POSIX shell; local lab app on 127.0.0.1 only.
curl --silent --show-error \
  --get --data-urlencode "name=ALPHA" \
  http://127.0.0.1:8080/api/products
```

Expected response from the sample project **when build/seed succeed**:

```json
[
  {
    "id": 1,
    "name": "ALPHA"
  }
]
```

**Do not claim the command above was run inside this workspace.** Here the input is strictly an ordinary product name. Tests using SQL syntax characters belong in the **MockMvc/H2 lab** with controlled verification and logging.

### Why not conclude safety from HTTP 200?

HTTP `200` on `ALPHA` proves only **normal functionality**. It does not verify `name` is parameterized. Negative tests and source review are essential. Conversely, if `404/500` occurs because the app failed to start, fix the environment before evaluating security.

## 25. Comparing Before–After Without False Green

A valid **before/after comparison** holds **source scope, ruleset/query suite, test harness, seed data, and scan mode** fixed while evaluating a patch.

### Submission comparison matrix

| Check | Before patch | After patch | Decision |
|---|---|---|---|
| `LAB-ALLOW-01` ALPHA | Expected PASS | Expected PASS | Functionality preserved |
| `LAB-ALLOW-02` BETA | Expected PASS | Expected PASS | Not hardcoded |
| `LAB-NEG-01` SQL condition input | **Expected FAIL** | **Expected PASS** | Red→green signal |
| `LAB-NEG-02` apostrophe | Possible FAIL/5xx | Expected PASS | Data handled verbatim |
| `LAB-FAIL-01` missing parameter | 400 | 400 | Validation unchanged |
| Code inspection | String concatenation | SQL placeholder + bind | Root cause fixed |
| Semgrep heuristic | Expected match | Expected no match | Same rule/target required |
| CodeQL | Suite/model dependent | Suite/model dependent | Compare only if both healthy |
| ZAP Baseline | Passive report | Passive report | Not used to verify SQLi fix |
| Scan inventory | Verified | Must match | No lost sources/routes |
| Report integrity | Parse/sanitize | Parse/sanitize | No suppressed results |
| Deployment correspondence | Vulnerable ref | Patched ref | Exact artifact |

**"Expected" ≠ "Observed."** Learners must fill `Observed` from real output. If Semgrep/CodeQL are absent, never fabricate runs: mark `NOT_RUN` and restrict conclusions to the corresponding test/source scope.

### Four reasons alerts vanish

1. **FIXED:** root cause removed and regression tests pass.
2. **COVERAGE_LOSS:** sources/routes/rules dropped out of scan.
3. **DETECTOR_DRIFT:** query packs/models/rule IDs changed.
4. **REPORTING_ERROR:** parser/normalizer failed to emit findings.

Only the first, backed by mandatory evidence, supports `FIXED_VERIFIED`. The latter three require `SCAN_INCOMPLETE` or `NEEDS_VERIFICATION`.

## 26. Rechecking Tool Health, Not Just Results

### Semgrep

- CLI version/ruleset revision confirmed.
- Mandatory source files `ProductController` and `ProductRepository` selected.
- Zero parser errors or critical skips.
- Rule `lab.jdbc-template-concat` loaded.
- Vulnerable positive fixture still matches when testing the rule.
- Zero false negatives caused by rule config/`--include`.

### CodeQL

- Fresh database built from patched source.
- Correct language and build command/module.
- Query suite/pack versions logged.
- No critical extraction/query failures.
- SARIF parsed alongside codeflow/path references if present.
- Avoid awarding `CodeQL PASS on SQLi` if the suite lacks corresponding models/queries.

### ZAP

- Exact lab origin/deploy digest verified unchanged throughout scan.
- Spider saw `/api/products?name=ALPHA` or valid request evidence exists.
- Zero out-of-allowlist URLs crawled.
- Passive scan completed or timeout logged.
- Report generated/parsed and stored restricted.
- Zero all-404/all-login/`429` noise invalidating coverage.
- Zero unauthorized active scans.

### JUnit

- All expected test IDs present, none skipped/disabled.
- Tests FAILED for the right reason pre-patch.
- Identical test class PASSES on post-patch source.
- H2 fixture seeded and no external datasource used.
- No test retries hiding intermittent errors silently.

## 27. CI/CD Integration: Layering So Tool Errors Are Never Masked

A reliable pipeline can split into:

```mermaid
flowchart TD
    A["PR fix + recorded baseline"] --> B["Build and run JUnit regression"]
    B --> C{"Required regression passes?"}
    C -->|No| X["BLOCK: TEST_FAILURE"]
    C -->|Yes| D["Semgrep with approved local rules"]
    D --> E["CodeQL analysis / query suite"]
    E --> F{"SAST scan integrity?"}
    F -->|No| Y["SCAN_INCOMPLETE"]
    F -->|Yes| G["Authorized staging deployment"]
    G --> H["ZAP passive smoke"]
    H --> I{"DAST scope/coverage/report healthy?"}
    I -->|No| Z["DAST_INCOMPLETE"]
    I -->|Yes| J["Review before-after findings"]
    J --> K{"Fix evidence and policy PASS?"}
    K -->|No| R["NEEDS_VERIFICATION / BLOCK"]
    K -->|Yes| L["FIXED_VERIFIED + release decision"]
```

**Not every PR has to run CodeQL CLI and ZAP if risk-tiered.** Whenever a check belonging to a **required gate** has not run, follow policy: await scheduled runs, require review, or block; never convert missing checks into PASS.

### Recommended pipeline interfaces

| Job | Input/owner | Output |
|---|---|---|
| `regression-tests` | Reviewed source/test fixtures | JUnit report + test IDs |
| `semgrep-scan` | Pinned CLI/rules | Source/rule inventory + findings |
| `codeql-scan` | Pinned CLI/query packs | Database health + SARIF |
| `deploy-lab` | Approved build digest | Isolated staging |
| `zap-passive` | Approved Context/target | Restricted report + crawl health |
| `evidence-normalizer` | Trusted parsers | Canonical finding/gap IDs |
| `policy-gate` | Manifest + approvals | PASS/BLOCK/REVIEW/INCOMPLETE |
| `cleanup` | Fixture IDs | Reset and safety invariant |

If a job collects **reports after a scan failure**, orchestration may allow diagnostic collection; yet the final `policy-gate` must never emit PASS for an incomplete scan.

## 28. Sample GitHub Actions: Prioritizing Runnable Regression

The example below **can run only when** the lab repo is fully scaffolded with Maven Wrapper. It is a **regression job**, never a complete SAST/DAST pipeline.

```yaml
# .github/workflows/sql-regression-lab.yml
name: sql-parameter-binding-regression

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  regression:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout source
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Set up approved JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
          cache: maven

      - name: Run exact security regression test
        run: |
          chmod +x ./mvnw
          ./mvnw -B -Dtest=ProductQuerySecurityIT test
```

### Limitations of this sample

- May require **pinning GitHub Actions by SHA** or using an approved mirror per supply-chain policy; `@v4` is illustrative.
- JDK 17 applies only if matching the Spring Boot scaffold; never assume every app uses JDK 17.
- Does not assume Semgrep/CodeQL/ZAP are installed; never label `Full Security PASS`.
- Omits restricted artifact publication/sanitization.
- Omits approved deployment/digest checks, scanner inventories, and finding policies.
- Never publish artifacts/raw logs holding real tokens.
- Lacks proof here that tests turned **red before the patch**; that evidence comes from the separate baseline run.

### Extending into a CI/CD security gate

Keep responsibilities separate (not necessarily in one workflow):

1. **SAST:** Semgrep with approved rulesets plus CodeQL code-scanning workflows.
2. **Integrity:** verify parser/extractor/rule coverage without swallowing exit failures.
3. **DAST:** ZAP passive against authorized staging once the app is healthy.
4. **Evidence:** before–after snapshots matching test IDs and source/targets.
5. **Policy:** grant `FIXED_VERIFIED` only upon full evidence and authorized review.
6. **Cleanup:** wipe fixtures, protect raw reports, and archive audit metadata.

## 29. Proposed Quality Gate: Never Rely on a Single Zero

| Condition | Status | Handling |
|---|---|---|
| `LAB-NEG-01` still FAILS post-fix | `BLOCK_SECURITY` | Fix code/test, never suppress |
| Test suite failed to execute | `SCAN_INCOMPLETE` | Fix discovery/test runner |
| H2 database lacks right fixtures | `LAB_INVALID` | Stop, reseed safely |
| Semgrep rule failed to load | `SAST_RULE_COVERAGE_GAP` | Never count 0 alerts as good |
| CodeQL database misses `ProductRepository` | `SAST_SOURCE_COVERAGE_GAP` | Fix build extraction |
| ZAP saw only `/` or 404 | `DAST_DISCOVERY_GAP` | Fix target/seed links, no active scan |
| ZAP report failed to parse | `REPORT_UNVERIFIED` | Block publication |
| ZAP passive shows zero SQLi alerts | `EXPECTED_LIMITATION` | Never use as fix proof |
| Other rule flags a new SQLi | `NEEDS_VERIFICATION` | Read source–sink and triage |
| Auth/permissions invalid when ported | `SCOPE_OR_AUTH_FAILURE` | Fix setup before concluding |
| Raw report exposes secrets | `PUBLICATION_BLOCKED` | Restrict access, sanitize |
| Regression + source + scans healthy | `FIXED_VERIFIED_CANDIDATE` | Reviewer signs off within scope |
| Reviewer approves full evidence | `FIXED_VERIFIED` | Close finding, retain regression tests |

Status names are **lesson conventions**, not default exit codes emitted by every tool.

**One run can simultaneously hold a confirmed finding and insufficient coverage.** Preserve **all reasons** rather than letting one badge overwrite data.

## 30. When Semgrep, CodeQL, and ZAP Disagree

### Case A — Semgrep flags, CodeQL stays silent

- Check whether Semgrep correctly flagged direct SQL concatenation.
- Check whether the CodeQL suite runs SQLi queries with matching Spring/`JdbcTemplate` models.
- Check whether the database includes `ProductRepository`.
- Are custom models needed for wrappers?
- JUnit red proving runtime flaws in the lab **cannot be dismissed** solely because CodeQL was silent.

### Case B — CodeQL flags, Semgrep heuristic misses

- SQL is assembled inside a helper or intermediate variable, bypassing the pattern rule.
- CodeQL holds a source-to-sink path.
- Inspect sink/sanitizer/trust boundaries to verify.
- Never broaden a rule into an overly generic pattern assuming every match is a TP.

### Case C — ZAP Baseline flags no SQLi, JUnit red

- **No contradiction.** ZAP Baseline executes no active SQLi probes.
- Keep the JUnit + source verified finding.
- If runtime confirmation beyond MockMvc is needed, run API tests against isolated staging under proper authorization.
- Never assume DAST "disproved the vulnerability."

### Case D — All three report zero post-patch yet regression FAILS

- This is a **regression FAIL**, not Fixed Verified.
- Check whether the patch landed on the right code path and artifact.
- Inspect H2 fixtures and test oracle.
- Check whether static rules/query scope went missing.
- If SQLi is gone yet tests fail over a contract shift, reviewers determine the cause from evidence; **never drop failing regressions to turn the gate green**.

### Case E — A scanner raises an unrelated new finding

Do not blame the patch if the root cause differs. Track a distinct canonical finding, inspect detector/rule versions, and assess release impact. **Never close the original finding based on total alert counts.**

## 31. False Positives, False Negatives, and Incomplete Scans

**False positive (FP)** means a detector alerts on an issue that verification proves does not exist in the tested context. **False negative (FN)** means a vulnerability exists in a labeled benchmark yet the detector failed to catch it. **Scan incomplete** means no valid measurement occurred; never label this TN or FP.

| Fact | Accurate classification | Rationale |
|---|---|---|
| Semgrep heuristic flags SQL concatenating two safe constants | Likely FP | No user-controlled input |
| CodeQL flags source-to-sink yet wrapper actually binds parameter | Needs triage, possible FP | Must check API contract/dataflow |
| Semgrep misses concatenation via intermediate variable | Possible FN on labeled fixture | Heuristic pattern incomplete |
| CodeQL database omits `ProductRepository` | `SCAN_INCOMPLETE` | No valid measurement occurred |
| ZAP Baseline finds no SQLi | Detector/passive mode limitation | Not an active SQLi scan |
| Semgrep silent, regression red→green, rules/targets healthy | Evidence supporting fix in scope | Code/artifact review still needed |
| Post-patch report points to old branch | `TARGET_MISMATCH` | Invalid for closing finding |

### Handling a rule FP

If `lab.jdbc-template-concat` triggers on **constant-only concatenation**, verify and refine heuristics/test fixtures or suppress that exact occurrence with evidence; never disable the entire SQLi rule suite to force CI green.

### When 0 alerts does not mean pass

A repo dropping to zero alerts can happen from excluded files, unloaded rules, parser failures, changed CodeQL query packs, ZAP hitting only the landing page, or dropped parser output. Before closing fixes, always inspect **scan integrity** and identical source/route scope.

## 32. Evidence Ledger: Every Decision Traced to Source and Limits

Another reviewer must verify which tests ran, against which build, and on what basis conclusions rest.

```yaml
# Exercise schema; TO_RECORD are placeholders.
case_id: LAB-SQLI-FIX-008
service: product-security-lab
vulnerability_class: SQL_INJECTION
invariant: "name input cannot change SQL predicate"
scope:
  endpoint: "GET /api/products"
  parameter: name
  database: H2_MEMORY_ONLY
  fixture: ["ALPHA", "BETA"]
source:
  before_ref: vulnerable-lab-commit
  after_ref: patched-lab-commit
  component: "lab.ProductRepository.findByName"
root_cause:
  before: "request parameter concatenated into SQL"
  after: "fixed SQL with JDBC bind parameter"
tests:
  LAB-ALLOW-01: {before: TO_RECORD, after: TO_RECORD}
  LAB-ALLOW-02: {before: TO_RECORD, after: TO_RECORD}
  LAB-NEG-01: {before: TO_RECORD, after: TO_RECORD}
  LAB-NEG-02: {before: TO_RECORD, after: TO_RECORD}
  LAB-FAIL-01: {before: TO_RECORD, after: TO_RECORD}
semgrep:
  cli_version: TO_RECORD
  rule_ref: TO_RECORD
  source_coverage: TO_VERIFY
  finding_before: OPTIONAL
  finding_after: OPTIONAL
codeql:
  cli_version: TO_RECORD
  query_suite_ref: TO_RECORD
  extraction_before: TO_VERIFY
  extraction_after: TO_VERIFY
  finding_before: OPTIONAL
  finding_after: OPTIONAL
zap:
  mode: PASSIVE_BASELINE_ONLY
  image_digest: TO_RECORD
  target: AUTHORIZED_LAB_ONLY
  discovery_health: TO_VERIFY
  raw_report_ref: RESTRICTED
  proves_sqli_fixed: false
triage:
  finding_id: SEC-LAB-SQLI-008
  regression_decision: NOT_EVALUATED
  reviewer: PENDING
  reviewed_at: PENDING
  status: NEEDS_VERIFICATION
publication:
  sanitized_summary: NOT_CREATED
  secret_review: PENDING
```

This is **example data**, making no claim of an actual tool run. Replace `TO_RECORD` fields solely with verified observations. If CodeQL or ZAP never ran, record `NOT_RUN` and the reason rather than inventing finding IDs.

### Three evidence tiers

1. **Restricted raw:** logs/JUnit output, SARIF, Semgrep JSON, ZAP HTML/JSON, source diffs; strictly restricted to authorized personnel.
2. **Normalized technical record:** route template, method, code path, rule ID, scanner version, test IDs, root cause, reviewer decision.
3. **Sanitized PR summary:** test statuses, triaged finding counts, verified scope, gaps, and links to restricted artifacts; zero raw requests/responses holding tokens.

**Never pass synthetic placeholders off as executed evidence.**

## 33. Writing a Remediation Report Without Overstating Claims

### Template when all real steps succeed

> **Vulnerability:** SQL injection in product lookup by name.
> **Root cause:** `ProductRepository.findByName` concatenated `@RequestParam name` into SQL text.
> **Scope:** Spring Boot lab using in-memory H2 with two synthetic products ALPHA/BETA; untouched real databases.
> **Before:** ALLOW controls passed; negative regression caught exact-match violation.
> **Fix:** replaced concatenation with SQL placeholder `?` and parameter binding.
> **After:** identical regression suite PASSED on patched artifact; Semgrep/CodeQL verified against matching rules/queries/coverage; ZAP Baseline ran solely as passive runtime smoke.
> **Untested:** other SQL sinks, BOLA, CSRF, XSS, or external services beyond lab.
> **Decision:** `FIXED_VERIFIED` for the inspected path/artifact once reviewers validate real logs and gate status.

### When a scanner is not provisioned

```yaml
codeql:
  status: NOT_RUN
  reason: "Approved CodeQL CLI not provisioned for this lab"
  evidence_gap: "No CodeQL rescan on patched artifact"
  compensating_evidence:
    - "Direct source comparison"
    - "JUnit MockMvc and H2 regression"
  owner: appsec-training-owner
  follow_up: "Run approved query suite when available"
```

The fix can still be demonstrated **within the tested/source scope**, without attaching labels like "CodeQL verified" or "DAST active verified."

### Claims you must NEVER write

- "ZAP reported no SQLi, so it's fixed."
- "Semgrep 0 alerts, so the app is free of SQLi."
- "CodeQL exited 0, so all Java code was analyzed."
- "One MockMvc test passed, so all endpoints are secure."
- "No remaining risks" while other queries and authorization checks remain untested.

## 34. Testing Sensitivity of the Regression Suite

An insensitive test can PASS both before and after patching. Ask:

> "If the exact vulnerable SQL concatenation were restored **in an isolated lab copy**, would `LAB-NEG-01` FAIL again?"

### Procedure

1. Retain a snapshot of the vulnerable code separately inside the lab.
2. Execute the identical test on the vulnerable version and log expected FAIL.
3. Execute the identical test on the patched version and log PASS.
4. If tests always PASS, inspect query input, H2 rows, route/code path, and assertions.
5. If tests always FAIL, inspect initialization, project version, and the patch.
6. Never change expected outcomes merely to manufacture green.
7. Never perform such mutations against production branches or real data.

### Warning on `*IT` test naming

Maven Surefire **often skips** `ProductQuerySecurityIT` under default `mvn test`. In this lesson, `-Dtest=ProductQuerySecurityIT` selects the exact class. If you want every `mvn test` run to execute security suites, rename to `ProductQuerySecurityTest` or configure Maven Failsafe/`integration-test` phase with a reviewed required CI check.

**Never claim "test passed" when logs report 0 executed tests.** Always verify class/method names, executed test counts, and exit status.

## 35. Troubleshooting: Why Did Red/Green/Scan Break?

| Symptom | Likely cause | Verification |
|---|---|---|
| `ALPHA` test fails from the start | H2 init/schema/controller issue | Inspect H2/test context |
| `LAB-NEG-01` PASSES before fix | Test missed vulnerable path or fixtures mismatch | Inspect ref/query/rows |
| `LAB-NEG-01` FAILS after fix | Incomplete binding, old branch, test setup | Compare source/build/test logs |
| `O'Neil` still returns 500 | Direct concat remains or other validation fails | Restricted stack trace |
| Maven runs 0 tests | `*IT` excluded by Surefire | `-Dtest` or naming policy |
| Semgrep 0 alerts on vulnerable version | Rule parse/target/matching gap | Positive rule fixture |
| Semgrep still fires post-fix | Heuristic FP or another query | Inspect exact source |
| CodeQL database misses class | Build/extractor gap | Check extraction diagnostics |
| CodeQL queries differ from baseline | Suite/version drift | Record packs/ref |
| ZAP sees only `/` | Spider missed seed link | Check root/URLs |
| Docker ZAP cannot reach app | Host alias/bind/network sandbox | Use safe lab network |
| ZAP shows no SQLi alert | Passive mode | Expected condition |
| ZAP packaged exit 2 | WARN alerts | Inspect alert config/status |
| ZAP exit 3 | Tool error | `SCAN_FAILED` |
| CI green yet tests skipped | Gate failed to validate test IDs | Validate test reports |
| Report exposes token/PII | Unsanitized output | Block publishing/revoke per policy |

Troubleshoot in order: **source/digest → fixture + test discovery → code path → scanner rule/query health → DAST scope/traffic → report integrity → triage**. Never crank up active scan strength or change multiple variables simultaneously just to "fix it fast."

## 36. Grading Rubric and Handoff Package

### Illustrative 100-point rubric

| Category | Points | Criteria |
|---|---:|---|
| Lab isolation, synthetic H2 fixtures | 10 | Touched zero out-of-scope assets |
| Baseline reproduction | 15 | ALLOW passes, negative test turns red for the right cause |
| Source–sink analysis | 15 | Clear root cause and trust boundary |
| Remediation | 15 | Placeholder + binding, no blacklists |
| Regression red→green | 15 | Same test, accurate expected/observed results |
| Semgrep/CodeQL rescan | 10 | Honest scan health, no fabricated findings |
| ZAP passive smoke | 5 | Scope/safety/detector limits respected |
| Evidence ledger/privacy | 10 | Before/after refs and safe summary |
| Risk/fix decision | 5 | Accurate scope and reviewer |
| **Total** | **100** | Zero bonus points for automatic "0 alerts" |

Instructors may enforce a **hard gate**: failing to isolate the environment or execute security regressions marks the submission **fail** regardless of high presentation points.

### Deliverable package

- Manifest versions, scope, and lab isolation statement.
- Before/after diff of `ProductRepository`.
- Baseline red test logs and allow-control results.
- Patched green test logs with test count.
- Semgrep rule/ref and normalized summary.
- CodeQL build/query/SARIF status if executed.
- ZAP crawl/passive scan status if executed, never labeled SQLi verification.
- Finding ledger, residual unknowns, and reviewer sign-off.
- Links to restricted evidence rather than raw HTTP containing secrets.

## 37. Extension Challenges: Fixing One Flaw Does Not Erase All Risks

The mandatory exercise stops at one specific SQL query. These prompts test discipline **not to extrapolate beyond evidence**; never introduce new flaws inside shared environments.

### A. Dynamic sorting and placeholder limits

If an API accepts `sortBy` from a request, a `?` bind parameter cannot swap a **SQL identifier** such as a column name. Implement a server-side allowlist map:

```java
// Conceptual snippet illustrating allowed identifiers only.
String orderBy = switch (sortBy) {
    case "name" -> "name";
    case "id" -> "id";
    default -> "id";
};

String sql =
    "SELECT id, name FROM products WHERE name = ? ORDER BY " + orderBy;

// Bind name as a value. orderBy is chosen from fixed constants only.
```

**Never concatenate raw `sortBy`.** If added to the lab project, include allowlist tests and update scope. This is **not** required for the core remediation.

### B. Authorization is a separate question

Even a parameterized query API can still return unauthorized objects. Sketch tests using `buyer-A` and `buyer-B` with **two synthetic accounts**, explicit object ownership, and ALLOW/DENY controls. Never use real customer IDs. Because the core lab lacks user/tenant models, **BOLA remains unknown/not applicable to the current toy model**, never Verified Safe.

### C. What is the heuristic Semgrep rule still missing?

Identify two cases:

1. **False positive candidate:** concatenating two safe SQL constants without user-controlled data.
2. **False negative candidate:** SQL concatenated into a helper variable prior to reaching `JdbcTemplate.query`.

Practice strengthening the rule via positive/negative fixtures without claiming universal coverage over all database APIs. Compare against CodeQL taint paths where models apply.

### D. Prove the gate does not go false green

On an isolated lab branch, temporarily drop a mandatory source root from Semgrep targets or simulate a CodeQL extraction failure. Expected: emit `SAST_SOURCE_COVERAGE_GAP` instead of "0 findings, PASS." Restore config afterward. Never modify shared pipeline settings to simulate incidents.

### E. Security regressions when adding new routes

If code is refactored to push SQL queries into helpers, ensure JUnit tests still invoke the **real API entry point** rather than mocking the repository. If end-to-end tests stay passing while Semgrep stops matching due to indirect syntax, **separate contract tests** from detector coverage rather than awarding all credit to one tool.

## 38. Self-Check Questions

1. **Why write a red test before fixing?** To prove the test catches the baseline flawed behavior.
2. **Does turning red because Maven missed the JDK prove SQLi?** No; that is an environment failure.
3. **What are the lab's ALLOW controls?** `ALPHA`/`BETA` returning the matching synthetic products.
4. **What is the negative control?** Input must not alter the SQL predicate or return extraneous rows.
5. **What is the failure control?** Missing parameter returns `400` per contract without running the query.
6. **Is a value with a single quote always malicious?** No, it can be a legitimate name.
7. **Why is quote blacklisting an unreliable SQLi fix?** It fails to separate data from SQL syntax.
8. **What does the `?` placeholder achieve?** Parameter binding separates data values from SQL statement structure.
9. **Can column names be bound via `ORDER BY ?`?** Not as identifiers; an allowlist is needed.
10. **Is a single passing test post-patch sufficient?** Needs red baseline, controls, code review, and sound environment.
11. **Does a direct-concat Semgrep heuristic catch every SQLi?** No, it has both FPs and FNs.
12. **What if Semgrep still triggers post-patch?** Review source, other queries, and rule accuracy.
13. **What if Semgrep triggers nothing pre-patch?** Inspect rule, targets, parser, and positive fixture.
14. **Does CodeQL silence refute a red JUnit test?** No.
15. **Why rebuild the CodeQL database post-patch?** An old database reflects old source.
16. **Does a tool exiting 0 prove complete coverage?** No.
17. **Does ZAP Baseline send active SQLi probes by default?** No, mainly spidering and passive inspection.
18. **Is zero SQLi in ZAP Baseline proof of a good patch?** No.
19. **Does spidering send real HTTP requests?** Yes; scope and side effects must be governed.
20. **Why might `host.docker.internal` fail to connect?** Depends on Docker networking and server bind address.
21. **Should the app bind a public network so ZAP can reach it?** No; use an isolated lab network.
22. **Does exit 2 from ZAP Baseline always mean scanner crash?** No; packaged scans return exit 2 for WARN.
23. **Does a vanished alert prove fixed?** No; could stem from scope/rule/report drift.
24. **What does green CI with skipped `*IT` tests mean?** Security regressions never executed.
25. **Why never swallow scan errors?** It turns incomplete scans into false security confidence.
26. **How does a false positive differ from an incomplete scan?** FP has evidence refuting the detector; incomplete means measurement never completed.
27. **Does an H2-verified fix prove production deployment is fixed?** No; artifact/environment correspondence still matters.
28. **Can raw ZAP reports go straight into public PRs?** Not by default, due to risk of leaking secrets.
29. **What metadata must be retained?** Source, tests, scanner/rules/queries, target digest, run/owner/timestamps.
30. **Why avoid active ZAP against production?** Unsafe, unauthorized, and unnecessary for lab regressions.
31. **When can `FIXED_VERIFIED` be concluded?** Patch, red→green, intact scan integrity, right artifact, and reviewer evidence.
32. **What is the ultimate lesson goal?** Fix root cause, prevent regression, and rescan within each tool's actual capability.

## 39. Pre-Handoff Verification Checklist

- [ ] Lab strictly within authorized scope, using only in-memory H2 and synthetic data.
- [ ] JDK/Spring Boot/Maven/scanner versions documented.
- [ ] Zero production DBs, secrets, or customer accounts touched.
- [ ] Vulnerable version exhibits direct SQL concatenation as described.
- [ ] `LAB-ALLOW-01`/`LAB-ALLOW-02` PASS verifying setup.
- [ ] `LAB-NEG-01` FAILS on the exact invariant prior to patching.
- [ ] Tests did not fail due to broken routes, JDK, or H2 setup.
- [ ] Root cause traced from `@RequestParam` to `JdbcTemplate.query`.
- [ ] Fix uses SQL placeholders and JDBC bind parameters.
- [ ] Avoids relying solely on blacklists or manual escaping.
- [ ] `LAB-NEG-01` PASSES post-patch under unchanged expectations.
- [ ] `LAB-NEG-02` handles apostrophes as literal data without parser errors.
- [ ] `LAB-FAIL-01` still returns HTTP 400 on missing parameter.
- [ ] Maven/JUnit reports prove exact test class and methods ran.
- [ ] Never calls `mvn test` green when `ProductQuerySecurityIT` was skipped.
- [ ] Semgrep rules/targets/revision and parser health logged if run.
- [ ] Semgrep heuristic backed by positive/negative rule fixtures.
- [ ] CodeQL extraction/query health logged if run.
- [ ] If CodeQL detected nothing, documented accurately as a detector limitation.
- [ ] Zero SAST alerts never substituted for source/test verification.
- [ ] ZAP scanned only authorized lab/staging scope.
- [ ] Zero unauthorized active ZAP scans executed.
- [ ] Passive ZAP spider traffic acknowledged and side effects checked.
- [ ] ZAP reached the API or logged a discovery gap.
- [ ] ZAP Baseline 0 SQLi never cited as proof SQLi is fixed.
- [ ] ZAP reports/sensitive logs stored solely in restricted locations.
- [ ] Before/after source refs and scanner versions clear.
- [ ] Before–after source/route coverage verified equivalent.
- [ ] Finding deltas distinguish fixes, detector drift, and coverage loss.
- [ ] New findings assigned owners/triage rather than hidden behind broad suppressions.
- [ ] Evidence ledger contains observed outputs, no dummy PASS placeholders.
- [ ] CI distinguishes test fail, scan fail, incomplete, and security risk.
- [ ] Reviewer confirmed `FIXED_VERIFIED` tied to exact code path/artifact.
- [ ] Unmeasured SQL sinks and business risks documented as gaps.
- [ ] Regression tests retained in pipeline to prevent recurrence.
- [ ] Author touched no repository files outside assigned Markdown/YAML.
- [ ] Expert STEP 6 Content QA pass not yet performed.

## 40. Official Documentation for Self-Verification

These references verify API semantics and tool constraints for specific versions during hands-on work:

- **Spring JdbcTemplate and parameter binding:** https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html
- **Spring Boot testing/`@SpringBootTest`:** https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html
- **Spring Boot SQL initialization:** https://docs.spring.io/spring-boot/how-to/data-initialization.html
- **Semgrep rule syntax:** https://semgrep.dev/docs/writing-rules/overview
- **Semgrep custom rule testing:** https://semgrep.dev/docs/writing-rules/testing-rules/
- **CodeQL CLI with databases/query packs:** https://docs.github.com/en/code-security/tutorials/customize-code-scanning/analyze-code
- **CodeQL Java/Kotlin security query help:** https://codeql.github.com/codeql-query-help/java/
- **ZAP Baseline/passive scan and exit codes:** https://www.zaproxy.org/docs/docker/baseline-scan/
- **ZAP Full Scan (active mode, authorization required):** https://www.zaproxy.org/docs/docker/full-scan/
- **OWASP SQL Injection Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- **OWASP Web Security Testing Guide:** https://owasp.org/www-project-web-security-testing-guide/

**Note:** CLI flags, query suites, Semgrep pattern semantics, and Spring Boot/JDBC signatures may change across versions. During actual runs, record exact versions and check `--help`/approved API docs. Never mistake a simple heuristic example for a complete security ruleset.

**Conclusion:** A patch is credible only when backed by **evidence reproducing the flaw on baseline, remediation of the real root cause, an identical regression suite separating before from after, and rescans with verified health/coverage**. In this lab, learners prove SQL injection is mitigated using parameter binding and MockMvc/H2, apply Semgrep/CodeQL to audit source/query behavior, and use ZAP Baseline for passive runtime observation — without falsely attributing SQLi detection power to passive ZAP. Retaining **source refs, scanner versions, expected/observed outcomes, reviewer sign-off, and residual gaps** lets CI/CD block regressions without creating false security confidence.
