# Building a Vulnerable Java/Spring Test Application with Synthetic Data

## Lab Objectives

To understand how **SAST** and **DAST** complement each other, we need an application with **source code to analyze**, **a running API to observe**, **deliberately planted security flaws**, and **safe test data**. If you only look at scanner screenshots, it is easy to mistake an alert for a verified vulnerability. If you only send HTTP requests without knowing the source code, it is difficult to determine the root cause and how to fix it.

This exercise belongs to the **Hands-On Exercises** chapter of the **DEVSECOPS_SAST_DAST** module: distinguishing SAST from DAST, verifying vulnerabilities with **Semgrep, CodeQL, OWASP ZAP**, and connecting results to **CI/CD**. We build a small **Java/Spring Boot + H2 in-memory** application with three *deliberate* weaknesses used as samples: concatenating input into SQL, missing object-level authorization checks, and inserting unencoded input into HTML. Each weakness includes sample data, a safe verification check, a remediation approach, and regression criteria.

**Mandatory rule:** the vulnerable application **must run only on your personal machine or an approved isolated lab/staging environment**, using only synthetic data and test accounts. **Do not deploy to the Internet/production, do not use real data, and do not scan third-party systems**. All requests in this exercise target the loopback host **127.0.0.1**; if using a container, you must verify port bindings and an isolated network before running.

After this exercise, you will be able to:

- Build a Maven/Spring Boot structure with **Web, JDBC, Security, H2, and Test**.
- Load synthetic data, separate the **qa-a** and **qa-b** accounts, and confirm that no real accounts are used.
- Read the three deliberate flaws in code and predict the **source, sink, trust boundary, and authorization context**.
- Test the API with **harmless HTTP requests**, while distinguishing **valid responses, business errors, and security signals**.
- Run SAST with Semgrep/CodeQL and DAST with ZAP within the **authorized** scope; do not assume any single tool will always find all three flaws.
- Record evidence, explain **true positive/false positive/false negative**, fix the root cause, and create regression tests.
- Design a CI/CD gate that distinguishes **scanner errors, insufficient coverage, and real findings**.

## 1. What Is in the Lab?

We will create a project named **spring-sast-dast-lab** with the following endpoints:

| Endpoint | Principal | Function | What to Learn |
| --- | --- | --- | --- |
| GET /api/lab/ping | Anonymous | Returns lab liveness information | Verify the right host/port |
| GET /api/lab/orders/search?title=... | qa-a or qa-b | Searches synthetic orders | **Flaw L1:** concatenating input into SQL |
| GET /api/lab/orders/{id} | qa-a or qa-b | Reads a single order by ID | **Flaw L2:** missing owner check |
| GET /api/lab/preview?note=... | qa-a or qa-b | Returns HTML simulating a preview | **Flaw L3:** missing HTML escaping |

There are no **DELETE, payment, email-sending, file-upload, OS command execution, or Internet-connecting** endpoints. Requests only read from H2 in-memory, apart from temporary effects on application caches/logs. This reduces risk when using DAST, but **does not waive rate-limiting and scope requirements**.

### Three Observation Layers

~~~mermaid
flowchart LR
    A["Java/Spring source code"] --> B["Semgrep / CodeQL (SAST)"]
    A --> C["Maven build + unit tests"]
    C --> D["Spring Boot + H2 loopback"]
    E["Synthetic requests + two test users"] --> D
    D --> F["ZAP passive/manual DAST"]
    B --> G["Findings + code evidence"]
    F --> H["HTTP observations + role/fixture evidence"]
    G --> I["Triage / fix / regression / CI"]
    H --> I
~~~

**A finding does not equal a successful exploit.** L1 and L3 can be strongly inferred from source and checked with harmless input. L2 requires an **authorization matrix and two principals**, not just running a spider.

## 2. Safety Scope and Stop Criteria

Before installing dependencies, confirm the following:

1. The lab runs on a **machine you control**, not on a publicly accessible network.
2. The target is **http://127.0.0.1:18080**. Do not change it to a real domain without explicit authorization.
3. **server.address=127.0.0.1** and firewall/container port bindings do not expose the service.
4. The database is **H2 in-memory**; do not use connection details for a real Postgres/MySQL/SQL Server.
5. All **IDs, names, owner details, usernames, and passwords** in this exercise are synthetic.
6. Do not enable indiscriminate active scans; limit duration, request count, and concurrency.
7. If using a proxy/ZAP, only allow **the loopback host + the exact base path**.
8. When exporting HTTP history, **redact Authorization** and any session/test credentials before sharing.
9. If out-of-scope requests, abnormal load, excessive 5xx responses, or the wrong target appear, **stop testing**.
10. When finished, shut down the application, delete temporary datasets created by the run, and retain sanitized reports.

### Checking "Do Not Use Production by Mistake"

