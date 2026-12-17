# Verifying an Injection Flaw from SAST Trace to DAST Evidence

A pull request adds an order-search API in a Java/Spring application. **Semgrep** flags a SQL string concatenation snippet, while **CodeQL** may show a data path from `@RequestParam` to `JdbcTemplate.query`. The developer replies: "It's just one string; the app requires login and nobody has exploited it." The AppSec engineer must determine **whether this is a true alert, false alert, or lacks evidence**. Practical verification must connect the **SAST trace on source** to **observed behavior on the running application**, then verify the fix.

This exercise belongs to the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module. The overarching goal is **distinguishing SAST from DAST; verifying vulnerabilities with Semgrep, CodeQL, OWASP ZAP, and integrating regression checks into CI/CD**. We choose a **read-only, synthetic-data SQL injection** example because it lets us compare two independent questions: "Does source allow untrusted data to affect SQL syntax?" and "Does the running application return unauthorized data when given test input?"

**Key takeaway:** A SAST finding is not a successful exploit on its own. A ZAP scan with zero alerts is not proof of a safe application. Credible evidence requires **source→sink trace, exact target/build, valid login session, positive/negative controls, actual results, and post-fix verification**.

> **Safety boundary:** Run only on a personal/ephemeral lab you own or an authorized environment, using H2 in-memory and four synthetic rows. Inputs below only alter the `SELECT` condition to prove the flaw; **never use destructive SQL statements, production attack payloads, external network scans, or real accounts**. Do not expose the lab to the Internet. Deliberately vulnerable code is solely for learning detection and remediation; remove or replace it with the safe version immediately upon finishing. This lesson contains **illustrative expected outcomes**, not claims of having run Semgrep, CodeQL, ZAP, or Maven at authoring time.

## 1. Learning Outcomes and Completion Criteria

After the lab, learners can:

1. Build a minimal Spring Boot application with synthetic H2 data and two distinct QA users.
2. Identify **source** (`q` from HTTP), **propagation** (controller→repository), and **sink** (raw SQL execution).
3. Recognize **SQL injection/CWE-89** in code without equating every `+` sign with a security bug before checking semantics.
4. Write/run a **Semgrep structural heuristic** with unit fixtures; explain its limits compared to taint analysis.
5. Create a CodeQL database on the right source revision, run suitable security queries, and read paths/locations when the tool emits results.
6. Use an **HTTP client through a local ZAP proxy** to collect controlled DAST evidence, even when ZAP does not auto-emit a SQLi alert.
7. Build **positive/negative controls** proving authentication, test data, and owner logic work before testing payloads.
8. Distinguish responses caused by valid input, `401` errors, `500` errors, missing records, and altered **SQL query syntax**.
9. Save redacted request/response traces without exposing Authorization/cookies/PII.
10. Remediate using **prepared statements/parameter binding**, not `trim()` or character blacklists.
11. Re-run with the same input, account, and data snapshot to verify **zero data leaks and preserved legitimate functionality**.
12. Compare before/after scans without confusing **disappearing findings** with **disabled rules, missing scope, or un-rebuilt source**.
13. Combine SAST, DAST, JUnit integration tests, and CI policy into an evidence-backed verdict.
14. Write a triage report covering root cause, confidence level, tested paths, residual risks, and `FIX_VERIFIED` status.

## 2. Exercise Deliverables

| Deliverable | Mandatory Content | Do Not Assume |
|---|---|---|
| **Lab build manifest** | Toolchain, versions, commit, target origin, data fixture ID | Different builds between SAST and DAST are equivalent |
| **SAST evidence** | Rule/query, primary location, source/propagation/sink, scanner scope | Semgrep/CodeQL always detect across all editions/configs |
| **DAST evidence** | HTTP request, user/tenant, normal/injected responses, ZAP History | ZAP must auto-emit a SQLi alert to be a TP |
| **Adjudication** | SQLi confirmed/FP/inconclusive, reason, and reviewer | HTTP 200 proves vulnerability on its own |
| **Patch** | Parameter binding and trust boundary review | Quote blacklisting is a sufficient fix |
| **Regression tests** | Normal lookup PASSES, unsafe input cannot alter SQL semantics | Testing negative cases only while skipping functional controls |
| **Comparable rescan** | Same rule/mode/required files; before/after tool outputs | Zero findings after changing exclusions equals FIX_VERIFIED |
| **CI gate report** | Execution + coverage + risk verdict and limitations | "Scan finished" equals "application secure" |

All outputs belong to the **lab environment created by the learner**. During authoring of this lesson, no real outputs were generated and no real source project was touched beyond the assigned lesson file.

## 3. Test Architecture and Trust Boundaries

```mermaid
flowchart LR
    U["Test user An/Binh\nHTTP Basic in lab"] --> P["ZAP local HTTP proxy\ncaptures requests"]
    P --> C["Spring Controller\n@RequestParam q"]
    C --> R["OrderRepository\nbuilds SQL"]
    R --> H[("H2 in-memory\n4 synthetic rows")]
    S["Semgrep / CodeQL\nstatic source inspection"] --> C
    S --> R
    T["JUnit + API regression\nexpected controls"] --> C
```

**SAST path**: reads Java source and recognizes `q` flowing through the controller into SQL construction inside the repository. SAST observes code; **it does not automatically know which test requests actually ran**.

**DAST path**: HTTP client sends requests through ZAP proxy to the app; ZAP saves HTTP History, and the tester compares responses/bodies from the same login session. DAST observes running behavior; **it does not automatically know Java variables and all internal branches**.

**Trust boundaries**:

- The client controls `q` (untrusted data).
- Spring Security verifies `Authentication.getName()` from trusted lab accounts; owner does not come from the query string.
- The SQL sink must receive `q` as a **data value**, not part of query syntax.
- Test identities hold only synthetic data; never use production credentials.

### 3.1. An Injection Bug Typically Spans Multiple Layers

```text
HTTP ?q=...
  ↓ Spring MVC binding
String q
  ↓ Java method argument
OrderRepository.findByOwnerAndLabel(owner, q)
  ↓ string concatenation
SQL command text
  ↓ JDBC executes SQL command
H2 result set
  ↓ JSON response
Client sees rows beyond intended filter
```

**Root cause** is `q` being concatenated into **SQL syntax**. When responses return another user's records because `OR` alters the condition, that is evidence of impact. Never describe it merely as "endpoint leaks data" while omitting the SQLi root cause, nor confuse an owner filter subverted by SQLi with an independent BOLA flaw before investigating.

## 4. Safety Preconditions Before Starting

### 4.1. Expected Resources

| Component | Role | Notes |
|---|---|---|
| JDK 17+ matching chosen Spring Boot | Run app and tests | Keep Java version consistent across scans |
| Maven 3.9+ or approved wrapper | Build local fixture | Do not load untrusted plugins |
| Spring Boot 3.x, Java/Spring JDBC | Web/API, SQL operations | Sample code assumes Spring 6 APIs |
| H2 embedded in-memory | DB holding test data only | Never point to external DBs |
| Pinned Semgrep CLI version | Structural detection | Heuristic rule shown requires testing on real CLI |
| CodeQL CLI and suitable Java security queries | Dataflow traces | Depends on extractor/query suite/version |
| OWASP ZAP local proxy | HTTP History, response inspection | Bind listener on different port from app |
| curl and optional jq | Send HTTP controls and inspect responses | Active fuzzing not required |

You do not need every tool installed to understand the lesson, yet submitting full **SAST→DAST evidence** requires at least one static scanner actually executed and observable lab requests/responses; never write "PASS" without running.

### 4.2. Network and Accounts

- App listens only on `127.0.0.1:8080` in the local example.
- ZAP proxy listens only on `127.0.0.1:8090`, never published on a public interface.
- Two test users: `an/lab-an-pass` and `binh/lab-binh-pass`. These passwords are **sandbox-only**; never use outside the lab.
- Set log levels not to print Basic Authorization/cookies/JDBC parameters.
- In-memory H2 data reinitializes on every app start; zero cloud/production connections.
- Never run automated OWASP ZAP active scans without scope/approval/budget.

### 4.3. Preflight

- [ ] Host is localhost or an authorized ephemeral lab.
- [ ] No external DB URLs, webhooks, payment services, or real mail/SMS.
- [ ] Uses synthetic identities and fake data.
- [ ] HTTP responses distinguish both users and contain no PII.
- [ ] ZAP and application ports do not conflict.
- [ ] Commit/revision recorded and rule/query file versions saved.
- [ ] Evidence storage is **lab-only**, with restricted access and retention.

## 5. Sample Project Layout to Create in Sandbox

```text
injection-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/lab/injection/
│   │   │   ├── InjectionLabApplication.java
│   │   │   ├── SecurityConfig.java
│   │   │   ├── LabOrder.java
│   │   │   ├── OrderController.java
│   │   │   └── OrderRepository.java
│   │   └── resources/
│   │       ├── application.properties
│   │       ├── schema.sql
│   │       └── data.sql
│   └── test/java/lab/injection/
│       └── OrderSecurityTest.java
└── security/
    └── semgrep-lab.yml
```

This is a **diagram for learners to build their own lab repo**. Authoring this lesson **writes only the lesson Markdown**, creating no Maven, Java, YAML, or scan report files outside the assigned file.

### 5.1. Minimal Maven Project

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.5</version>
    <relativePath/>
  </parent>

  <groupId>lab.injection</groupId>
  <artifactId>injection-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <properties>
    <java.version>17</java.version>
  </properties>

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
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-security</artifactId>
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
    <dependency>
      <groupId>org.springframework.security</groupId>
      <artifactId>spring-security-test</artifactId>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

**Illustrative version**: Spring Boot `3.4.5` and Java 17 are fixed examples for reproducibility; organizations must use approved releases/patches and verify JDK/Maven/CodeQL compatibility before running. The lab's goal is injection semantics, not certifying whether these dependencies remain supported at the time learners practice.

### 5.2. Entry Point

```java
package lab.injection;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class InjectionLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(InjectionLabApplication.class, args);
    }
}
```

### 5.3. Local-Only Runtime Configuration

```properties
server.address=127.0.0.1
server.port=8080

spring.datasource.url=jdbc:h2:mem:injectionlab;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.sql.init.mode=always

# Not for any shared or publicly exposed environment.
spring.h2.console.enabled=false
```

If the app does not run on the same host as the ZAP proxy, configure an isolated network matching your topology and firewall rules; `127.0.0.1` inside a Docker container does not address the host or another container. **Never switch to `0.0.0.0` and publish openly just to "get the scan running."**

## 6. Creating H2 Schema and Controlled Synthetic Data

### 6.1. `schema.sql`

```sql
CREATE TABLE lab_orders (
    id BIGINT PRIMARY KEY,
    label VARCHAR(120) NOT NULL,
    owner_name VARCHAR(50) NOT NULL
);
```

### 6.2. `data.sql`

```sql
INSERT INTO lab_orders (id, label, owner_name)
VALUES (1, 'red-notebook', 'an');

INSERT INTO lab_orders (id, label, owner_name)
VALUES (2, 'blue-pen', 'an');

INSERT INTO lab_orders (id, label, owner_name)
VALUES (3, 'green-notebook', 'binh');

INSERT INTO lab_orders (id, label, owner_name)
VALUES (4, 'red-notebook', 'binh');
```

Four rows make verification easy:

| ID | Label | Owner | Who Can View Under Normal Policy? |
|---:|---|---|---|
| 1 | red-notebook | an | an |
| 2 | blue-pen | an | an |
| 3 | green-notebook | binh | binh |
| 4 | red-notebook | binh | binh |

**Control baseline:** User `an` searching `red-notebook` gets only ID 1; `binh` searching the same label gets only ID 4. Searching a missing label must return an empty array. Having the same label under two owners allows detecting queries expanded beyond owner policy. Data is completely synthetic and holds no real customers.

## 7. Lab-Only HTTP Basic Authentication Configuration

### 7.1. `SecurityConfig.java`

```java
package lab.injection;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    UserDetailsService userDetailsService() {
        return new InMemoryUserDetailsManager(
            User.withUsername("an")
                .password("{noop}lab-an-pass")
                .roles("VIEWER")
                .build(),
            User.withUsername("binh")
                .password("{noop}lab-binh-pass")
                .roles("VIEWER")
                .build()
        );
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

**Warning:** `{noop}` stores synthetic passwords unencrypted, and HTTP Basic is insecure over unencrypted networks. It exists solely for easy local lab runs. **Do not copy into products**, nor use on shared staging or production. Default CSRF protection is not disabled; the lab uses read-only GETs only. Real deployments use approved auth, TLS, and application security policies.

### 7.2. Why Require Authentication When Injection Is a SQL Flaw?

Without identity/owner, returning the entire list might look like an intentionally public API. Here, authentication establishes a **clear business invariant**: a VIEWER may only search their own orders. SQL injection breaks this condition even when `Authentication` is valid. This verifies **the impact of mixing user data with SQL syntax**, not a password-testing exercise.

## 8. Deliberately Vulnerable Code: Controller and SQL Sink

### 8.1. `LabOrder.java`

```java
package lab.injection;

public record LabOrder(long id, String label, String owner) {}
```

### 8.2. `OrderController.java`

```java
package lab.injection;