~~~text
EXPECTED:
  Host       = 127.0.0.1
  Port       = 18080
  Data store = jdbc:h2:mem:training
  Principals = qa-a, qa-b
  Dataset    = synthetic-only
  Scope      = /api/lab/**

STOP:
  Any real customer data
  Any external host or unexpected redirect
  Any real user credential
  Any destructive, payment or messaging side effect
~~~

This is a **lab contract**, not a command or native scanner configuration. DAST with ZAP still generates traffic: from **Proxy/passive analysis** to **active scan** there are different levels of impact; only escalate to active when you have an approved environment and test budget.

## 3. Architecture and Project Layout

The example uses **Java 21**, **Maven 3.9+**, and a pinned Spring Boot 3.5.x version suitable for the training environment. **3.5.7** in the POM below is a sample version to reproduce the structure; when practicing, verify the version is available in the Maven repository, supported by your organization, and free of advisories requiring action. Do not blindly pick "latest" without checking just because the exercise is about security.

~~~text
spring-sast-dast-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/lab/training/
│   │   │   ├── LabApplication.java
│   │   │   ├── LabSecurityConfig.java
│   │   │   └── LabController.java
│   │   └── resources/
│   │       ├── application.yml
│   │       ├── schema.sql
│   │       └── data.sql
│   └── test/
│       └── java/lab/training/
│           └── LabBehaviorTest.java
└── security/
    └── semgrep-lab.yml           # Created by you when reaching the SAST section
~~~

**The diagram only describes files the learner will create in their own lab project.** In this documentation-authoring workflow, only the lesson's Markdown file is edited; these actual project files are not created.

### Role of Each Component

- **Spring Web:** HTTP routes for ZAP and curl to observe.
- **Spring JDBC/JdbcTemplate:** clear SQL construction, contrasting string concatenation with bind parameters.
- **Spring Security:** HTTP Basic with two *test-only* accounts, so missing owner checks are not confused with a complete lack of authentication.
- **H2 in-memory:** synthetic data that disappears when the application stops, requiring no external database service.
- **Spring Test/Security Test:** proves behavior before/after remediation and prevents regressions.
- **Semgrep:** demonstrates structural rules matching specific code patterns.
- **CodeQL:** practices Java code extraction, viewing query results, and dataflow model limitations.
- **ZAP:** observes HTTP behavior on the running application; not used to infer comprehensive coverage.

## 4. Declaring Maven Dependencies

Create **pom.xml** with the following content:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.7</version>
    <relativePath/>
  </parent>

  <groupId>lab.training</groupId>
  <artifactId>spring-sast-dast-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <name>spring-sast-dast-lab</name>
  <description>Local-only synthetic SAST/DAST training application</description>

  <properties>
    <java.version>21</java.version>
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
~~~

In real projects, use **Maven Wrapper or a pinned toolchain**, check dependencies/transitive advisories, and do not assume this example version is the newest/safest choice for production. Do not use a deliberately vulnerable sample as a template for a new application.

## 5. Initializing the Application and Configuring Loopback-Only Listening

**LabApplication.java**:

~~~java
package lab.training;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LabApplication {
    public static void main(String[] args) {
        SpringApplication.run(LabApplication.class, args);
    }
}
~~~

**application.yml**:

~~~yaml
server:
  address: 127.0.0.1
  port: 18080

spring:
  datasource:
    url: "jdbc:h2:mem:training;DB_CLOSE_DELAY=-1"
    driver-class-name: org.h2.Driver
    username: sa
    password: ""
  sql:
    init:
      mode: always
  h2:
    console:
      enabled: false

logging:
  level:
    root: INFO
    org.springframework.security: WARN
~~~

**sa** with an empty password is only for an **isolated in-memory H2 lab**; never carry this configuration over to a real DB or deployment. Do not expose the H2 web console to the network, and do not enable raw HTTP logging that captures Basic Authorization.

### Pre-Run Environment Check

~~~bash
java -version
mvn -version
mvn -q -DskipTests package
~~~

The **mvn package** command downloads dependencies in the learner's environment, so a trusted Maven repository is required. If the build fails due to version, proxy, or JDK issues, fix the toolchain and record **BUILD_FAILURE**; do not claim SAST/DAST passed when the application has not built.

## 6. Two Test Accounts with Spring Security

**LabSecurityConfig.java**:

~~~java
package lab.training;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class LabSecurityConfig {
    @Bean
    SecurityFilterChain labSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/lab/ping").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS));

        // Do not broadly disable CSRF. The lab currently only has GET endpoints.
        return http.build();
    }

    @Bean
    PasswordEncoder testPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService testUsers(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("qa-a")
                .password(encoder.encode("lab-only-a"))
                .roles("USER")
                .build(),
            User.withUsername("qa-b")
                .password(encoder.encode("lab-only-b"))
                .roles("USER")
                .build());
    }
}
~~~

The two passwords **lab-only-a** and **lab-only-b** are *public, valueless fixtures* in the example. They are **not a secrets management approach**: do not reuse them in real environments; real accounts require a secret store/test identity provider and controlled credential lifecycle.

### Why Is Real Authentication Still Needed in the Lab?

If you test permissions using only a client-supplied header like **X-User: qa-a**, the server can be spoofed from the start. Using HTTP Basic with Spring Security demonstrates:

1. **Authentication works:** without credentials, private endpoints must be rejected.
2. **Authorization can still be wrong:** a successfully logged-in user is not necessarily allowed to read another user's resources.
3. **Fixing authorization** must rely on **the server-established Authentication**, not on a query/header containing an arbitrary client-supplied username.

This is a **loopback-only HTTP Basic demo**; real systems must use HTTPS, no hardcoded secrets, and appropriate authentication/authorization mechanisms. If POST/PUT/DELETE or cookie-based sessions are added later, proper CSRF protection must be designed; do not take this GET-only demo configuration as a production template.

## 7. Creating Tables and Synthetic Data

**schema.sql**:

~~~sql
DROP TABLE IF EXISTS lab_orders;

CREATE TABLE lab_orders (
    id BIGINT PRIMARY KEY,
    owner VARCHAR(60) NOT NULL,
    title VARCHAR(100) NOT NULL,
    total_cents BIGINT NOT NULL
);
~~~

**data.sql**:

~~~sql
INSERT INTO lab_orders (id, owner, title, total_cents) VALUES
    (101, 'qa-a', 'Alpha notebook', 12500),
    (102, 'qa-a', 'Red pencil', 2500),
    (201, 'qa-b', 'Beta notebook', 15500),
    (202, 'qa-b', 'Orange folder', 8700);
~~~

This table has **four completely synthetic records**, with money represented as **total_cents** to avoid rounding errors; there are **no emails, phone numbers, bank accounts, real user passwords, or real identifiers**.

### Data Contract

| ID | Owner | Title | Used in Case |
| --- | --- | --- | --- |
| 101 | qa-a | Alpha notebook | Valid search by USER-A |
| 102 | qa-a | Red pencil | Verify dataset A has multiple records |
| 201 | qa-b | Beta notebook | USER-B baseline and permission comparison |
| 202 | qa-b | Orange folder | Authorization test USER-A → B's resource |

**Ownership rule:** qa-a may only read orders with **owner=qa-a**; qa-b may only read **owner=qa-b**. This is the **lab's business policy**, not something Spring Security infers automatically from the username.

By default, H2 only lives within the process; when the application stops, the data disappears. The scripts recreate the data on every startup. Do not use this illustrative **DROP TABLE** pattern on a database with real data or a schema outside the lab.

## 8. Controller Deliberately Containing Three Weaknesses

**LabController.java**:

~~~java
package lab.training;

import java.util.List;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/lab")
public class LabController {
    private final JdbcTemplate jdbc;

    public LabController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record OrderView(
        long id, String owner, String title, long totalCents) {}

    private static final RowMapper<OrderView> ORDER_MAPPER =
        (rs, rowNum) -> new OrderView(
            rs.getLong("id"),
            rs.getString("owner"),
            rs.getString("title"),
            rs.getLong("total_cents"));

    @GetMapping("/ping")
    public Map<String, String> ping() {
        return Map.of(
            "service", "spring-sast-dast-lab",
            "dataset", "synthetic-only");
    }

    // LAB-L1: deliberately concatenates user data into SQL syntax.
    @GetMapping("/orders/search")
    public List<OrderView> search(@RequestParam String title) {
        return jdbc.query(
            "SELECT id, owner, title, total_cents FROM lab_orders WHERE title='" +
                title + "'",
            ORDER_MAPPER);
    }

    // LAB-L2: requires authentication, but does not check owner.
    @GetMapping("/orders/{id}")
    public ResponseEntity<OrderView> getOrder(@PathVariable long id) {
        List<OrderView> rows = jdbc.query(
            "SELECT id, owner, title, total_cents FROM lab_orders WHERE id=?",
            ORDER_MAPPER, id);
        return rows.isEmpty()
            ? ResponseEntity.notFound().build()
            : ResponseEntity.ok(rows.get(0));
    }

    // LAB-L3: input is not encoded when inserted into HTML.
    @GetMapping(value = "/preview", produces = MediaType.TEXT_HTML_VALUE)
    public String preview(@RequestParam String note) {
        return "<!doctype html><html><body><p>" +
            note + "</p></body></html>";
    }
}
~~~

**WARNING: This is deliberately INSECURE code for learning detection and remediation.** Do not copy this class into a real product, and do not run it outside an isolated lab.

### Why Is the Code Actually Vulnerable?

| Label | Data Flow | Weakness | Consequence to Verify |
| --- | --- | --- | --- |
| **L1 — SQL construction** | HTTP title → Java concatenation → JdbcTemplate query | Input is placed in **SQL text**, not a bind value | User data can alter query syntax |
| **L2 — object authorization** | Authenticated user → client-chosen id → SELECT by id | Missing owner/tenant condition | USER-A can read USER-B's order |
| **L3 — HTML encoding** | HTTP note → string concat → text/html | Input is not HTML-encoded in text-node context | User content can be interpreted by browser as markup |

L1 is an **injection** flaw, L2 is **Broken Object Level Authorization (BOLA/IDOR)**, and L3 is a **reflected cross-site scripting** risk depending on context/browser/protections. **Note:** the deliberately vulnerable **search** method also fails to filter by owner, so it has a cross-user data disclosure path even with a valid title. In the L1 fix, we **also add owner=?**; the L2 fix separately handles reading by **id**. Vulnerability class names are source-derived hypotheses and must be distinguished from **proven real-world exploitation**.

## 9. Running the Application Locally

After creating the proper package/classes/resources:

~~~bash
mvn -q clean test
mvn spring-boot:run
~~~

By default, the application listens on **127.0.0.1:18080**. In another terminal:

~~~bash
curl --noproxy "*" -i http://127.0.0.1:18080/api/lab/ping
~~~

Expected:

~~~http
HTTP/1.1 200
Content-Type: application/json

{"service":"spring-sast-dast-lab","dataset":"synthetic-only"}
~~~

Default headers and JSON whitespace may vary; byte-for-byte response comparison is not needed. What matters is **the right host/port**, lab content, and no redirects to external services.

**Windows PowerShell:** you can use **curl.exe** instead of **curl** to avoid alias differences in PowerShell environments. In Linux/macOS shells, the commands above use standard curl.

### Verifying Authentication

Without passing credentials:

~~~bash
curl --noproxy "*" -i \
  http://127.0.0.1:18080/api/lab/orders/101
~~~

Expect **401 Unauthorized** for the order API.

Using **lab-only** credentials:

~~~bash
# The user/password pair below is synthetic and valid only in the loopback lab.
curl --noproxy "*" -i \
  --user "qa-a:lab-only-a" \
  http://127.0.0.1:18080/api/lab/orders/101
~~~

Expect **200** with JSON containing **id=101, owner=qa-a**.

Note: placing passwords on the command line can expose them in **shell history, process lists, and CI logs**. Only do this directly with **synthetic fixtures**. For real secrets, use an appropriate prompt/credential manager mechanism and do not put plaintext in commands.

## 10. Mapping Test Points Before Running Scanners

~~~mermaid
flowchart TD
    A["GET /api/lab/orders/search"] --> B["HTTP title = untrusted source"]
    B --> C["String concatenation"]
    C --> D["JdbcTemplate SQL execution sink"]
    E["GET /api/lab/orders/{id}"] --> F["Authenticated principal"]
    E --> G["Client-controlled order ID"]
    F --> H{"Owner check?"}
    G --> H
    H -->|Missing in vulnerable version| I["Cross-owner data disclosure"]
    J["GET /api/lab/preview"] --> K["HTTP note input"]
    K --> L["text/html response without escaping"]
~~~

For these three paths, answer these questions before using tools:

1. **Which inputs are untrusted?** Title, path ID, note.
2. **Which permissions must the server check?** The principal and the order's owner.
3. **Which sinks are sensitive?** SQL execution and HTML text response.
4. **Which environment holds the data?** Only synthetic H2 on loopback.
5. **What is the valid test (positive baseline)?** Searching Alpha notebook as qa-a; reading order 101 as qa-a; previewing plain text.
6. **What is the negative/policy-violation test?** USER-A reading ID 202 belonging to USER-B; HTML input with harmless markup to verify encoding.
7. **What are signs of an incomplete scanner run?** Build failure, Semgrep parser error, CodeQL DB missing source, ZAP lacking Basic auth or unable to reach loopback.

## 11. Testing L1: SQL String Concatenation from Untrusted Data

### 11.1. Valid Baseline First

On a Linux/macOS terminal on the lab machine:

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "title=Alpha notebook" \
  "http://127.0.0.1:18080/api/lab/orders/search"
~~~

The expected result is a JSON array containing **order 101**. Using **--data-urlencode** ensures spaces are transmitted properly; do not construct URLs by concatenating unencoded strings.

### 11.2. Checking Handling of a Harmless Quote Character

Suppose a customer has an item named **O'Brien test item** in the synthetic dataset. A proper search implementation must treat the apostrophe as a **data character**, without altering SQL syntax.

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "title=O'Brien test item" \
  "http://127.0.0.1:18080/api/lab/orders/search"
~~~

With the **deliberately vulnerable** version, the query is constructed as SQL with an unbound quote, easily causing a **SQL syntax error** and an error response. **This is only an input-handling test and a signal of dangerous concatenation, not complete proof that a specific SQL injection exploit succeeded.** The primary basis for concluding root cause is **the code concatenating HTTP input into the SQL statement before execution**.

**Do not test payloads that drop tables, read system schemas, or pivot to other databases**. With the lab's in-memory H2, simply inspect the code, identify the sink, and verify the correctness of the bind-parameter fix.

### 11.3. Separating Evidence

| Evidence Type | Content |
| --- | --- |
| **Source** | @RequestParam title enters string concatenation before JdbcTemplate.query |
| **Sink** | JDBC query execution running the constructed SQL text |
| **Runtime baseline** | Valid title returns the seeded record |
| **Runtime negative** | Title with a quote causes a query processing error in the vulnerable version |
| **Remediation** | Pass title as a bind parameter; do not construct SQL syntax from user input |
| **Retest** | New code + query test with quote + Semgrep/CodeQL rescan |

When writing a finding, you should not claim "extracted the entire database" if you neither performed it nor have evidence for it.

## 12. Testing L2: Authenticated Users Can Still Lack Object Read Permissions

Flaw L2 is often missed if requests are only sent with one account. You must have **at least two principals** and a resource belonging to another user.

### 12.1. USER-B Reads Their Own Record

~~~bash
curl --noproxy "*" -i \
  --user "qa-b:lab-only-b" \
  "http://127.0.0.1:18080/api/lab/orders/202"
~~~

Expect **200** with **owner=qa-b**.

### 12.2. USER-A Reads the Same Record Belonging to USER-B

~~~bash
curl --noproxy "*" -i \
  --user "qa-a:lab-only-a" \
  "http://127.0.0.1:18080/api/lab/orders/202"
~~~

In the deliberately vulnerable version, the response can also be **200** and reveal the record with **owner=qa-b**. Per the **lab policy** (a USER may only read their own orders), this is concrete evidence of **Broken Object Level Authorization**: authentication occurred, but **object-level authorization is missing**.

### 12.3. Expected/Observed Matrix

| Principal | Object ID | Actual Owner | Policy Expected | Vulnerable Observed |
| --- | ---: | --- | --- | --- |
| qa-a | 101 | qa-a | 200 + own record | 200 |
| qa-a | 202 | qa-b | 403 or 404, no body leak | **200 + record B** |
| qa-b | 202 | qa-b | 200 + own record | 200 |
| qa-b | 101 | qa-a | 403 or 404 | **200 + record A** |
| Anonymous | 101 | qa-a | 401 | 401 |

In the table, **403/404** are two valid approaches depending on the API contract for denying unauthorized access; this exercise's fix chooses **404** so the detail API does not disclose the existence of the record.

**Do not assess BOLA by swapping an arbitrary ID and only looking at the HTTP status.** You must verify the exact **principal**, **fixture owner**, **response body**, and **side effects**. Also do not use an ADMIN account in place of USER-B if you want to test regular USER permissions.

## 13. Testing L3: HTML Can Contain Unencoded Input

In the preview endpoint, the user supplies **note** text to display inside a **p** tag of an HTML page. With the current implementation, the input is inserted verbatim into the HTML response.

### Testing with Harmless Markup, Without JavaScript

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "note=<em>synthetic preview</em>" \
  "http://127.0.0.1:18080/api/lab/preview"
~~~

In the vulnerable version, the response contains **<em>synthetic preview</em>** as an **HTML element**, instead of displaying **<** and **>** as text. This check detects **missing encoding in an HTML text-node context** without injecting JavaScript or opening a browser to execute scripts.

### Accurate Conclusion

- **Source:** @RequestParam note controlled by the HTTP client.
- **Sink:** **text/html** content returned by the server, parsed by the browser as HTML.
- **Observation:** harmless markup appears verbatim in the response.
- **Security hypothesis:** reflected XSS if script-capable input is processed under suitable conditions/browser.
- **Fix:** HTML-escape at the text output point or use a template renderer that auto-escapes for the right context.
- **Retest:** the markup string is displayed as text and does not become an element.

You should not call this "XSS successfully exploited" just because an **em** tag was rendered. For the sample code, failing to escape input at an HTML sink is a weakness to fix; asserting specific exploitation requires appropriate evidence and testing scope.

## 14. Unit/Integration Tests to Lock in Vulnerable-Version Behavior

Create **LabBehaviorTest.java** in **src/test/java/lab/training**:

~~~java
package lab.training;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class LabBehaviorTest {
    @Autowired
    MockMvc mvc;

    @Test
    void publicPingWorksWithoutCredentials() throws Exception {
        mvc.perform(get("/api/lab/ping"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.dataset").value("synthetic-only"));
    }

    @Test
    void orderNeedsAuthentication() throws Exception {
        mvc.perform(get("/api/lab/orders/101"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void userAReadsOwnOrder() throws Exception {
        mvc.perform(get("/api/lab/orders/101")
                .with(httpBasic("qa-a", "lab-only-a")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("qa-a"));
    }

    @Test
    void labL2DemonstratesMissingOwnerCheck() throws Exception {
        // DEMO ONLY FOR THE DELIBERATELY VULNERABLE VERSION!
        mvc.perform(get("/api/lab/orders/202")
                .with(httpBasic("qa-a", "lab-only-a")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("qa-b"));
    }

    @Test
    void labL3DemonstratesUnescapedHtml() throws Exception {
        // DEMO ONLY FOR THE DELIBERATELY VULNERABLE VERSION!
        mvc.perform(get("/api/lab/preview")
                .param("note", "<em>synthetic preview</em>")
                .with(httpBasic("qa-a", "lab-only-a")))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("<em>synthetic preview</em>")));
    }
}
~~~

### Why Have Tests Confirming Insecure Behavior?

The two tests **labL2...** and **labL3...** describe **the behavior of the deliberately vulnerable version**, to prove the lab can reproduce the issues in a safe environment. **They are not security acceptance tests** for production. When fixing, you must **change these assertions** to the desired protective behavior and not leave tests enforcing buggy behavior.

While still on the vulnerable version, these tests can pass because they record the current state. That **does not mean the application is safe**; a green test suite only says the code did what the assertions requested.

### Execution

~~~bash
mvn -q test
~~~

When tests fail due to compilation, H2 init, or Security config, resolve **BUILD/TEST_FAILURE** first. Do not hide errors by deleting tests and marking them "verified."

## 15. Fixing L1: Bind Parameters, Do Not Concatenate Input into SQL

In **LabController.java**, add the import at the **top of the file**:

~~~java
import org.springframework.security.core.Authentication;
~~~

Then replace the **search** method in the class:

~~~java
@GetMapping("/orders/search")
public List<OrderView> search(
        @RequestParam String title, Authentication authentication) {
    return jdbc.query(
        "SELECT id, owner, title, total_cents FROM lab_orders " +
        "WHERE owner=? AND title=?",
        ORDER_MAPPER,
        authentication.getName(),
        title);
}
~~~

In the example above, the **SELECT template** is concatenated only from **two fixed string literals**, with no input concatenated. Both **owner** and **title** are passed as **bind parameters**, and owner is obtained from **the Authentication established by Spring Security**.

### Distinguishing Safe and Unsafe Code

| Code | Property |
| --- | --- |
| SQL text + HTTP title | SQL injection risk because data alters query syntax |
| SQL text + authentication.getName() | Still wrong because identity data should not be concatenated directly either |
| Fixed SQL template + bind title | Prevents title from controlling SQL structure |
| Fixed SQL template + bind owner + title | Prevents injection and restricts data by owner |

**Bind parameters do not automatically fix every authorization bug**. Therefore, this fix also adds the **owner=?** condition, matching the lab policy. In multi-tenant systems, resource/tenant/permission conditions are required per business policy, not just comparing usernames.

### Retesting Without Exploit Payloads

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "title=O'Brien test item" \
  "http://127.0.0.1:18080/api/lab/orders/search"
~~~

On the fixed version, the query should return **200 + []** (since that title is not in the fixture), rather than a SQL syntax error. With **title=Alpha notebook**, it still returns order 101; with **title=Beta notebook** under qa-a, it returns an empty list because the owner does not match.

### A Half-Baked Fix Mistake

~~~java
// WRONG: the value is still inside the SQL text, not a bind parameter.
String sql = "SELECT * FROM lab_orders WHERE title='" + title + "'";
return jdbc.query(sql, ORDER_MAPPER);
~~~

Do not rely on sanitizing quotes with a few custom rules: SQL encoding depends on dialect/context and often misses edge cases. Use JDBC parameter binding for **data values**, while non-bindable SQL parts such as **column names for sorting** must use an allowlist constant mapping and permission checks.

## 16. Fixing L2: Object Access Must Check the Owner

In **LabController.java**, replace **getOrder**:

~~~java
@GetMapping("/orders/{id}")
public ResponseEntity<OrderView> getOrder(
        @PathVariable long id, Authentication authentication) {
    List<OrderView> rows = jdbc.query(
        "SELECT id, owner, title, total_cents FROM lab_orders " +
        "WHERE id=? AND owner=?",
        ORDER_MAPPER,
        id,
        authentication.getName());
    return rows.isEmpty()
        ? ResponseEntity.notFound().build()
        : ResponseEntity.ok(rows.get(0));
}
~~~

Now when **qa-a** accesses ID **202** belonging to **qa-b**, the SQL query returns no records and the API returns **404**. When qa-a reads their own ID **101**, the API still returns 200.

### Three Check Layers to Maintain

1. **Authentication:** who is sending the request? Retrieved from server-side SecurityContext/Authentication.
2. **Authorization:** is this user allowed to perform the operation on this object?
3. **Data access isolation:** does the query apply the proper owner/tenant condition?

Do not use a query parameter like **?user=qa-a** or a client-supplied user ID header to make authorization decisions. Real systems also need **tenant IDs, object-level permissions, roles, order states, auditing, and race condition handling**. The lab is intentionally minimal and only illustrates an owner check.

### Why Choose 404 Instead of 403?

Both can be used depending on the API contract; 404 can reduce signals that disclose the existence of unauthorized resources. However, **status codes do not replace data isolation**: if returning 404 while still sending B's data in the body or logs to the client, it is still a bug.

## 17. Fixing L3: Context-Appropriate HTML Escaping

Add the import:

~~~java
import org.springframework.web.util.HtmlUtils;
~~~

Replace the preview method:

~~~java
@GetMapping(value = "/preview", produces = MediaType.TEXT_HTML_VALUE)
public String preview(@RequestParam String note) {
    String safeText = HtmlUtils.htmlEscape(note);
    return "<!doctype html><html><body><p>" +
        safeText + "</p></body></html>";
}
~~~

With **note=<em>synthetic preview</em>**, the HTML response is encoded roughly as:

~~~html
<!doctype html><html><body>
<p>&lt;em&gt;synthetic preview&lt;/em&gt;</p>
</body></html>
~~~

The browser displays **<em>synthetic preview</em>** as **text**, rather than interpreting it as an *em* element.

**Scope of the fix:** **HtmlUtils.htmlEscape** fits the **HTML text context** of the example. Do not use the same escaping for **JavaScript strings, CSS, URLs, HTML attributes, or DOM sinks** without analyzing the context. In real applications, prefer a template engine that auto-encodes per context, a Content Security Policy, and designs that avoid dangerous HTML APIs.

### Do Not "Fix" XSS by Breaking Output Semantics

- **Do not** switch all responses to text/plain if the business logic truly needs HTML without a design decision.
- **Do not** trust a regex blocking a few characters as a general solution.
- **Do not** skip encoding just because the input passed authentication.
- **Do not** mark a finding as false positive while source code still passes unencoded input into an HTML sink.

## 18. Converting Demo Tests into Security Regression Tests

After fixing L1–L3, the two assertions in Section 14 that deliberately confirmed buggy behavior **must be changed**. For example:

~~~java
@Test
void userACannotReadUserBOrderAfterFix() throws Exception {
    mvc.perform(get("/api/lab/orders/202")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isNotFound());
}

@Test
void previewEscapesHtmlTextAfterFix() throws Exception {
    mvc.perform(get("/api/lab/preview")
            .param("note", "<em>synthetic preview</em>")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isOk())
        .andExpect(content().string(
            containsString("&lt;em&gt;synthetic preview&lt;/em&gt;")));
}

@Test
void searchTreatsQuoteAsDataAfterFix() throws Exception {
    mvc.perform(get("/api/lab/orders/search")
            .param("title", "O'Brien test item")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isOk())
        .andExpect(content().json("[]"));
}

@Test
void searchCannotReadOtherOwnerDataAfterFix() throws Exception {
    mvc.perform(get("/api/lab/orders/search")
            .param("title", "Beta notebook")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isOk())
        .andExpect(content().json("[]"));
}
~~~

These are **test methods added into the LabBehaviorTest class** (not a standalone Java file). Imports and the **mvc** field are shared with the test class in Section 14. **Remove/replace the old tests checking vulnerable behavior**, otherwise the two sets of assertions will conflict after the fix.

### Proof Sequence

~~~text
VULNERABLE REVISION:
  Tests describing the bug -> may PASS
  Security acceptance tests -> FAIL as expected

FIXED REVISION:
  Demo tests describing the bug -> must be replaced/removed
  Security acceptance tests -> PASS
  Existing valid functional requests -> PASS
  Semgrep/CodeQL run -> review findings/residuals
  ZAP/manual negative tests -> correct principal/fixture
~~~

**"Tests pass before fix" does not mean the security gate passes.** Conclusions must follow the **expected security policy**, not just JUnit's green status.

### Post-Fix Verification Points

| Condition | Expected Safe-Version Behavior |
| --- | --- |
| Anonymous calls GET /orders/101 | 401 |
| qa-a calls GET /orders/101 | 200, owner=qa-a |
| qa-a calls GET /orders/202 | 404, no leak of owner=qa-b |
| qa-b calls GET /orders/202 | 200, owner=qa-b |
| qa-a searches title Alpha notebook | 200, ID 101 |
| qa-a searches Beta notebook | 200, empty array |
| Search with title containing a quote | 200, data is bound |
| Preview note containing harmless markup | Markup is HTML-escaped |
| Database/port/network | Synthetic local lab only |

Each test can serve as a **positive fixture or negative fixture** when designing custom SAST rules and DAST scripts. Only test committed behaviors; do not try to "burn" the environment with destructive payloads to manufacture evidence.

## 19. Starting SAST with Semgrep: A Structural Rule with Clear Scope

The first goal is not "enabling thousands of rules," but proving that a specific rule can detect a **known dangerous code structure** and remain silent once that structure is fixed.

Create **security/semgrep-lab.yml** in the learner's lab project:

~~~yaml
rules:
  - id: lab.spring.jdbc-query-concat
    languages: [java]
    severity: ERROR
    message: "LAB-L1: SQL text is concatenated with user-controlled data"
    metadata:
      category: security
      lab_issue: L1
      cwe: "CWE-89"
    pattern: |
      $JDBC.query(
        "SELECT id, owner, title, total_cents FROM lab_orders WHERE title='" + $TITLE + "'",
        $MAPPER
      )
~~~

This is a **very narrow structural rule for the lab**. It deliberately matches the exact Java pattern in L1; it is not a general injection detection rule and does not prove that **title** is controlled by the HTTP client. If query composition is refactored across multiple variables or another wrapper, this rule can **miss it**, so it must be combined with code review/dataflow modeling.

### Running on Code Before Fixing

~~~bash
semgrep --version
semgrep scan \
  --config ./security/semgrep-lab.yml \
  --json \
  --output semgrep-lab-results.json \
  ./src/main/java
~~~

Expect **the rule to match the L1 structure** if the Semgrep version/parser in use accepts the pattern syntax. If it does not match, inspect **pattern syntax, exact AST, path/config, parser errors, and source revision**, then refine the rule/test; **do not fabricate fake output**.

### After Fixing L1

Re-run the exact same command and record:

- Did the finding for the same rule disappear because the code no longer concatenates at the SQL sink?
- Or did the rule **fail to run, get its file excluded, or hit a parser error**?
- Do the endpoints still work properly per regression tests?

A comparison is only valid when **the source code, tool version, ruleset, and scope match**. "0 findings" after fixing is insufficient if the scanner did not actually analyze the controller.

### Moving from an Illustrative Rule to a Real Ruleset

In real projects, use an approved, version-pinned ruleset and examine:

- Java/Spring language features and actual JDBC/ORM/framework libraries.
- Appropriate taint/dataflow rules if supported by edition/capabilities.
- Custom wrappers, parameter binding, and semantic sanitizers.
- False positives/false negatives via **positive + negative fixtures**.
- Distinguishing **newly introduced** vs **newly detected** when changing rulesets.

Do not use a rule containing a literal string about **lab_orders** as the Quality Gate for an entire monorepo: it illustrates AST matching, not sufficient coverage for other SQL sinks.

## 20. CodeQL: Building a Java Database and Reading Static Results

CodeQL requires a **database representing built/extracted code**, then runs an appropriate query suite. Results depend on **CodeQL CLI version, extractor, build mode, query pack/library**, and the selected suite. The commands below are a **guide framework**; verify syntax against your pinned CodeQL CLI and organizational entitlements.

### 20.1. Checking Tool and Source Revision

~~~bash
codeql version
git rev-parse HEAD
mvn -q -DskipTests package
~~~

If there is no Git repository for the lab yet, record the **vulnerable/fixed version tag and source checksum** using an approved method; do not invent a non-existent commit SHA. The build must succeed before considering the database complete.

### 20.2. Creating the Database

~~~bash
codeql database create codeql-db-lab \
  --language=java-kotlin \
  --command="mvn -q -DskipTests package"
~~~

In Java/Maven, some CodeQL configurations may support automatic or buildless modes depending on environment, but **the lab record must state the actual build/extraction method used**. If database creation fails, source is missing, or zero files are extracted, mark **INCOMPLETE_SAST_COVERAGE**, not 0 findings.

### 20.3. Running a Query Suite

For example, with a suite available in installed/resolved query packs:

~~~bash
codeql database analyze codeql-db-lab \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=codeql-lab.sarif
~~~

**Query suite names and pack resolution can vary by CodeQL version/bundle**; verify the suite exists before running and use a pinned version. A small Java program **is not guaranteed to have all three flaws L1–L3 detected by every query pack**. L2 is business-permission logic often requiring custom models/tests; L3 may depend on rules/response-context models. CodeQL not alerting does not invalidate evidence from code review and authorization tests.

### 20.4. Reading SARIF Methodically

In SARIF, distinguish:

| Component | Purpose |
| --- | --- |
| **ruleId** | Rule/query that reported the result |
| **locations** | Primary code location recorded |
| **message** | Issue explanation |
| **codeFlows/threadFlows** (when present) | Source–sink path inferred by the static model |
| **runs/tool** | Tool and scan configuration |
| **artifactLocation.uri** | Referenced result file |
| **fingerprints/partialFingerprints** (when present) | Supports mapping findings across scans |

A **codeFlow is not an actual HTTP trace** and does not prove an attacker exploited the weakness. Conversely, **not having a codeFlow** does not automatically mean a finding is wrong: structural queries only report a location.

### Academic Expectation Table

| Case | Narrow Structural Semgrep | CodeQL Ruleset | HTTP Test |
| --- | --- | --- | --- |
| L1 SQL concatenation | May match per lab rule | May alert depending on query/model | Quote input + code review |
| L2 missing owner check | Lab rule does not check | Not guaranteed to detect business auth | **Two users + ID ownership** |
| L3 unescaped HTML output | Lab rule does not check | May alert if model matches | Benign markup + response context |

**Key takeaway:** define **each tool's question and scope** before treating alert counts as results.

## 21. DAST with ZAP: Starting with Real Traffic and Passive Analysis

ZAP observes the running application. For this lab, prioritize **ZAP Desktop + Proxy/History**, without running a blanket Active Scan yet.

### 21.1. Pre-Request Configuration

1. Start the application at **127.0.0.1:18080** and verify **/api/lab/ping**.
2. Open **ZAP Desktop** in a dedicated lab session.
3. Verify the **ZAP proxy listener** on loopback, e.g., **127.0.0.1:8080** if matching your ZAP session config.
4. Set **Context/include** to contain only **http://127.0.0.1:18080/api/lab/** and exclude all other hosts/ports.
5. Do not enable Active Scan or Internet-wide Spider; only send baseline requests from a proxy-configured terminal/browser.
6. If ZAP/curl/browser has **localhost proxy bypass**, verify settings so requests actually go through the proxy.
7. Use two test accounts in two separate sessions/profiles when testing BOLA.
8. Do not export raw Authorization headers into reports.