import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {
    private final OrderRepository repository;

    public OrderController(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/orders")
    public List<LabOrder> search(
            @RequestParam String q,
            Authentication authentication) {
        String trustedOwner = authentication.getName();
        return repository.findByOwnerAndLabel(trustedOwner, q);
    }
}
```

**SAST source:** `@RequestParam String q` originates from a client-controlled query string. **Trusted owner:** `authentication.getName()` comes from Spring Security after authentication, not a client-sent `owner=an` field. No sink exists in the controller; do not mark injection confirmed at the method signature alone.

### 8.3. `OrderRepository.java` Before Remediation

```java
package lab.injection;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderRepository {
    private final JdbcTemplate jdbc;

    public OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LabOrder> findByOwnerAndLabel(
            String owner, String q) {

        // DELIBERATELY VULNERABLE LAB CODE.
        String sql =
            "SELECT id, label, owner_name FROM lab_orders " +
            "WHERE owner_name = '" + owner +
            "' AND label = '" + q + "' ORDER BY id";

        return jdbc.query(sql, (rs, rowNum) ->
            new LabOrder(
                rs.getLong("id"),
                rs.getString("label"),
                rs.getString("owner_name")));
    }
}
```

Here:

- `q` is an **untrusted source**.
- The controller→repository call is **propagation**.
- String concatenation injects `q` into **SQL syntax**, not a bind parameter.
- `jdbc.query(sql, ...)` is the **SQL execution sink**.
- Auth only verifies a valid user and supplies owner; it **does not** stop `q` from manipulating `WHERE`.
- `ORDER BY id` keeps expected lab results deterministically ordered.

**Provable consequence:** an input expression forming an `OR` condition true for all rows can make user `an` see `binh`'s rows too. This is an injection flaw breaking the lab's owner filter, yet **do not assume every JDBC query product shares the exact flaw**: parameter binding or stored procedure semantics can differ.

## 9. Identifying Source→Propagation→Sink Before Running Tools

Learners must mark each step in source:

| Stage | Code/Location | Question to Answer |
|---|---|---|
| HTTP entry | `GET /api/orders?q=...` | Who controls `q`? |
| MVC binding | `@RequestParam String q` | Does normalization/validation change meaning? |
| Call path | `repository.findByOwnerAndLabel(owner,q)` | Are there transforms/sanitizers between layers? |
| SQL construction | `"... label = '" + q + "' ..."` | Does data become SQL grammar? |
| SQL sink | `jdbc.query(sql, rowMapper)` | Does driver receive command text or bound values? |
| Security invariant | `owner_name = trustedOwner` | Does this condition hold for all inputs? |
| Runtime result | JSON list | Is any non-owner data present? |

### 9.1. Minimal Trace to Record in an Issue

```text
Source:      OrderController.search(@RequestParam q)
Propagation: OrderController -> OrderRepository.findByOwnerAndLabel
Sink:        JdbcTemplate.query(sql, rowMapper)
Mechanism:   string concatenation creates executable SQL text
Trust:       q client-controlled; owner from authenticated principal
Risk:        WHERE predicate can be altered, exposing other owner's rows
Claim:       CWE-89 SQL injection
```

This is a **trace read from hypothetical code**. Only checking HTTP responses in the right environment yields DAST evidence. Separate **static suspicion** from **runtime confirmation** in reports.

### 9.2. Stating a Falsifiable Hypothesis

H0 (safe): for all `q`, the query filters by label solely as a **value**, while owner is always the authenticated principal.

H1 (vulnerable to injection): a `q` containing SQL metacharacters alters the `WHERE` structure, causing responses to diverge from normal label lookup, e.g., returning `binh`'s rows while logged in as `an`.

**Do not confirm H1 solely from a quote causing HTTP 500.** Parse errors suggest input entered SQL, yet source paths/response evidence and controls are needed to distinguish exploitability from general input-handling bugs.

## 10. Step 1 — Running the App and Verifying the Right Target

In the **learner-created lab repository**, run the following once approved JDK/Maven are configured:

```bash
# Run only in the isolated lab repository.
mvn -B -q test

# In a separate terminal, start the intentionally vulnerable lab version.
mvn -B spring-boot:run
```

Once tests include security assertions in later steps, `mvn test` **intentionally fails on the vulnerable version**; that is a useful signal, not a reason to skip tests. While building the initial scaffold before adding tests, the command merely checks compilation/setup. Confirm port 8080 is free of other services when starting the app.

### 10.1. Verifying Target Identity, Not Just TCP Port

```bash
# Without credentials, protected route should deny access.
curl --silent --show-error --include \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

**Expected:** HTTP `401 Unauthorized` or equivalent Spring Security HTTP Basic challenge in the lab. If returning `200` with data, check security config/port/process. If `404`, you may be hitting another service or the controller failed to load; if `502`/connection refused, the app is not ready.

### 10.2. User An Control

```bash
curl --silent --show-error --include \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

**Expected response body with synthetic data**:

```json
[
  {"id":1,"label":"red-notebook","owner":"an"}
]
```

### 10.3. User Binh Control

```bash
curl --silent --show-error --include \
  --user "binh:lab-binh-pass" \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

**Expected**:

```json
[
  {"id":4,"label":"red-notebook","owner":"binh"}
]
```

### 10.4. Non-Existent Label Control

```bash
curl --silent --show-error \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=missing" \
  "http://127.0.0.1:8080/api/orders"
```

**Expected:** `[]`. This is a **negative functional control for search**, not a "negative security test" proving SQLi immunity.

### 10.5. Actuals Table to Complete

| Test ID | Identity | Input q | Expected | Observed | Pass? |
|---|---|---|---|---|---|
| CTRL-AN-OWN | an | red-notebook | ID 1 only | `NOT_RUN` | Not yet |
| CTRL-BINH-OWN | binh | red-notebook | ID 4 only | `NOT_RUN` | Not yet |
| CTRL-NO-MATCH | an | missing | `[]` | `NOT_RUN` | Not yet |
| CTRL-ANON | anonymous | red-notebook | `401` | `NOT_RUN` | Not yet |
| CTRL-BAD-CRED | wrong password | red-notebook | `401` | `NOT_RUN` | Not yet |

Never turn `Observed` into `Expected` without running. If any control fails, **halt the injection assessment**: the cause could be wrong build, account, data, or auth protection.

## 11. Step 2 — Capturing Source Baseline and Scan Provenance

Before running SAST, learners must record:

```text
repository: injection-lab (synthetic local)
baseRevision: lab-vulnerable
targetCommitSha: <actual sha>
javaVersion: <actual java -version>
mavenVersion: <actual mvn -version>
semgrepVersion: <actual version>
codeqlVersion: <actual version>
rulesetNameAndDigest: <actual values>
applicationPort: 127.0.0.1:8080
testDataset: 4 synthetic rows, fixture v1
```

This is a **fill-in template**, not confirmed values. For an uncommitted local repo, first save a source snapshot and identifier; ideally make two sandbox commits: `lab-vulnerable` and `lab-patched` for comparison. Never push vulnerable code to a public remote.

### 11.1. Why Is Provenance a Technical Prerequisite?

If the CodeQL database came from fixed source, ZAP hit an old app, or Semgrep used a different rulepack, "before/after" comparisons are unreliable. At minimum, know:

- Which code revision each scanner saw.
- Which files were parsed/extracted.
- Which rules/query suites ran.
- Which commit the running application executes.
- Which context/account sent requests.
- Whether expected test fixtures match.

A `FIX_VERIFIED` conclusion **must never rely on two tools checking two different versions**.

## 12. Step 3 — Writing a Semgrep Structural Rule for the Anti-Pattern

Example of a **lab-restricted rule** locating SQL initialized via string concatenation and passed to `query`. Save to `security/semgrep-lab.yml` in the learner-created lab repository:

```yaml
rules:
  - id: lab.java.jdbc-concatenated-query
    languages: [java]
    severity: ERROR
    message: >
      SQL query variable is assembled using string concatenation
      before JdbcTemplate.query; verify input trust and use
      parameter binding for values.
    metadata:
      cwe: "CWE-89"
      category: security
      labOnly: true
    patterns:
      - pattern: |
          String $SQL = $LEFT + $RIGHT;
          ...
          $DB.query($SQL, ...);
```

**This is a learning structural heuristic**, not a certified security rule. It can report FPs on safe concatenation and miss SQL built via builders, helpers, or other overloads. Exact matching depends on how your specific Semgrep parser and expression matcher handle `+` strings at that location/version.

### 12.1. Scanning and Saving JSON

```bash
# Inside injection-lab, only after creating approved local rule.
mkdir -p evidence

semgrep version
semgrep scan \
  --config security/semgrep-lab.yml \
  --json \
  --output evidence/semgrep-before.json \
  src/main/java
```

If your CLI version uses different syntax/JSON, check `semgrep scan --help` and adjust. Never hardcode "Semgrep found 1 issue" in reports before opening the JSON.

### 12.2. Reading a Semgrep Observation

Fields typically extracted **for your actual version**:

| Part | Interpretation |
|---|---|
| Rule/check ID | `lab.java.jdbc-concatenated-query` |
| Path | Java file containing concatenation |
| Start/end | Callsite or multiline pattern span |
| Message/severity | Rule author's claim, not exploit evidence |
| Extra metadata | CWE/rule version; not runtime risk |
| Engine/errors/skips | If rule failed to run, 0 results is untrustworthy |
| Config/source commit | For comparing before/after scans |

If the rule misses while you see raw concatenation, **debug the rule, parser, and pattern scope**. Never mark code safe automatically. A simpler local structural check finds literal concatenation via `String $X = $A + $B` followed by manual sink tracing; however, that adds noise and does not confirm SQLi alone.

### 12.3. Distinguishing Pattern Matches from Dataflow

A Semgrep structural rule may spot `String sql = ... + q` inside one method, yet **cannot prove** `q` came from HTTP. With Semgrep taint/interfile analysis where supported by edition/engine/language, rules can model sources and sinks; use rule tests to confirm controller→repository tracking. Never exaggerate "scan succeeded" into "tool proved taint path" when using the structural heuristic above.

### 12.4. Semgrep Recording Form

```yaml
semgrepObservation:
  tool: Semgrep
  rule: lab.java.jdbc-concatenated-query
  path: OrderRepository.java
  matchedSourceText: "String sql = ... + q + ..."
  claim: "SQL construction by concatenation near JDBC sink"
  dataflowFromHttp: NOT_PROVEN_BY_THIS_STRUCTURAL_RULE
  observedFinding: NOT_RUN
  reviewerNextAction: "Verify q provenance and JDBC query semantics"
```

**Illustrative data, not Semgrep output generated by this article.** Replace `NOT_RUN` with real scan data if executed.

## 13. Step 4 — Using CodeQL to Trace the Source→Sink Path

A CodeQL Java database supports dataflow/taint queries across methods. Yet **a standard security suite does not automatically detect every custom wrapper/method**; inspect actual query packs, models, extraction, and path types instead of promising results in advance.

### 13.1. Creating the Database on the Exact Revision

On the lab repository at the vulnerable commit:

```bash
codeql version

# Verify CodeQL CLI syntax, Java/Kotlin support and build mode.
codeql database create evidence/codeql-before \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -B -DskipTests package"
```

If the build fails to produce a complete database or CodeQL CLI needs different flags, fix the **extraction/build problem**; never assume zero findings means safety. Specifically verify controller and repository were fully extracted. A DB applies only to the commit actually extracted.

### 13.2. Running a Security Query Suite with Provenance

```bash
# Example official pack/suite reference; check the installed CodeQL CLI
# and QL pack resolution before use in your environment.
codeql database analyze evidence/codeql-before \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=evidence/codeql-before.sarif
```

If that pack/suite is absent in your version, use an **organization-approved security query suite** and record its real name/digest. Never drop SQL injection queries just so the command "finishes fast." Learners can try custom `CWE-89` queries when the standard suite misses, while logging that as **custom detection**.

### 13.3. Inspecting CodeQL Paths When Available

An actual path-problem query can show:

```text
SOURCE: OrderController.search(@RequestParam String q)
  ↓
PROPAGATION: repository.findByOwnerAndLabel(owner, q)
  ↓
SINK: JdbcTemplate.query(sql, rowMapper)
```

This is the **expected path from lab code**, not an already-collected SARIF path. Actual SARIF may omit step-by-step hops if a query is problem-only, lacks Spring source/sink models, or did not emit paths. Read actual locations/`codeFlows`/`threadFlows` **if emitted**, never inventing missing hops.

### 13.4. Verification Checklist

1. Does the CodeQL report match the exact repo/source SHA?
2. What is the SQL injection Query ID?
3. Is the source `q` from `@RequestParam` or another variable?
4. Is the sink `JdbcTemplate.query` or an unexecuted untrusted string?
5. Did any sanitizer/guard model sever the flow?
6. Does the path cross files, polymorphic calls, or generated methods?
7. If no alert appeared, did the database capture all files and did the suite execute SQLi queries?
8. Is there Semgrep evidence for the same root cause supporting code review?

### 13.5. Diagnosing When CodeQL Has No SQLi Finding

| Cause | Check | Verdict |
|---|---|---|
| Database missing controller/repository | Inspect extraction/smoke query | `COVERAGE_GAP` |
| SQLi security query did not run | Query suite manifest/log | `RULE_NOT_EXECUTED` |
| Spring source unmodeled | Query candidate sources/models | `MODEL_GAP` |
| Custom JDBC wrapper unmodeled as sink | Sink API/overload verification | `SINK_MODEL_GAP` |
| Query emits warning without path | Result kind/metadata | `NOT_A_PATH_PROBLEM` |
| Parser error/unsupported language | Extraction errors | `INCONCLUSIVE` |
| Actual taint path properly guarded/sanitized | Source review + tests | May be `FALSE_POSITIVE` for tool claim |
| Unknown cause | Collect evidence, reviewer | `NOT_OBSERVED_NOT_PROVEN_SAFE` |

**CodeQL silence does not prove an application safe**; for a vulnerability reproduced in the lab, it is an opportunity to measure **known false negatives** or **capability/coverage gaps** relative to declared query scope.

## 14. Step 5 — Creating Direct HTTP Controls Before Routing Through ZAP

Proceed only if Section 10 controls returned expected real results. A **non-destructive** SQLi check altering only the search label in the lab:

```text
Test input q:
missing' OR '1'='1
```

In the vulnerable repository, the SQL query becomes (illustrated on synthetic data):

```sql
SELECT id, label, owner_name
FROM lab_orders
WHERE owner_name = 'an'
  AND label = 'missing' OR '1'='1'
ORDER BY id;
```

Because SQL `AND` has higher precedence than `OR`, `OR '1'='1'` is always true, rendering the owner/label filter meaningless. **That is a testable consequence** of mixing input into SQL syntax. This is solely a `SELECT` read payload against the synthetic H2 DB, not guidance for harming out-of-scope databases.

### 14.1. Sending Input via curl

```bash
# LAB ONLY: intentionally vulnerable local app and synthetic H2 rows.
curl --silent --show-error --include \
  --user "an:lab-an-pass" \
  --get \
  --data-urlencode "q=missing' OR '1'='1" \
  "http://127.0.0.1:8080/api/orders"
```

`--data-urlencode` avoids hand-constructing URLs where spaces/quotes break. **Never send this request to out-of-lab or production environments.**

### 14.2. Expected Response Body on Vulnerable Build

```json
[
  {"id":1,"label":"red-notebook","owner":"an"},
  {"id":2,"label":"blue-pen","owner":"an"},
  {"id":3,"label":"green-notebook","owner":"binh"},
  {"id":4,"label":"red-notebook","owner":"binh"}
]
```

**This is expected lab behavior, not captured output.** If actual output matches this, querying a non-existent label returned all four rows—including `binh`'s—under `an`'s session. Combined with the `q→SQL string→JDBC` trace, this is **strong evidence of SQL injection in the lab**.

### 14.3. Distinguishing Different Responses

| Observed Response | What It May Mean | Next Step |
|---|---|---|
| `200` + all an/binh rows | Strong evidence SQLi altered SQL semantics | Save redacted evidence, reviewer |
| `200` + `[]` | May be parameterized, different input, or different query | Check build/source and controls |
| `500` + SQL syntax error | Suggests input reached parser; insufficient proof of data leak | Source review, check query and synthetic tests |
| `401` | Authentication failed | Fix session; do not conclude SQLi |
| `403` | Denied by policy layer | Verify user/role/route; do not conclude |
| `404` | Wrong endpoint/fixture | Verify target build |
| `302` to login | Invalid session | `AUTH_NOT_VERIFIED` |
| `200` with HTML login body | Login page served instead of data | `AUTH_NOT_VERIFIED` |
| `200` + other data via cache | Stale cache/fixture | Bypass/clear controlled cache and re-test |
| Timeout/network error | No valid check result | `INCONCLUSIVE` |

**Never use HTTP 500 or timing anomalies as sole proof.** If an app uses a different database driver, SQL grammar rules, or middleware, the same input may behave differently; report actual evidence and scope.

## 15. Step 6 — Routing the Same Requests Through OWASP ZAP as DAST Evidence

Here, ZAP acts as an **HTTP observing proxy** without needing active fuzzing. The engineer sends identical requests through the proxy and uses ZAP History and response inspection as independent runtime evidence.

### 15.1. Configuring ZAP Local Proxy

On the lab machine with ZAP installed from a trusted source:

1. Start **one** local ZAP instance with a dedicated profile.
2. Configure local proxy listener `127.0.0.1:8090`, ensuring the app remains at `127.0.0.1:8080`.
3. Define Context/include solely for `http://127.0.0.1:8080/api/orders` or local origin.
4. Do not add production hosts/IdPs to scope.
5. Disable/do not run active scanning for this exercise; use request capture/inspection only.
6. Restrict saving full sessions or exporting raw HTTP History to shared spaces.
7. Before testing, confirm the ZAP proxy forwards a harmless request and the app returns expected data.
8. If UI labels differ by version, check your release's ZAP Local Proxies/Network options; never guess UI buttons.

**ZAP does not need to detect SQL injection automatically** for you to gather DAST evidence. If studying ZAP active rules, do so in a **separate exercise** with approved scope and budgets rather than mixing with illustrative request capture.

### 15.2. Forcing curl to Route Localhost Traffic Through the Proxy

Some curl/OS setups set `NO_PROXY` for localhost, causing requests to **hit the app directly unseen by ZAP**. Use `--noproxy ""` with the local proxy:

```bash
# Baseline: send normal query through the local ZAP proxy.
curl --silent --show-error --include \
  --noproxy "" \
  --proxy "http://127.0.0.1:8090" \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

Then send the **synthetic test input**:

```bash
# Injection check in the isolated lab. Non-destructive SELECT only.
curl --silent --show-error --include \
  --noproxy "" \
  --proxy "http://127.0.0.1:8090" \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=missing' OR '1'='1" \
  "http://127.0.0.1:8080/api/orders"
```

**Do not use in other environments.** If ZAP History lacks the requests, inspect proxy settings, local network namespaces, `NO_PROXY`, firewalls, and ports. **Never** assume "ZAP scan had no alerts ⇒ SQLi does not exist."

### 15.3. Two Evidence Sources to Reconcile

| Evidence | Source | What It Proves |
|---|---|---|
| Semgrep/CodeQL observation | Source scan at exact SHA | Candidate source/sink/concat or path exists |
| Code-reviewed raw SQL | Lab source | Data `q` enters SQL grammar |
| Normal HTTP request | curl via ZAP | App handles valid requests under An's identity |
| Test HTTP request | curl via ZAP | App received described test input |
| Test HTTP response | ZAP History/HTTP client | Data behavior violates invariant |
| Context/target manifest | Local lab docs | No confusion with production/other services |
| ZAP alert (if present) | ZAP rule/plugin | **Supplemental** scanner observation, not mandatory |
| App test logs | Controlled app logs | Confirms target, not exploitation evidence alone |

### 15.4. Reading ZAP History Without Exposing Secrets

For each request:

- Exact `GET` method, target path `/api/orders`, and host `127.0.0.1:8080`?
- Query `q` properly URL-encoded?
- Does the request prove test user `an`? Verify expected data/HTTP Basic auth, then **redact Authorization** on export.
- Do response Content-Type JSON, status code, and body match synthetic rows?
- Any redirects, auth errors, cache mismatches, proxy errors, or rewritten responses?
- Exact timestamp matching the scan run/build under review?
- Does ZAP show the raw HTTP input and response body from the same session rather than a different run?

A history entry **without provenance** may come from an old request. Assign lab run IDs, record timestamps, and clear test history without deleting required evidence.

### 15.5. Why Not Wait for a ZAP SQLi Alert?

ZAP passive rules inspect headers/cookies/information disclosure and generally **do not fire SQLi probes**. Here, controlled inputs go through the ZAP proxy; ZAP serves as the request/response recorder. **DAST confirmation comes from controlled behavioral verification**, not necessarily a ZAP active plugin alert.

If learners enable automated active scanning, restrict it to ephemeral labs and avoid side-effecting endpoints; active alerts still need manual verification. Never run out-of-scope active scans just "to get fuller evidence."

## 16. Step 7 — Filling Out the Investigation Dossier from Source to Runtime

### 16.1. Unexecuted Investigation Form

```yaml
injectionEvidence:
  exampleOnly: true
  logicalFindingId: LAB-SQLI-001
  sourceRevision: TO_FILL
  applicationBuild: TO_FILL
  testEnvironment: isolated-local-h2
  authPrincipal: an
  vulnerabilityFamily: CWE-89
  sast:
    semgrepRule: lab.java.jdbc-concatenated-query
    semgrepObserved: NOT_RUN
    codeqlSuite: TO_VERIFY
    codeqlObserved: NOT_RUN
    source: "OrderController.search(q)"
    propagation: "OrderRepository.findByOwnerAndLabel"
    sink: "JdbcTemplate.query(sql)"
  dast:
    proxy: "ZAP at 127.0.0.1:8090"
    authPositiveControl: NOT_RUN
    baselineQuery: red-notebook
    negativeControlQuery: missing
    testQueryAlias: LAB_READONLY_BOOLEAN
    expectedBehavior: "vulnerable build returns extra synthetic rows"
    observedBehavior: NOT_RUN
  decision: INCONCLUSIVE_NOT_EXECUTED
```

**Never copy `expectedBehavior` into `observedBehavior`.** A case is marked `CONFIRMED` only when real responses, identity, and matching source/build provenance exist.

### 16.2. Sample Redacted Evidence Log

```text
RUN: QA-LOCAL-001
SOURCE SHA: <actual git sha>
APP BUILD: <verified same sha>
USER: an (synthetic; credentials redacted)
REQUEST: GET /api/orders?q=<LAB_READONLY_BOOLEAN>
AUTH: <REDACTED>
BASELINE RESPONSE: one row, owner=an
NO-MATCH RESPONSE: zero rows
TEST RESPONSE: <actual row IDs and owners>
ZAP HISTORY ENTRY: <timestamp/local ref>
SAST OBS: <tool/rule/path/line or NOT_OBSERVED>
VERDICT: <CONFIRMED / INCONCLUSIVE / FP_FOR_RULE_CLAIM>
```

Never store raw Basic Authorization, cookies, real personal data, or complete HTTP sessions in public tickets. The lab uses only IDs 1–4 and fake owners; real projects must use synthetic fixtures and restricted artifacts.

### 16.3. Evidence Confidence Taxonomy

| Level | What Is Present | Permitted Conclusion |
|---|---|---|
| **L0** | Unread SAST alert | `REVIEW_REQUIRED` |
| **L1** | Grounded source→sink trace | `SAST_SUSPECTED` or `VALID_CODE_PATTERN` |
| **L2** | Runtime controls PASS, request/response prove altered SQL semantics | `CONFIRMED_IN_LAB` |
| **L3** | Root-cause patch, regression tests, and comparable scan | `FIX_VERIFIED_IN_LAB` |
| **L4** | Exact artifact deployed, DAST/API retest on authorized target environment | `FIX_VERIFIED_WITH_DECLARED_RUNTIME_SCOPE` |

These are **evidence tiers defined by this lesson**, not standard Semgrep/CodeQL/ZAP statuses. Some SAST vulnerabilities have sufficient L1+code-semantics proof to confirm without exploiting; this lab targets L2 because the goal is **from SAST trace to DAST evidence**.

## 17. Step 8 — Fixing the Root Cause: Parameter Binding

### 17.1. Why Are Blacklisting/Manual Escaping Insufficient?

Approaches like:

```java
String normalized = q.trim();
String filtered = q.replace("'", "");
```

are **not** reliable SQL injection defenses. `trim()` does not alter the trust boundary. Stripping quotes breaks legitimate data (names like `O'Reilly`) and misses alternative representations, SQL dialects/encodings, and driver semantics. It fails to fix the root cause: **data concatenated into command syntax**.

### 17.2. `OrderRepository.java` After Fixing

Keep the controller, auth, and H2 fixtures unchanged. Replace only the query method:

```java
package lab.injection;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderRepository {
    private final JdbcTemplate jdbc;

    public OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LabOrder> findByOwnerAndLabel(
            String owner, String q) {

        String sql =
            "SELECT id, label, owner_name FROM lab_orders WHERE owner_name = ? AND label = ? ORDER BY id";

        return jdbc.query(
            sql,
            (rs, rowNum) -> new LabOrder(
                rs.getLong("id"),
                rs.getString("label"),
                rs.getString("owner_name")),
            owner,
            q
        );
    }
}
```

**Mechanism:** `?` placeholders for owner and label; the JDBC driver receives values via the binding API rather than inserting them into the SQL command. Given `missing' OR '1'='1`, `q` is compared as **a literal string**, leaving the `WHERE` predicate intact.

### 17.3. Do Not Pseudo-Parameterize SQL Identifiers

Placeholders bind **values**, not column names, table names, or dynamic `ASC/DESC` sort directions. If dynamic identifiers are required, use a server-side allowlist mapping valid choices to fixed identifiers; never accept raw identifiers from HTTP and concatenate them. This prevents a separate SQLi vector.

### 17.4. Fix Where the Flaw Lives

Semgrep may flag `String sql = ...`, while CodeQL highlights the `jdbc.query` sink. The **root-cause fix** replaces query assembly and execution with parameter binding in the repository—not renaming controller arguments, hiding code in helpers, or suppressing rules. A patch that silences the scanner while still building raw SQL is **not a fix**.

## 18. Step 9 — Writing Red/Green Regression Tests Before Re-Scanning

An injection fix requires tests that **fail on vulnerable code** and **pass on parameterized code**. Spring Boot Test and MockMvc verify authentication, HTTP binding, and the H2 data path in one test context.

### 18.1. Complete `OrderSecurityTest.java`

```java
package lab.injection;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void anFindsOnlyOwnMatchingOrder() throws Exception {
        mvc.perform(get("/api/orders").param("q", "red-notebook"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(1))
            .andExpect(jsonPath("$[0].id").value(1))
            .andExpect(jsonPath("$[0].owner").value("an"));
    }

    @Test
    @WithMockUser(username = "binh", roles = "VIEWER")
    void binhFindsOnlyOwnMatchingOrder() throws Exception {
        mvc.perform(get("/api/orders").param("q", "red-notebook"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(1))
            .andExpect(jsonPath("$[0].id").value(4))
            .andExpect(jsonPath("$[0].owner").value("binh"));
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void unknownLabelReturnsNoRows() throws Exception {
        mvc.perform(get("/api/orders").param("q", "missing"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void sqlMetacharactersRemainLiteralData() throws Exception {
        mvc.perform(get("/api/orders")
                .param("q", "missing' OR '1'='1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void anonymousRequestIsRejected() throws Exception {
        mvc.perform(get("/api/orders")
                .param("q", "red-notebook"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Target test:** `sqlMetacharactersRemainLiteralData`. On the lab code before patching, it is **expected to FAIL** because the vulnerable query returns four rows; after patching, it is **expected to PASS** because the prepared statement treats the entire input as a value and returns an empty array. Two user-positive controls and one no-match control confirm fixture/identity correctness.

### 18.2. Running Before/After

```bash
# On vulnerable code: the security-regression assertion should fail.
mvn -B test

# After replacing SQL concatenation with bound parameters:
mvn -B test
```

Learners must record the **actual test report** rather than citing "should fail/pass" as executed results. If tests fail to compile, H2 is unseeded, `@WithMockUser` does not apply, or MockMvc skips filters, that is a **harness failure**, not a SQL injection conclusion.

### 18.3. MockMvc and ZAP Test Different Layers

MockMvc runs requests inside the Spring test context; it verifies controller/filter/repository logic, yet **does not traverse real networking/ingress/TLS/proxies**. Because this lesson targets "from SAST to DAST," keep the HTTP evidence through ZAP from Section 15 and retest in Section 19. Keeping both yields stronger evidence without active-scanning production.

## 19. Step 10 — Post-Fix DAST Retest on the Running Application

After patching:

1. Stop the old vulnerable process; confirm port 8080 no longer serves stale source.
2. Build the patched application from the new commit/snapshot.
3. Restart with in-memory H2 seeded with the exact four v1 records.
4. Re-run controls `an→ID1`, `binh→ID4`, `missing→[]`, and anonymous→`401`.
5. Send the exact test input `missing' OR '1'='1` through the **exact local ZAP proxy**.
6. On the patched query, expect `200 + []` with zero rows from `binh`.
7. Verify a valid label containing an apostrophe (e.g., `O'Reilly`) is handled as data without SQL parse errors.
8. Save the ZAP History ref, redacted request/response, `sourceShaAfter`, and `appBuildAfter`.
9. Confirm evidence belongs to the **new run**, not stale history from the earlier process.
10. Review the diff proving root-cause SQL syntax was replaced by binding.

### 19.1. Expected Comparison Table

| User | Input q | Vulnerable Build | Patched Build |
|---|---|---|---|
| an | red-notebook | ID 1 | ID 1 |
| binh | red-notebook | ID 4 | ID 4 |
| an | missing | `[]` | `[]` |
| an | missing' OR '1'='1 | IDs 1–4 | `[]` |
| anonymous | red-notebook | `401` | `401` |
| an | O'Reilly | Possible SQL syntax error | `[]` if no matching row |

**Table shows expected lab behavior**, not captured output. If actual behavior differs, keep actual evidence and investigate rather than altering observed columns to match expected.

### 19.2. Maintaining Comparable Conditions

Never compare before/after when H2 has different rows, the running app build differs from scanned source, accounts differ, or ZAP history is stale. With a MySQL/PostgreSQL sandbox instead of H2, preserve schema/data snapshots and rollback; never reset DBs outside your authorized namespace.

### 19.3. "No More Leaks" Must Accompany "Function Still Works"

Returning `[]` for every input stops leaks too, while breaking the API. Therefore post-fix checks must always include **positive functional controls**, not solely negative injection regressions. That is why An/Binh/normal-label and no-match tests are all required.

## 20. Step 11 — Comparable Post-Fix Semgrep/CodeQL Scan

### 20.1. Semgrep

```bash
semgrep scan \
  --config security/semgrep-lab.yml \
  --json \
  --output evidence/semgrep-after.json \
  src/main/java
```

With the fixed code using a single SQL literal and `?` placeholders, **the lesson's heuristic is expected not to match** the patched repository snippet. Yet conclude `NOT_OBSERVED` only when actual JSON proves the rule ran on the exact file without parser errors/ignores.

If it still alerts, check whether the rule matched safe concatenation of **two SQL constants**, another unsafe concatenation, stale generated files, or stale source. Structural heuristics **can emit FPs after parameterization**; manual review must inspect call signatures and bound args rather than relying on alert counts alone.

### 20.2. CodeQL

```bash
# Database must represent patched revision, not vulnerable revision.
codeql database create evidence/codeql-after \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -B -DskipTests package"

codeql database analyze evidence/codeql-after \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=evidence/codeql-after.sarif
```

Verify pack/suite references against your actual CodeQL CLI. Never reuse the `codeql-before` DB and label it `after`. A CodeQL issue showing "Fixed" or a missing path **is not proof** if queries changed, extraction omitted the repository, the QL pack was disabled, or source revisions mismatched.

### 20.3. Comparable Scan Matrix

| Attribute | Before | After | Condition |
|---|---|---|---|
| Revision | vulnerable SHA | patched SHA | Two defined source snapshots |
| Java/Maven build | Version/profile A | A or compatible | Correct source classes |
| Semgrep rule | R1 | R1 | Rule still active |
| CodeQL suite | Q1 | Q1 | SQLi queries executed |
| Parser/extractor | Complete | Complete | Required methods/types in database |
| Source roots | Controller+Repository | Equivalent | No added ignores |
| H2 fixtures | 4 synthetic rows | 4 synthetic rows | Same data/identity |
| Auth controls | An/Binh success | An/Binh success | Exact principal |
| Injection response | Actual before | Actual after | Demonstrates behavioral change |
| Remediation | Concatenation | Bound values | Source diff reviewed |

*Note:* With CodeQL, verify not only "files extracted" but also that key methods/types appear in the database under the actual build mode.

### 20.4. Positive Unsafe Fixture to Verify the Detector Still Works

If scanning patched source yields zero findings, that may be right, yet you need a separate **deliberately vulnerable fixture** inside security rule tests proving the required detector still catches the target path. Record:

```text
Unsafe positive fixture detected? YES/NO/NOT_RUN
Safe negative fixture ignored correctly? YES/NO/NOT_RUN
Required Java sources parsed? YES/NO
Required SQLi query/rule active? YES/NO
Scanner output complete and current? YES/NO
```

If any mandatory item is `NO` or `NOT_RUN`, verdict is `INCONCLUSIVE_COVERAGE`/`DETECTOR_REGRESSION`, not `FIX_VERIFIED`.

## 21. Distinguishing FP, Known FN, Missing Scope, and Missing Proof

| Situation | Appropriate Verdict | Next Step |
|---|---|---|
| Semgrep matches joining two SQL literals then binding values | Possible FP for SQLi claim | Review semantics/rule, add safe fixture |
| CodeQL misses while lab HTTP leak is proven | FN or model/extraction gap to classify | Check DB, suite, source/sink |
| ZAP passive has 0 SQLi alerts while proxied HTTP test leaks | Does not refute runtime evidence | Keep manual DAST result; note tool scope |
| ZAP History empty | Proxy `NO_PROXY`/network issue | `DAST_NOT_OBSERVED` |
| HTTP 500 when q has a quote | Error signal, insufficient for exploit | Inspect query/driver/controls |
| Normal & test both 401 | Auth failure | `AUTH_NOT_VERIFIED` |
| Injection test returns `[]` before/after despite concat before | Different payload/build/DB or existing guard | Inconclusive; inspect actuals |
| Post-patch SAST is 0 due to changed rule/exclusions | Coverage regression | Re-enable required scan |
| CodeQL after report uses before DB | Stale source evidence | `INVALID_PROVENANCE` |
| Real finding Accepted | Risk remains | Approval, owner, expiry |
| Code fixed yet DAST un-retested | Fix candidate | `FIX_NOT_VERIFIED` |

### 21.1. False Positives Depend on the Claim

Example:

```java
String sql = "SELECT id FROM lab_orders WHERE owner_name = ?"
           + " AND label = ?";
jdbc.query(sql, mapper, owner, q);
```

A rule "forbidding SQL string concatenation" matches accurately as a **coding policy**, whereas a rule claiming "SQL injection from untrusted value concatenation" is an **FP for that claim** if the driver genuinely binds owner/q. Never use one FP label to invalidate all rule families or assume every `+` is safe.

### 21.2. Known FN and Capability Gap

If a **proven** vulnerable path is missed by CodeQL queries despite required inputs and actual query execution, mark `KNOWN_FN_FOR_QUERY_SCOPE`. If a custom framework falls outside query capabilities, mark `CAPABILITY_GAP` with compensating tests. If the database lacks the Java class, mark `EXTRACTION_GAP` rather than blaming the query itself.

## 22. Step 12 — Auditable Finding Record

```yaml
finding:
  exampleOnly: true
  id: LAB-SQLI-001
  title: "HTTP q influences raw JDBC SQL text"
  cwe: CWE-89
  rootCause: "Untrusted value concatenated into SQL syntax"
  asset: "Isolated H2 order-search lab"
  severity: TO_ASSESS_IN_CONTEXT
  sourceCommitBefore: TO_FILL
  sourceCommitAfter: TO_FILL

  sast:
    semgrepRule: lab.java.jdbc-concatenated-query
    semgrepBefore: NOT_RUN
    codeqlQueryPack: TO_VERIFY
    codeqlBefore: NOT_RUN
    source: "OrderController.search(q)"
    propagation: "OrderRepository.findByOwnerAndLabel"
    sink: "JdbcTemplate.query(sql)"

  dast:
    target: "http://127.0.0.1:8080"
    proxy: "ZAP local 127.0.0.1:8090"
    identity: an
    fixture: H2_SYNTHETIC_4_ROWS
    normalQueryExpected: "ID 1"
    injectionQueryExpected: "IDs 1,2,3,4 on vulnerable lab"
    normalQueryObserved: NOT_RUN
    injectionQueryObserved: NOT_RUN
    zapHistoryRef: NOT_RUN

  remediation:
    patch: "Bound values via JDBC placeholders"
    regressionTests: NOT_RUN
    semgrepRescan: NOT_RUN
    codeqlRescan: NOT_RUN
    dastRetest: NOT_RUN

  decision:
    state: INCONCLUSIVE_NOT_EXECUTED
    reviewer: TO_ASSIGN
    limitations: []
```

This template **deliberately omits TP/FIX_VERIFIED** because real runtime/tool evidence has not been gathered. When learners populate it, every "PASS" must carry source SHA, command/scan config, and redacted test outputs.

### 22.1. Sample Reviewer Conclusion Statement

> At commit `<actual_sha>`, parameter `q` from `OrderController` passes to `OrderRepository` and is concatenated into the SQL command before `JdbcTemplate.query`. Under session `an`, normal controls returned `<observed_controls>`; the lab request with `<LAB_BOOLEAN_TEST>` via ZAP returned `<observed_rows>`. This [confirms/does not confirm] SQLi within lab scope. The patch uses parameter binding; regression tests and re-scans under the same ruleset returned `<results>`. Untested limitations: `<limitations>`.

Never write "Confirmed" while placeholders stay `NOT_RUN`. Never attach raw HTTP Basic secrets/PII to public tickets.

## 23. Integrating into CI/CD Without Turning "Scan Completed" into a Fake PASS

In CI, verification requires **three verdict layers**:

1. **Execution:** Build/test/Semgrep/CodeQL/ZAP actually finished, producing valid-format reports on the right commit.
2. **Coverage:** Controller/repository code, rules, source→sink models, API routes, and accounts/fixtures were tested as expected.
3. **Risk:** Whether injection regressions still occur, blocking findings are verified, and accepted exceptions remain valid.

```mermaid
flowchart TD
    A["Checkout exact PR commit"] --> B["Compile + H2 fixtures"]
    B --> C["JUnit/MockMvc controls"]
    A --> D["Semgrep required rules"]
    A --> E["CodeQL DB + required queries"]
    C --> F["Deploy isolated lab artifact"]
    F --> G["Readiness + identity checks"]
    G --> H["Targeted HTTP cases through ZAP proxy"]
    D --> I["Normalize tool evidence"]
    E --> I
    H --> I
    I --> J{"Execution + coverage + risk?"}
    J -->|"PASS"| K["PASS_WITH_DECLARED_SCOPE"]
    J -->|"Failed test or confirmed SQLi"| L["FAIL_SECURITY"]
    J -->|"Auth/tool/scope missing"| M["INCONCLUSIVE_COVERAGE"]
    K --> N["Cleanup synthetic fixtures and tokens"]
    L --> N
    M --> N
```

### 23.1. Sensible Pipeline Split for PRs vs Releases

| Stage | PR Fast Feedback | Main/Release Deep Validation |
|---|---|---|
| Maven compile/tests | Mandatory | Mandatory |
| SQLi regression test H2 | Mandatory | Mandatory |
| Semgrep reviewed Java rules | Mandatory | Mandatory |
| CodeQL Java security queries | Per risk and org mandatory gate | Mandatory when release policy requires |
| Rule positive/negative fixtures | On rule/model changes | Scheduled and on tool upgrades |
| Targeted API integration controls | Possible right in CI | Mandatory if releasing affected risk path |
| ZAP HTTP proxy evidence | Per approved ephemeral staging | Per risk-based DAST plan |
| Generic ZAP active scan | Never auto-enabled | Only with isolated staging/approval |
| Aggregate gate | Execution+coverage+risk | All required controls pre-release |

**Do not use ZAP Baseline `0 alerts` as a substitute for targeted SQLi proof**: an HTML spider may not discover `/api/orders` since this lab has no webpage linking to it. To observe the route, send traffic directly through the ZAP proxy or import an API definition/request definition in a supported workflow.

### 23.2. GitHub Actions Skeleton for Build and Regression Tests

```yaml
name: lab-sqli-regression

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  integration-security:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout target revision
        uses: actions/checkout@v4

      - name: Setup Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Run H2 integration security controls
        run: mvn -B --no-transfer-progress test

      - name: Require successful tests
        run: |
          # The preceding step must succeed.
          # Do not add "|| true" or continue-on-error.
          echo "JUnit security regression stage complete"
```

This is a **small slice of a pipeline**, not a full SAST/DAST gate. `actions/checkout@v4`/`setup-java@v4` are illustrative tags; production should pin vetted commit SHAs. Runners executing untrusted PR code must stay sandboxed without registry/production credentials. Maven passing post-patch proves only **the written test cases**, not full CWE-89 elimination or ZAP execution.

### 23.3. Extending with Semgrep and CodeQL

A separated-jobs design:

```text
jobs:
  integration-security:
    runs JUnit + Spring/H2 fixtures
    output: TEST_PASS / TEST_FAIL

  semgrep-sqli:
    installs reviewed pinned Semgrep CLI
    loads protected security/semgrep-lab.yml
    runs relevant Java source with --error + JSON
    output: SAST_PASS / SAST_FINDING / SAST_ERROR / COVERAGE_GAP

  codeql-java:
    installs reviewed pinned CodeQL CLI
    creates database for exact commit
    runs approved Java security suite and queries
    retains SARIF with restricted ACL
    output: CODEQL_PASS / FINDING / EXTRACTION_FAIL

  dast-lab:
    deploys only an isolated build from same commit
    verifies H2 fixtures and QA auth
    sends targeted HTTP cases through ZAP
    checks content and owner invariants
    output: DAST_PASS / DAST_FAIL / AUTH_NOT_VERIFIED

  security-gate:
    validates all required results and provenance
    never treats missing jobs as passed
```

**This is a workflow specification, not directly executable YAML.** Learners choose their CI platform and implement job syntax, caching, secret handling, runner architecture, and artifacts/retention per policy.

### 23.4. Automated DAST Assertions Without Destructive Payloads

Once the patched app runs in an isolated staging network, an HTTP client can assert the test input returns an empty array while normal search returns one record for the right owner. In real CI, **fetch test identities from a secret manager without printing tokens**. Depending on platform, use an API testing framework or ephemeral credential file; avoid passing real secrets in args/logs.

Logical *pattern*:

```text
1. Assert app revision == target SHA.
2. Assert test account An session valid.
3. Assert GET /api/orders?q=red-notebook returns ID 1 only.
4. Assert user Binh same query returns ID 4 only.
5. Assert GET /api/orders?q=missing returns [].
6. Assert read-only SQL metacharacter input returns [].
7. Assert unauthorized request returns 401.
8. Assert ZAP captured corresponding requests or mark ZAP_NOT_OBSERVED.
9. Record redacted evidence and cleanup sessions.
```

**Do not treat `[]` in step 6 as sufficient to PASS** if steps 3–5 failed; the database could be empty or the app running the wrong build.

### 23.5. When Must the Gate Fail Closed?

| Event | Suggested State |
|---|---|
| CodeQL database missing relevant Java classes | `INCONCLUSIVE_COVERAGE` |
| Semgrep rule disabled/parse errors | `RULE_NOT_VERIFIED` |
| ZAP History lacks HTTP traffic | `DAST_NOT_OBSERVED` |
| App runs wrong commit | `INVALID_PROVENANCE` |
| Login/test identity invalid | `AUTH_NOT_VERIFIED` |
| Injection regression returns cross-owner rows | `FAIL_SECURITY` |
| Vulnerable fixture no longer detected after rule update | `DETECTOR_REGRESSION` |
| JUnit/HTTP controls pass, scanners and coverage valid | `PASS_WITH_DECLARED_SCOPE` |
| Risk still open but approved exception valid | `PASS_WITH_APPROVED_EXCEPTIONS` only if policy permits |

All states are **organizational policy examples**, not native scanner enums. If CI skips a mandatory job due to timeout or a fork PR, overall status cannot automatically be security PASS.

### 23.6. Never Use Cached Artifacts to Validate New Results

Caching Maven dependencies/CodeQL query packs saves time, yet:

- Scanner databases/reports must match the exact SHA, build config, and query pack.
- A prior run's ZAP HTTP History is not evidence for a new build.
- A cache hit does not prove rules executed.
- A CodeQL before DB cannot serve as an after DB.
- An old Semgrep JSON does not prove a new patch is safe.
- Scan task finishes yet report parse/upload fails ⇒ `SCAN_FAILED`.

## 24. When Is "FIX_VERIFIED" Not Yet Earned?

Do not conclude a fix is verified merely because:

- A tool runs with zero alerts while the repository file was excluded.
- The SQLi rule was set to `IGNORE` or the suite omitted SQLi queries.
- CodeQL DB lacked the controller, or pre-patch SARIF was copied.
- The patched build succeeded yet port 8080 still serves the vulnerable process.
- Test user used the wrong password, causing every response to return 401 or login redirect.
- DAST tested only `q=red-notebook` without inputs affecting SQL semantics.
- ZAP Baseline spidered only `/` and reported 0 alerts.
- Quotes were blocked in the controller while another path still concatenates SQL.
- The test database was empty so responses were always `[]`.
- A reviewer marked the tracker issue "Fixed" before runtime retesting.
- Source scans and DAST hit two different commits.
- The fix falsely rejects legitimate names containing apostrophes.

**Lab FIX_VERIFIED conditions**: source is parameterized; positive/negative controls PASS; injection test fails on vulnerable/passes on patched; HTTP/ZAP retest on exact build leaks nothing; comparable SAST coverage/positive fixtures remain valid; reviewer inspected redacted evidence.

## 25. Debugging When Results Diverge from the Guide

| Symptom | Possible Cause | Investigation |
|---|---|---|
| Maven fails to build | JDK/plugin/dependency mismatch | `mvn -version`, compiler logs, pinned Boot version |
| App reports port 8080 in use | Old process or another app | Stop old test process; do not scan wrong target |
| H2 missing tables | `schema.sql`/`spring.sql.init` unapplied | Check embedded datasource, startup logs |
| Binh and An receive same row in normal search | Wrong controller/owner auth code | Check trusted principal, SQL predicate |
| `401` despite right Basic credentials | Security config not loaded | Check user details and auth challenge |
| `403` on GET | Authorization policy/CSRF/other filter | Verify method & account; do not blindly disable security |
| `404` | Route unmapped or wrong app | Confirm controller package scanning |
| SQL payload returns `[]` on vulnerable code | Query differs from sample, URL encoding, build mismatch | Source revision + raw SQL construction |
| SQL payload returns `500` | Different SQL grammar/dialect | Check synthetic query; don't infer exploit |
| Proxied curl absent in ZAP | `NO_PROXY` bypass or wrong ZAP port | `--noproxy ""` and listener/network |
| ZAP History has request yet no data seen | Auth redirect/cache or different body | Status, content type, identity |
| Semgrep misses vulnerability | Rule structural mismatch, parser/ignored file | Review rule test, pattern, effective scan scope |
| Semgrep still matches after patch | Rule matches constant concat or stale file | Inspect exact rule claim/AST and current SHA |
| CodeQL no finding | Suite/model/query/extraction mismatch | DB classes, actual executed queries |
| CodeQL query fails | Pack resolution, RAM/CLI version | Logs, suite digest, rerun with valid config |
| Test passes even before patch | Code not vulnerable, wrong fixture/input | Verify actual SQL construction and data |
| Test fails even after patch | Fix not running or expected mismatch | Source commit, H2 seed, data, build |
| 4 synthetic rows fail to reset | App/DB not restarted or external DB accidentally used | Stop; verify URL and clean isolated lab |
| Report contains secrets | ZAP captured Basic Authorization | Redact/restrict/delete per policy |

### 25.1. Effective Troubleshooting Sequence

1. Check **right source/build**.
2. Check **right data fixtures**.
3. Check **right identity**.
4. Check **right route** and request encoding.
5. Check **SQL source→sink semantics**.
6. Check **scanner parsing/model/rule**.
7. Check **ZAP HTTP History** and responses.
8. Check **test oracle/expected invariant**.
9. Mark `INCONCLUSIVE` if a key precondition is missing.
10. Never alter numbers in reports or disable rules to force matching answers.

### 25.2. Escalation When Tools Disagree

If Semgrep matches only constant concatenation post-fix, CodeQL stays silent, and DAST/API regressions PASS, the reviewer can classify **Semgrep FP for the SQLi claim** with JDBC bound-args evidence. If CodeQL traces a path to raw SQL elsewhere, open a separate path issue rather than merging into the fixed finding. One tool's result never automatically refutes another tool's result.

## 26. Storing Evidence Safely and Cleaning Up the Lab

### 26.1. Minimal Dossier

```text
Lab run ID and owner
Source SHA before / after
Tool versions and rule/query versions
Context/target and data fixture version
SAST source / sink locations
Normal/negative/injection test case IDs
Redacted HTTP requests and responses
ZAP History references (restricted)
Before/after test outcome
Known gaps and reviewer verdict
Artifact retention and cleanup record
```

### 26.2. Data Never Permitted in Public Tickets

- Basic Authorization headers (Base64 encoded, **not encryption**).
- Cookies/sessions/bearer tokens.
- Production account identifiers and customer PII.
- Raw private source code beyond necessity.
- ZAP session files holding full HTTP history.
- Internal network maps/hostnames beyond policy limits.
- Unredacted screenshots or debug dumps holding secrets.
- Full database fixtures if real data accidentally entered.

In the lab, credentials are just two local fake strings, yet **build the habit of redacting early** so unsafe habits do not carry into production.

### 26.3. Safe Cleanup

- Stop the app and local ZAP proxy when done.
- In-memory H2 disappears when the process stops; with `DB_CLOSE_DELAY=-1`, the DB remains in JVM memory until the JVM stops—do not confuse this with filesystem persistence.
- Delete test outputs containing secrets per TTL/policy; never use wildcards on unknown directories.
- If scans used separate containers/networks, remove only resources bearing the run ID with verified ownership.
- Never leave a vulnerable service running outside the sandbox.
- Keep redacted reports/tickets and the safe fixed version for future learner reference.

## 27. Expanding Skills: Different Injection Types Do Not Share One Payload

The main lab models **SQL injection/CWE-89**. The *source → propagation → sink → runtime invariant* mindset applies to other injection classes, though **interpreters, safe APIs, and test oracles differ**. Never copy SQLi inputs to blindly test every injection class.

| Type | Source | Dangerous Sink | Remediation Direction | Safe Runtime Evidence |
|---|---|---|---|---|
| SQL injection | Query/JSON/GraphQL value | Raw SQL command | Prepared statements, bound values | Data filtered properly, SQL syntax unchanged |
| Command injection | Input passed to command | Shell execution | Avoid shell; fixed arguments/allowlist | Sandbox command produces harmless output only |
| NoSQL injection | JSON object | Query document/operator | Typed queries and schema checks | Test DB returns only matching synthetic records |
| LDAP injection | Username/filter | Raw LDAP filter string | Proper filter encoding/binding | Returns only expected directory fixture |
| Template injection | User-supplied template | Template expression evaluator | Do not evaluate untrusted template source | Inert marker in sandbox |
| XPath injection | User string | Dynamic XPath command | Variable binding/context-safe APIs | Query on fake XML returns right records |
| DOM XSS | URL/API data | `innerHTML`/unsafe DOM | Safe DOM sinks, proper context encoding | Browser displays text, runs no markup |
| Header injection | Client input | HTTP header construction | Header setters, reject CR/LF | No injected/split response headers |
| GraphQL authorization | Variables/selection sets | Resolver/data access | Object/field policy checks | A/B role/tenant positive-negative controls |

### 27.1. Do Not Confuse Validation with Context-Safe APIs

`@Valid`, max length, or regexes support business validation, yet cannot replace parameter binding, safe DOM sinks, or command argument separation. HTML escaping is not a SQL sanitizer; a SQL parameter is unsafe if later concatenated into a shell string.

### 27.2. When SAST Has a Trace Yet DAST Has No Alert

A JavaScript taint flow may trace `location.hash→innerHTML` while an HTTP spider never runs SPA JS. A CodeQL query may flag shell command construction where real external requests are prohibited in sandbox. The right status is `SAST_CANDIDATE` or `SAST_VALID_CODE_PATH / DAST_NOT_RUN` per evidence—**never dismiss simply because ZAP stayed quiet**.

### 27.3. Each Class Needs Its Own Test Oracle

- SQLi: row/owner count invariants and query semantics.
- XSS: DOM rendering context and script non-execution.
- Command: argument parsing and bounded sandbox side effects.
- NoSQLi/LDAP/XPath: client cannot turn queries into operators/expressions.
- Template injection: untrusted templates treated as text, not evaluated.
- Header injection: no response splitting/injected headers.
- Authorization: valid users read/modify only permitted objects, beyond status codes.

Never use "HTTP 200" or "ZAP 0 alerts" as a universal security verdict.

## 28. Self-Assessment Practice Tasks

### Task 1 — Setting Up the Right Environment

Create `injection-lab` with the Java package, Maven dependencies, H2 in-memory, Basic test users, and deliberately vulnerable repository. Record actual Java/Maven versions; submit no secrets outside the lab.

### Task 2 — Marking Source→Sink

Point out `@RequestParam q`, controller→repository propagation, raw SQL string, and `JdbcTemplate.query` sink. Why does valid authentication not prevent SQL injection automatically?

### Task 3 — Business Invariant

Write the expected policy that user an receives only ID1 and binh only ID4 when searching `red-notebook`. Why must synthetic data include the **same label** across two owners?

### Task 4 — Authentication Control

Send an anonymous request. If it returns `200` instead of `401`, why must you halt injection conclusions and inspect app config?

### Task 5 — Positive Control An

Send a normal query as An; record actual response/status and target build without substituting expected for actual.

### Task 6 — Positive Control Binh

Send the same query as Binh; explain why expected ID4 verifies owner isolation.

### Task 7 — Negative No-Match

Send `q=missing`; if it returns `[]`, is that enough to prove the lab is properly configured? Which positive controls are required?

### Task 8 — Analyzing SQL Grammar

On the lab source, write out the query when `q=missing' OR '1'='1`. Explain `AND`/`OR` precedence and the risk of returning rows outside the owner filter.

### Task 9 — Semgrep Structural Rule

Run the lab rule; record rule ID, version, file match, and heuristic limits. If the tool stays silent, can you assume the code is safe?

### Task 10 — Semgrep FP After Fix

Suppose the SQL string joins two **literals** with placeholders and bound owner/q. Why might the heuristic still alert, and why does the FP label depend on the rule's claim?

### Task 11 — CodeQL Database

Create a database from the vulnerable commit; verify controller/repository extraction. Why is a DB from SHA A invalid for SHA B?

### Task 12 — CodeQL Path

Inspect path-problem `codeFlows` if actual SARIF contains them. If absent, mark `NOT_OBSERVED` and check QL suite, source/sink models, parser, and build.

### Task 13 — ZAP Local Proxy

Prove `curl --noproxy ""` via listener `127.0.0.1:8090` actually creates requests in ZAP History for the right route/app.

### Task 14 — DAST Read-Only Proof

Send the lab-only SQL metacharacter input, save the redacted body, and compare against normal/no-match. If returning 500 or `[]` instead of the expected four rows, explain investigation steps.

### Task 15 — ZAP 0 Alerts

ZAP passive reports no SQLi while HTTP History holds request/response proving cross-owner rows. Distinguish scanner alerts from manual DAST confirmation.

### Task 16 — Source Remediation

Replace raw concatenation with JDBC placeholders/bound values. If the API adds a dynamic sort column, how must it be handled?

### Task 17 — Red/Green Test

Run JUnit test `sqlMetacharactersRemainLiteralData` on vulnerable and patched builds; record actual before/after and normal controls.

### Task 18 — DAST Retest

Stop the old app, start the patched one, reset fixtures, and run the same requests through ZAP. Why must old run history not be reused?

### Task 19 — Comparable Semgrep Scan

Compare tool/rule/source scope before and after. If the finding disappeared because `OrderRepository.java` was ignored, what is the right verdict?

### Task 20 — Comparable CodeQL Scan

Build a new DB for the patched SHA and run the same query suite. If the query originally lacked coverage/didn't alert, why does "0→0" not prove a fix?

### Task 21 — SQLi vs BOLA

If a query is parameterized yet omits the owner filter so an still sees ID4, is the flaw SQL injection or authorization? Write a separate regression test.

### Task 22 — HTTP 500 Is Insufficient

A quote input produces 500 without returning data. What evidence is needed before confirming SQLi?

### Task 23 — Triage Record

Populate record `LAB-SQLI-001` with source SHA, SAST trace, DAST controls, ZAP History, and reviewer verdict; keep `NOT_RUN` where unexecuted.

### Task 24 — Known FN

Manual SQLi proof exists yet CodeQL misses it. List at least four causes: parser/extractor, source model, sink model, query filter/suite.

### Task 25 — CI Gate

Design jobs for JUnit, Semgrep, CodeQL, targeted DAST, and evidence aggregation. If auth is unverified or a scanner times out, what is the final verdict?

### Task 26 — Protecting Reports

Identify HTTP headers/response fields requiring redaction, restricted artifact access, retention, and audit owner.

### Task 27 — Positive Unsafe Control

Write one vulnerable fixture and one safe fixture for the detector. If rules are disabled and report 0 alerts, can the detector regression PASS?

### Task 28 — Five-Sentence Report

Write exactly five sentences: **source**, **sink**, **actual runtime proof**, **root-cause fix**, **verification/limitations**. Never state "confirmed" without observed behavior.

### Task 29 — Valid Input with Apostrophe

With `q=O'Reilly`, the patched query throws no parse error and returns `[]` if no match exists. Why can blacklisting quotes break valid usage?

### Task 30 — Tool Disagreement

Post-patch, Semgrep still alerts, CodeQL stays silent, and DAST responds `[]`. State what must be checked before closing the finding: exact source, match reason, DB revision, rule/fixture coverage, and expected controls.

## 29. Practice Evaluation Rubric — 100 Points

| Category | Points | Evidence |
|---|---:|---|
| Safe lab preflight | 10 | Local-only, H2 synthetic, two QA identities |
| Source→sink trace | 15 | HTTP q, propagation, SQL grammar, JDBC sink |
| Semgrep/CodeQL evidence | 15 | Tool/rule/version, actual output or truthful NOT_OBSERVED |
| HTTP controls | 15 | An/Binh/no-match/anonymous, actual responses |
| ZAP-proxied DAST evidence | 10 | History entries, right target, and redacted content |
| Parameter-binding fix | 10 | Bound values, no untrusted SQL syntax concat |
| Regression tests/retest | 10 | Vulnerable fails, patched passes, normal controls preserved |
| Comparable scan coverage | 5 | Required files/rules/positive fixtures still active |
| Finding report/limitations | 5 | Reviewer decision, root cause, evidence, and gaps |
| CI/privacy handling | 5 | Fail-closed execution, redaction, cleanup |

**Do not award full practical credit by copying expected outputs.** If a tool could not run due to missing environment support, record `NOT_RUN` and log the limitation. Learners can be graded on static analysis without marking full SAST→DAST proof complete.

### 29.1. Mandatory Mistakes to Correct Regardless of Total Score

- Scanning production or unauthorized services.
- Using real credentials/data or publishing the vulnerable app to the Internet.
- Enabling active scan outside approval/budget.
- Exposing ZAP APIs or raw HTTP sessions containing Authorization.
- Claiming confirmed without runtime controls and evidence.
- Deleting/disabling SQLi rules or excluding repositories to make reports green.
- Suppressing failing tests/copying stale CodeQL DBs then marking FIX_VERIFIED.
- Leaving the vulnerable service running after the lab.

## 30. Handoff Checklist from SAST Trace to FIX_VERIFIED

### 30.1. Safe Environment and Test Identities

- [ ] App is an authorized local/ephemeral lab, not production.
- [ ] In-memory H2 contains the exact four synthetic rows per fixture.
- [ ] Users an and binh use dedicated test credentials with zero real data.
- [ ] Service binds loopback/private network only, not exposed to Internet.
- [ ] No external database, real payment/email/queue integrations enabled.
- [ ] ZAP listener is local, scoped strictly to the app; no unapproved active scans.
- [ ] App build/SHA, Java/Maven/tool versions, and scan run ID recorded.
- [ ] No read/test payloads sent to out-of-scope hosts.

### 30.2. Source and SAST Trace

- [ ] Client-controlled `q` identified from `@RequestParam`.
- [ ] Owner obtained from trusted authentication, not a request parameter.
- [ ] Accurate trace: controller→repository→SQL construction→JDBC sink.
- [ ] Distinguished value concatenation from constant SQL literals.
- [ ] Semgrep rule ID/claim/engine/source scope recorded.
- [ ] CodeQL database built from the exact source revision.
- [ ] SQL injection QL suite/queries actually executed.
- [ ] Required Java files/methods present in parser/extractor.
- [ ] Tool errors, skips, timeouts, and suppressions inspected.
- [ ] No fabricated `codeFlows` when queries do not emit paths.
- [ ] Zero alerts not inferred as security PASS.

### 30.3. Runtime Evidence and Controls

- [ ] Anonymous requests receive `401` per policy.
- [ ] An searching red-notebook sees only ID1.
- [ ] Binh searching red-notebook sees only ID4.
- [ ] An searching missing receives `[]`.
- [ ] Test inputs URL-encoded, executed solely against synthetic H2.
- [ ] Actual responses/bodies saved, never copied from expected.
- [ ] ZAP History holds matching proxied requests, not bypassed via `NO_PROXY`.
- [ ] Exact host/port/route/identity and same build verified.
- [ ] Injection verdict pairs SQL semantics trace with response violation.
- [ ] Standalone HTTP 500/timing/401 not treated as confirmed SQLi.
- [ ] ZAP passive 0 alerts not used to refute manual DAST proof.
- [ ] Sensitive headers, cookies, and credentials redacted.

### 30.4. Fix and Re-Verification

- [ ] Raw SQL concat of untrusted `q` replaced with `?` placeholders and bound values.
- [ ] Neither `trim()`, quote blacklists, nor custom quote escaping used as the fix.
- [ ] Normal search still works, not returning `[]` for everything.
- [ ] JUnit test catches bug on vulnerable build and passes on patched build.
- [ ] Auth/user fixtures and data identical before and after.
- [ ] Old vulnerable process stopped before running patched app.
- [ ] DAST retest uses identical route/identity/input and freshest History.
- [ ] No rows from binh returned when an searches invalid labels post-patch.
- [ ] Labels with apostrophes treated as data, not SQL syntax.
- [ ] Semgrep and CodeQL rescans use exact source SHA/ruleset.
- [ ] CodeQL after DB does not reuse the before-commit database.
- [ ] Required unsafe fixtures still detected and safe controls silent on false claims.
- [ ] No excludes/suppressions added just to make findings disappear.
- [ ] Reviewer inspected code diff, actual tests, and remaining limitations.

### 30.5. Reporting and Gate

- [ ] Logical finding ID, CWE-89, source/propagation/sink, and root cause present.
- [ ] TP/FP/INCONCLUSIVE have fitting reasons and evidence.
- [ ] Detection status separated from remediation status; accepted risk is not false positive.
- [ ] Report lists target build SHA, tool/rule versions, and test dataset.
- [ ] Authorized ZAP history ref attached or honestly marked `NOT_RUN`.
- [ ] CI evaluates execution, coverage, and blocking risk as separate axes.
- [ ] Failed tests, scanner errors, and auth failures never marked PASS.
- [ ] Reports/artifacts contain no secrets beyond data policy.
- [ ] Lab, H2, ZAP sessions, and synthetic resources cleaned up.
- [ ] `FIX_VERIFIED` used only when source, tests, DAST, and coverage all pass.

## 31. Summary: End-to-End Evidence from Code to Runtime

This exercise requires a reproducible evidence chain:

```text
CLIENT-CONTROLLED SOURCE (HTTP q)
    ↓
CONTROLLER / REPOSITORY PROPAGATION
    ↓
UNSAFE SQL STRING CONCATENATION
    ↓
JDBC EXECUTION SINK
    ↓
H2 RESPONSE VIOLATES EXPECTED OWNER FILTER
    ↓
PREPARED STATEMENT WITH BOUND VALUES
    ↓
SAME-INPUT HTTP / ZAP RETEST
    ↓
COMPARABLE SAST SCAN + JUNIT REGRESSION
    ↓
FIX_VERIFIED WITH DECLARED SCOPE
```

**Semgrep** detects static anti-patterns while teaching how to recognize false positives from structural rules. **CodeQL** reads dataflow/taint paths when queries and models genuinely support them; never invent SARIF hops. **OWASP ZAP** proxies and observes HTTP runtime, yet **need not emit a SQLi alert on its own to capture manual DAST evidence**. H2/JUnit maintain positive/negative controls, while CI/CD aggregates exact versions, scope, artifacts, and verdicts.

If user `an` searches a non-existent label and the vulnerable lab returns `binh`'s rows, source SQL construction explains the mechanism and normal controls PASS—forming strong empirical evidence. After the parameter-binding patch, input can no longer alter grammar and normal searches still work. **If unexecuted or missing a key link, record `NOT_RUN`/`INCONCLUSIVE`**. The ultimate goal is fixing the true root cause, measuring actual behavior, and never mistaking a green dashboard for a secure application.

## References

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — injection testing methodology and behavioral verification.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — prepared statements, parameter binding, and identifier allowlists.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — role of validation in defensive design.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — object/field/function authorization and API risks.
- [MITRE CWE-89](https://cwe.mitre.org/data/definitions/89.html) — SQL command injection weakness.
- [Spring Framework JDBC](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html) — `JdbcTemplate` query methods and parameter binding.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — authenticated principals, HTTP Basic, and security test support.
- [Spring Boot Testing](https://docs.spring.io/spring-boot/reference/testing/) — `@SpringBootTest` and MockMvc integration tests.
- [H2 Database Reference](https://h2database.com/html/main.html) — embedded/in-memory H2 behavior.
- [Semgrep Documentation](https://semgrep.dev/docs/) — static rules, structural matching, taint detection, and CLI.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — patterns, metavariables, and rule authoring.
- [CodeQL Documentation](https://codeql.github.com/docs/) — Java queries, database extraction, dataflow, and SARIF.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — source/sink, taint, and path semantics.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — database creation, queries, and report formats.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — local proxy, HTTP History, passive/active scans, and Contexts.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — reproducible scan plans and CI reporting.
- [ZAP Docker Documentation](https://www.zaproxy.org/docs/docker/) — containerized scanning and network considerations.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — detecting, remediating, and verifying security findings in the SDLC.