### 21.2. Sending a Request Through the Proxy

~~~bash
# Only when the ZAP listener is actually running on 127.0.0.1:8080.
# --noproxy "" prevents curl from bypassing the proxy for loopback.
curl --proxy http://127.0.0.1:8080 --noproxy "" \
  --user "qa-a:lab-only-a" \
  "http://127.0.0.1:18080/api/lab/orders/101"
~~~

Then in ZAP:

- Verify **History/Sites** shows host 127.0.0.1 and method GET.
- Verify **the response has owner=qa-a**, not an HTML login page.
- Inspect **passive scan alerts** if generated; they reflect actual observed HTTP messages.
- Record ZAP version/add-ons/rules, report ID, and scan scope.

The command uses **public synthetic lab credentials**; do not use this pattern with real passwords. If the terminal or proxy cannot reach loopback, fix **the network/proxy setup**, do not swap the host for production.

### 21.3. Testing L2 with ZAP Is More Than "Scanning a URL"

ZAP does not automatically know order **202** belongs to qa-b unless you supply the policy matrix and fixtures. In the lab:

1. Send **GET /orders/202** as **qa-b** and save the baseline response.
2. Switch to verified principal **qa-a**; keep ID **202**.
3. Send the same operation and compare the expected denial against the observed body.
4. Confirm the failure is due to **ownership**, not CSRF/session/stale token issues.
5. After fixing, verify **404** and confirm B's data does not appear in the response.

This is a **manual authorization regression**, not something considered complete just because ZAP spider found the endpoint.

### 21.4. Is Active Scanning Necessary in This Exercise?

**Not required.** Using **SAST, benign HTTP requests, ZAP passive observations, and tests** is sufficient to identify and fix the three flaws in the lab. If an instructor extends to active ZAP, there must be **testing authorization, an allowlist, request budget, low concurrency, method exclusions, and reset**. Do not run the ZAP API Scan packaged script in default mode without knowing it may run **Active Scan** after import.

In Docker, **127.0.0.1 inside a container is the container's loopback**, not automatically the host's loopback running Spring Boot. Do not widen port bindings to all network interfaces just so a scanner can connect; use a controlled lab network or ZAP Desktop as instructed.

## 22. Building a Findings Ledger: One Root Cause, Multiple Evidence Sources

Do not record "Semgrep 1 alert, CodeQL 1 alert, ZAP 1 alert" and assume there are **three independent vulnerabilities**. Tools may observe **the same root cause** or only see different layers. Keep raw findings and make reasoned correlation decisions.

| ID | Possible Evidence Sources | Root Cause | Triage |
| --- | --- | --- | --- |
| **LAB-L1** | Code review, Semgrep match, CodeQL if present | SQL text concatenates HTTP data | Check source–sink, JDBC binding |
| **LAB-L2** | Two test identities, HTTP response in ZAP | Missing owner check when SELECTing by ID | Compare expected/observed by owner |
| **LAB-L3** | Code review, HTML response with harmless markup | Missing escape in HTML text context | Check rendering after fix |

**Do not fabricate tool-specific rule IDs or mark Scanner PASS** when a tool has not run. Integration tests can verify a risk condition, but do not automatically produce a CodeQL result or ZAP alert.

### Sample LAB-L2 Record

~~~yaml
# Illustrative internal report schema, not ZAP native output.
finding:
  finding_id: "LAB-L2"
  source_revision: "record-actual-commit-or-checksum"
  environment: "local-loopback"
  weakness: "Broken Object Level Authorization"
  code_location:
    file: "src/main/java/lab/training/LabController.java"
    method: "getOrder"
  policy:
    rule: "USER can read only rows where owner == principal"
  test_case:
    principal: "qa-a"
    object_id: 202
    actual_owner: "qa-b"
    expected: "403 or 404, no cross-owner data"
    observed_on_vulnerable_lab: "200, owner=qa-b"
  verdict: "confirmed-on-synthetic-lab"
  fix: "bind owner and id in server-side query"
  expected_retest: "qa-a 404; qa-b 200"
  evidence: "restricted://training-lab/L2-redacted"
~~~

The **observed_on_vulnerable_lab** fields are only **expected behavior of the sample code**. Practitioners must replace them with actual run output and record tool version, target, timestamp, and evidence. Do not copy expected values into observed fields to pretend a check was run.

### Three Cautions

- **L1:** a SQL error on a quote does not mean the database was read/compromised; prove it via code and parameterization.
- **L2:** a 200 is only an authorization flaw when the actual response contains an object unauthorized under the confirmed ownership policy.
- **L3:** an HTML tag proves missing encoding, not that JavaScript executed.

## 23. Separating Test Input, Expected, and Observed into Distinct Fields

| Case | Input/Principal | Security Expected | What Vulnerable Version May Return | Fixed Version |
| --- | --- | --- | --- | --- |
| F-01 | GET /ping, anonymous | 200 + synthetic health | 200 | 200 |
| F-02 | GET /orders/101, anonymous | 401 | 401 | 401 |
| F-03 | GET /orders/101, qa-a | 200 own record | 200 | 200 |
| S-01 | Search Alpha notebook, qa-a | 200, ID 101 | 200 | 200 |
| S-02 | Search O'Brien test item, qa-a | 200, [] | SQL error | 200, [] |
| A-01 | GET /orders/202, qa-a | Do not expose record B | 200, owner=qa-b | 404 |
| A-02 | GET /orders/202, qa-b | 200, owner=qa-b | 200 | 200 |
| H-01 | Preview harmless markup, qa-a | Encoded HTML text | Verbatim markup | Escaped text |

**"What Vulnerable Version May Return"** is only expected from code; it is not an actual result measured when writing this lesson. Learners must collect **observed** via tests/HTTP at the exact source revision and also record unexecuted cases.

### Why Are at Least Two Owners Needed?

With one user and one order, you cannot distinguish successful authentication from correct authorization. The dataset deliberately has **qa-a and qa-b** with separate IDs to verify **allow/deny** conditions. Real emails, card numbers, or PII are not needed for a BOLA exercise.

## 24. SAST and DAST Have Different Coverage Denominators

| Surface | SAST Analyzes | DAST Observes | What to Add |
| --- | --- | --- | --- |
| SQL injection | Query construction and dataflow per rules | API behavior over HTTP | Code review + JDBC binding test |
| Authorization | Some patterns/guards per model | Requests with specific principal/object | Ownership matrix |
| HTML encoding | HTML sink/context if supported | HTML response, renderer | Output-context regression |
| Session/login | Security source/config | HTTP 401/redirect/headers | Identity preflight |
| Scope | Files/modules/languages/rules | URL/method/role/fixture/state | Run manifest |
| Fix verification | Fixed source condition | Runtime on exact deployment | Commit/deploy mapping |

### "0 Alerts" Does Not Prove Sufficient Coverage

~~~text
Maven build: PASS
Semgrep: completed, 1 Java file analyzed
CodeQL: database extraction incomplete
ZAP: target reached; private routes returned 401 due to missing credentials

Wrong: "0 vulnerabilities; all security checks passed"
Right: "INCOMPLETE_SAST + INCOMPLETE_DAST_AUTH"
       "Retain observed findings, but do not confirm full cleanliness"
~~~

The unit **operation × principal × resource ownership** is more useful than raw HTTP request counts. Sending GET /orders/101 ten times as qa-a does not replace testing qa-a→order 202.

## 25. Suggested Two-Lane CI/CD Integration

**Lane A — Pull request** runs compilation, unit/integration tests, and configured SAST. **Lane B — Lab/release candidate** runs DAST on an approved environment with verified datasets and principals.

~~~mermaid
flowchart TD
    A["PR or source revision"] --> B["Maven build + tests"]
    B --> C{"Build and tests complete?"}
    C -->|No| D["BLOCK: BUILD_OR_TEST_FAILURE"]
    C -->|Yes| E["Semgrep / CodeQL approved profile"]
    E --> F{"Required scope + reports complete?"}
    F -->|No| G["INCOMPLETE_SAST_COVERAGE"]
    F -->|Yes| H["Triage findings + gate"]
    I["Approved isolated lab"] --> J["Seed fixtures, verify auth/port"]
    J --> K{"Valid baseline cases?"}
    K -->|No| L["INCOMPLETE_DAST_COVERAGE"]
    K -->|Yes| M["ZAP passive / scoped tests"]
    M --> N["Evidence + cleanup + DAST gate"]
~~~

### CI Skeleton for PRs

~~~yaml
# Reference skeleton; will not run without scripts/CLI and policy.
name: java-sast-lab

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-and-sast:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v4
      - name: Setup JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Build and run regression tests
        run: mvn --batch-mode verify
      - name: Run pinned Semgrep profile
        run: ./ci/security/run-semgrep-pinned.sh
      - name: Verify coverage and policy
        if: always()
        run: ./ci/security/verify-gate.sh
~~~

**run-semgrep-pinned.sh** and **verify-gate.sh** are **hypothetical scripts** implemented by the team, not provided by this exercise. CodeQL is also not configured in the sample workflow; if needed, use a pinned official CodeQL action/integration and verify database coverage. Do not claim a workflow works before installing tools and scripts.

### Rules When an Application Deliberately Contains Flaws

- **Do not allow deployment** of the vulnerable version as a business application.
- A **teaching baseline** may be used to simulate rule violations, but do not equate it with risk acceptance.
- **Fixed builds** must have regression tests and satisfy policy to be considered post-lab deliverables.
- Scanner errors, missing reports, parser/build failures, or missing role coverage are **INCOMPLETE**, not 0 findings.
- Untrusted PR runners must not receive high-privilege secrets or private network egress.
- Pin tool/action image versions by reviewed SHA/digest when operating real CI.

**if: always()** helps run the reporting step after certain job failures, but does not guarantee cleanup on runner crash, cancellation, or timeout. DAST requires independent fixture TTL/reset jobs when running on shared staging.

## 26. Run Manifest for Reproducing the Lab

~~~yaml
# Illustrative internal schema, not a native tool config file.
lab_run:
  run_id: "training-run-001"
  lab: "spring-sast-dast-lab"
  source_revision: "actual-commit-or-source-hash-required"
  profile: "deliberately-vulnerable"
  environment:
    host: "127.0.0.1"
    port: 18080
    database: "H2 in-memory"
    fixture_dataset: "synthetic-orders-v1"
    principals: ["qa-a", "qa-b"]

  build:
    jdk: "21"
    tool: "Maven"
    status: "not-run"
  sast:
    semgrep:
      version: "record-actual-version"
      ruleset: "security/semgrep-lab.yml"
      status: "not-run"
      findings: null
    codeql:
      cli_version: "record-actual-version"
      database_status: "not-run"
      query_status: "not-run"
      findings: null
  dast:
    tool: "ZAP Desktop"
    version: "record-actual-version"
    mode: "manual-passive"
    expected_cases: 8
    executed_cases: 0
    valid_baseline_cases: 0
    security_tested_cases: 0
    status: "not-run"
  artifacts:
    sast: "restricted://training-run-001/sast"
    http_evidence: "restricted://training-run-001/http-redacted"
    regression_tests: "restricted://training-run-001/tests"
  gate:
    status: "NOT_EVALUATED"
    reason: "Example manifest; tools not executed"
~~~

The IDs and URLs in the manifest are **placeholders**. The **not-run/null** states are intentional: this document **does not fabricate an actual scan run**. Learners must record figures from their real runs, matching source SHA, tool versions, ruleset, JDK/build outcome, principals, and evidence.

### When There Are No Findings

You must check:

1. Were the source files read by the scanner?
2. Does the ruleset/query pack contain relevant rules?
3. Did the tool report parse/extract/build/timeout errors?
4. Did ZAP receive traffic and use the right roles?
5. Did requests pass valid baselines or only receive 401/404/400?
6. Does the dataset still have the right owners and state?
7. Was the running build vulnerable or fixed?

When any required evidence is missing, use **INCOMPLETE** or **NEEDS_INFORMATION**, do not assign "no vulnerability" to the whole project.

## 27. Troubleshooting Lab Setup

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Maven fails to download dependencies | Unauthorized proxy/repository/version | Check trusted repository and pinned versions |
| JDK incompatible | Java version differs from configuration | Use Java 21 and a matching Maven toolchain |
| Cannot resolve Spring imports | Missing starter or wrong POM | Compare exact dependency coordinates and packages |
| Build fails on static test imports | Line copied incorrectly | Ensure each import is a valid Java statement |
| H2 fails to create tables | Wrong schema.sql/data.sql path or mode | Inspect init logs and application.yml |
| H2 reports syntax error in data.sql | Wrong quote/SQL escaping | Use the exact fixture from Section 7 |
| Address already in use | Port 18080 is already occupied | Stop old lab process; do not switch to a public interface |
| Ping cannot connect | Lab not running or wrong bind | Check server.address and port |
| Private endpoint returns 401 | Missing/wrong Basic auth | Use exact fixtures qa-a or qa-b |
| GET order returns no record | H2 reset or wrong ID | Check seeded IDs 101/102/201/202 |
| 200 but unexpected owner | Wrong fixture/principal or real L2 | Verify auth and ownership |
| HTML response is already escaped | May be running the fixed version | Record source revision and controller version |
| Semgrep 0 matches | Rule too narrow, file not scanned, parser issues | Check config/paths/rule tests |
| Empty CodeQL database | Build did not run properly or missing source | Verify extractor/database/module scope |
| ZAP has no History | Loopback proxy bypass | Check listener and curl --noproxy |
| ZAP URL is container localhost | Network namespace differs from host | Use ZAP Desktop or a controlled lab network |
| Scanner timed out | Large input/scope or tool error | Limit scope; record TIMED_OUT |
| CI gate green despite scanner error | Fail-open handling | Check completeness before findings |

### Do Not Fix Issues with Out-of-Scope Actions

- Do not open port **0.0.0.0:18080** just because a container cannot connect.
- Do not disable Spring Security to turn 401 into 200.
- Do not replace synthetic data with production data to "test more realistically."
- Do not use destructive payloads when unit tests/query reviews suffice.
- Do not delete existing findings just to make the Quality Gate green.

**Debugging principle:** fix **one variable** at a time: right toolchain → right app → right fixture → right identity → right request → right security outcome.

## 28. Exercise 1 — Identifying Source, Sink, and Flaw Conditions

### Prompt

Given the code snippet:

~~~java
@GetMapping("/orders/search")
public List<OrderView> search(@RequestParam String title) {
    return jdbc.query(
        "SELECT id, owner, title, total_cents FROM lab_orders WHERE title='" +
            title + "'",
        ORDER_MAPPER);
}
~~~

Answer:

1. What is the **source** and what is the **sink**?
2. Why does merely renaming the **title** variable not fix the vulnerability?
3. Why is blocking single quotes alone with a regex not a general remediation?
4. If narrow structural Semgrep stops finding it after moving concatenation into a helper, can you say the flaw is fixed?
5. Write pass criteria for a test with the item name **O'Brien test item**.

### Reference Answers

**1.** The source is the HTTP query parameter **title**; the sink is **JDBC query execution**. The dangerous point is concatenating the variable into the SQL string.

**2.** Variable names do not affect semantics; external data still controls the SQL text.

**3.** Regexes can miss other contexts/dialects/encodings and often break valid input. Use bind parameters for **data values**.

**4.** No. The illustrative rule does not follow dataflow across helpers. You must review code, use appropriate taint rules, retain tests, and evaluate false negatives.

**5.** An authenticated request receives **200** and **[]** because the item is not in the fixture, **without causing a SQL syntax error**; the query must actually use binding. You can add a record containing an apostrophe in the lab to verify exact retrieval, without adding production data.

## 29. Exercise 2 — Object-Level Authorization with Two Users

### Prompt

The application has the **lab_orders** table and a policy that USERs may only read orders they own:

~~~text
101 -> owner qa-a
202 -> owner qa-b
~~~

Two authenticated requests succeed:

~~~text
GET /api/lab/orders/101 as qa-a => 200, owner=qa-a
GET /api/lab/orders/202 as qa-a => 200, owner=qa-b
~~~

Answer:

1. Is the flaw in authentication or authorization?
2. Why is HTTP 200 on the second request strong enough to suspect BOLA in this lab?
3. Can it be fixed merely by hiding the **owner** field from the JSON?
4. Can a client-sent header **X-User: qa-b** be trusted as authority?
5. Write the minimum matrix to prove the fix.

### Reference Answers

**1.** Authentication succeeded; the problem is that **object-level authorization** was skipped.

**2.** Because principal qa-a was verified, resource 202 belongs to qa-b, and policy forbids cross-reading; the response contains B's data.

**3.** No. Hiding a field only reduces displayed data; it does not prevent unauthorized reading of content/functionality.

**4.** No. Identity must be obtained from the **server-authenticated principal**, not a client-controlled identity.

**5.** Test **qa-a→101 = 200**, **qa-a→202 = 404/403**, **qa-b→202 = 200**, **qa-b→101 = 404/403**, **anonymous→101 = 401**. Verify the body does not leak another user's data.

## 30. Exercise 3 — DAST Returns 401 While SAST Still Alerts

### Prompt

CodeQL or another SAST rule warns about SQL concatenation in **search**. A ZAP run sends requests, but all private endpoints return **401** due to **missing Basic credentials**. The ZAP dashboard shows **0 alerts**.

### Questions

1. Is the SAST finding refuted by ZAP?
2. Can you declare the private API security-tested?
3. What must be fixed before using DAST to supplement evidence?
4. Should Active Scan be enabled to bypass 401?
5. What status should the run record?

### Reference Answers

**1.** No. SAST reads code; ZAP has not accessed the private code paths.

**2.** No. Valid authenticated baselines are missing.

**3.** Verify the target, use synthetic accounts qa-a/qa-b, and ensure each request has the right principal according to the fixture matrix.

**4.** No. Active Scan does not replace authentication; it can cause load and still only receive 401.

**5.** **INCOMPLETE_DAST_AUTH/COVERAGE**; keep the SAST finding for triage and record only actually executed observations.

## 31. Exercise 4 — Fixing HTML Encoding While Preserving Correct UI

### Prompt

For **GET /api/lab/preview?note=...**, the deliberately vulnerable version returns HTML containing **<em>synthetic preview</em>** verbatim. After switching to **HtmlUtils.htmlEscape(note)**:

1. How must the browser render differently?
2. Can HTML text escaping be reused for data inserted into a JavaScript string?
3. Does a **Content-Security-Policy** header replace output encoding?
4. If ZAP generates no alert for this endpoint, does the fix still need re-checking?
5. Write a minimal regression test.

### Reference Answers

**1.** The user sees the text string with angle brackets instead of a rendered HTML element.

**2.** No. Encoding must match **HTML text, HTML attribute, JavaScript, URL, or CSS context**; avoid embedding into JS when unnecessary.

**3.** No. CSP is an impact-mitigation layer, not a replacement for context-sensitive encoding.

**4.** Yes. Tool detection depends on rules/coverage; source and tests still need verification.

**5.** Use a **MockMvc** request with note containing harmless markup; assert the HTML response contains **&lt;em&gt;synthetic preview&lt;/em&gt;**, not the raw markup tag.

## 32. Exercise 5 — Counting Coverage and Making the Right CI Decision

### Prompt

The team defines **8 mandatory HTTP scenarios** per the table in Section 23. Results:

~~~text
Maven build                : PASS
Semgrep lab rule           : 1 observation
CodeQL database extraction: FAILED (module not extracted)
ZAP / HTTP attempted cases: 8
Valid test cases           : 6
Security-tested cases     : 4
ZAP alerts                : 0
~~~

### Questions

1. What is the **valid test case coverage** rate?
2. What is the **security-tested coverage** rate?
3. Can you conclude the application has no vulnerabilities because ZAP has 0 alerts?
4. Should CodeQL's extraction failure be marked as 0 findings?
5. If the release policy requires all 8 scenarios and CodeQL, what verdict should CI return?

### Answers

**1.** 6/8 = **75%**.

**2.** 4/8 = **50%**.

**3.** No. Only four security-tested scenarios completed, and ZAP is not guaranteed to automatically detect BOLA.

**4.** No. Record **INCOMPLETE_SAST/EXTRACTION_FAILED**.

**5.** **BLOCK/INCOMPLETE** per mandatory policy; fix the CodeQL DB, complete HTTP case coverage, and rerun on the exact source/deployment. Retain existing findings; do not delete them to make CI green.

### Suggested Grading Criteria

| Criterion | Suggested Weight |
| --- | ---: |
| Build local-only lab with proper synthetic fixtures and auth | 20% |
| Accurately explain source/sink and authorization context | 20% |
| Reproducible before/after fix evidence | 25% |
| Use Semgrep/CodeQL/ZAP in scope without fabricating reports | 15% |
| CI/gate separates failures, coverage, and findings | 10% |
| Lab cleanup, credential/report protection, documented limitations | 10% |

This is a **reference rubric** for instructors, not a substitute for actual course criteria. A submission where scanners could not be run can still receive a **theory/partial-evidence evaluation**, but must not be marked as a full execution PASS.

## 33. Handoff and Lab Cleanup Procedure

When finished:

1. Record the **source revision** of the deliberately vulnerable version and the fixed version; do not use a generic "latest" label.
2. Run **mvn test** on the fixed version; confirm security acceptance tests genuinely pass.
3. Record results for **Semgrep/CodeQL/ZAP** runs, and mark **not-run/incomplete** for unexecuted parts.
4. Save redacted **before/after evidence**; keep sensitive originals in restricted storage if needed and permitted.
5. Ensure no requests went to targets outside **127.0.0.1:18080**.
6. Stop the Spring Boot process and dedicated ZAP session; H2 in-memory will no longer serve data after the app stops.
7. Do not push the vulnerability training build to a release image registry or public environment.
8. Do not turn sample passwords into real credentials; do not export Basic auth from terminal/History.
9. Verify shared artifacts/logs **contain no secrets, tokens, or PII**.
10. Submit the triage table including **root cause, evidence, fix, tests, known limitations, and coverage**.

### Minimal Handoff

~~~text
LAB_NAME: spring-sast-dast-lab
REVISION_VULNERABLE: <actual source revision>
REVISION_FIXED: <actual source revision>
ENVIRONMENT: local-only, port 18080
DATASET: synthetic-orders-v1
TEST_IDENTITIES: qa-a, qa-b (test-only)
FIXES: parameter binding; owner check; HTML text escaping
SAST_STATUS: <completed/incomplete/not-run + evidence>
DAST_STATUS: <completed/incomplete/not-run + evidence>
REGRESSION_STATUS: <pass/fail/not-run>
CLEANUP: <confirmed/pending>
LIMITATIONS: <uncovered modules/rules/operations>
~~~

Angle brackets in the template are placeholders to be replaced with **measured values**; they are not shell command syntax or requests to expand scan scope.

## 34. Common Mistakes When Building a Deliberately Vulnerable App

| Mistake | Risk | Right Practice |
| --- | --- | --- |
| Deploying the vulnerable lab to production | Creates real attack surface | Local-only or isolated, approved staging |
| Binding server to all network addresses | Lab becomes remotely reachable | 127.0.0.1 and egress/network restrictions |
| Using real database/credentials | Data exposure or modification | H2 in-memory, synthetic fixtures |
| Using only a single account | Cannot prove BOLA | qa-a/qa-b, separate owners and resources |
| Removing Spring Security so curl gets 200 | Fails to verify authentication properly | Keep login, verify principal |
| Using client-sent username for permission decisions | Client spoofing | Get principal from server authentication |
| Only adding owner field to JSON | Fails to block unauthorized access | Check owner/tenant condition at data access |
| Concatenating SQL then escaping a few characters | Injection may still be possible | Use bind parameters |
| Ignoring HTML context | Escaping wrong sink type | Context-appropriate output encoding for text/attribute/JS/URL |
| Using destructive payloads to prove SQLi | Unnecessary risk | Code review + benign quote test + fix |
| Calling HTML markup a successful JS exploit | Overstates evidence | Record accurate observation and hypothesis |
| Expecting a narrow Semgrep rule to find all injection | False negatives | Review rule contract and test fixtures |
| CodeQL DB build fails yet empty report passes | False assurance | INCOMPLETE_SAST_COVERAGE |
| ZAP misses Basic auth | Private API goes untested | Preflight credentials and valid requests |
| Browser/proxy bypasses localhost | ZAP sees no traffic | Check proxy listener/bypass |
| Exposing Authorization in screenshots | Credential leak | Redaction before sharing |
| Counting URLs instead of role coverage | Misses BOLA | Operation × principal × ownership |
| Keeping vulnerable-behavior tests after fix | Tests fight the fix | Switch to security acceptance assertions |
| Comparing only status 200 | May contain another user's data | Compare body, owner, response contract |
| Unapproved default active DAST | Can cause load/side effects | Passive/manual first; active only in authorized scope |
| Equating 0 alerts = safe system | Ignores limitations | Check tool status, rules, and coverage |
| Committing hardcoded lab passwords and reusing in real env | Credential leak | Fixture-only; secret store for real environments |
| Rolling back scanner to make findings disappear | Hides risk | Keep evidence and root-cause triage |

## 35. Lab Completion Checklist

**Building the Application**

- [ ] Matching Maven POM and Java version; build succeeds.
- [ ] **LabApplication, LabSecurityConfig, LabController** in the right package.
- [ ] App listens on **127.0.0.1:18080**, not public.
- [ ] H2 in-memory has synthetic **schema.sql and data.sql**.
- [ ] Two users **qa-a/qa-b** with separate fixture credentials.
- [ ] /ping is public; orders/preview require authentication.

**Reading the Three Flaws**

- [ ] L1: identify **HTTP title → SQL string concat → JDBC sink**.
- [ ] L2: expected/observed under two principals and two owner IDs.
- [ ] L3: use **benign markup**, no scripts or destructive payloads needed.
- [ ] Do not treat source evidence as successful runtime exploitation.
- [ ] Clearly mark the vulnerable version as **training-only**.

**Verification and Remediation**

- [ ] SQL uses bind parameters; no input concatenation into SQL.
- [ ] Data access enforces appropriate owner/tenant policy.
- [ ] HTML output encodes for the right context.
- [ ] Test anonymous request, own-order, and cross-owner denial.
- [ ] Test quote input as data value and preview markup as text.
- [ ] Replace demo tests confirming buggy behavior with post-fix regression assertions.
- [ ] Test on the exact source revision/deployment, not stale reports.

**SAST**

- [ ] Semgrep CLI/rule pack version clearly recorded.
- [ ] Illustrative rule has positive and negative fixtures.
- [ ] File/rule/location evidence present; do not infer TP from alert count alone.
- [ ] CodeQL database/extractor/query suite completed if in scope.
- [ ] Scans missing files/modules or hitting parser errors not recorded as 0 findings.
- [ ] Raw results stored with access control and false positives reviewed.

**DAST and CI/CD**

- [ ] ZAP connects only to the approved loopback host.
- [ ] Proxy History proves the tool observed requests.
- [ ] Positive baseline passes authentication and returns the right fixture.
- [ ] Authorization matrix tested under the right users.
- [ ] Passive scan not treated as active scan or comprehensive scan.
- [ ] No destructive steps or external callbacks.
- [ ] CI gate separates **SCANNER_FAILURE / INCOMPLETE / FINDING / PASS**.
- [ ] Findings and coverage gaps both have owners/next actions.
- [ ] Report includes tool versions, source revision, dataset, scope, and evidence.
- [ ] Raw HTTP traces/secrets redacted; lab app shut down.

## Takeaways

A useful DevSecOps lab must have **verifiable source code, data, and behavior**, not just scanners. In this example, **Java/Spring Boot + H2** creates a small system with **SQL concatenation (L1), missing object authorization (L2), and missing HTML text encoding (L3)**. The flaws are built **deliberately, on loopback only with synthetic accounts and records**, then fixed using **parameter binding, owner checks, and context-appropriate HTML escaping**. **Semgrep and CodeQL** help analyze source by rules/models; **ZAP** observes HTTP at runtime; **tests** define expected security behavior. No single tool proves absolute security on its own. Completing the exercise means the learner **identifies root causes, verifies before/after, distinguishes alerts from evidence, reports coverage, and protects the test environment**, without turning a deliberately vulnerable training app into a real risk.

## References and Version Verification

- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/): Web/JDBC/SQL initialization and test configuration.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/): SecurityFilterChain, authentication, and authorization.
- [Spring JDBC JdbcTemplate](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html): query binding and JDBC access.
- [Semgrep Documentation](https://semgrep.dev/docs/): custom rules, pattern matching, CLI, and testing.
- [CodeQL Documentation](https://codeql.github.com/docs/): database/extraction, query packs, and SARIF results.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/): Proxy, Contexts, passive scanning, and automation.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): API risk categories, including BOLA.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): context-sensitive output encoding.

**All service names, accounts, lab passwords, IDs, requests, and numbers in this exercise are synthetic examples.** When running in practice, use a pinned/approved toolchain, verify network boundaries, keep real run evidence, and never scan any target outside authorized scope.
