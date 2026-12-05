# Saving Reports Without Sensitive Data

## 1. Contract of a safe security test report

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, we verify Spring Modulith application boundaries using `ApplicationModules` and module dependency rules; and use `@ApplicationModuleTest`, event testing, database testing, and integration testing combined with **CI quality gates** to prevent invalid dependencies and regressions. Within the **Security testing** chapter, the lesson **"Saving Reports Without Sensitive Data"** addresses a risk inside the testing workflow itself: **tests run accurately, yet reports, logs, or artifacts leak sensitive information**.

Suppose an authorization test for the `billing` module intentionally sends a request with `Authorization: Bearer ...` and a simulated user's email. When an assertion fails, the test framework can print the **actual object**, HTTP request, exception message, or raw payload into JUnit XML. If CI uploads the entire `target/` or `build/` directory as an artifact, that data can outlive the test environment and become accessible to a much broader audience.

The goal is not to make reports "as vague as possible," but to **retain enough verification evidence without putting secrets or PII into unauthorized channels**.

**Acceptance contract:**

1. Reports still record **check ID, PASSED/FAILED status, format version, duration, or counts if needed**.
2. Reports **contain no** passwords, bearer tokens, API keys, cookies, real personal data, URLs with secret query strings, request/response bodies, or unclassified exception messages.
3. Fields written into reports must come from an **allowlist** with controlled sources and value domains. Never serialize an entire object and hope regex masks everything.
4. Both **PASSED and FAILED** outcomes follow the same safety policy; in particular, the failure path must never dump raw `Throwable#getMessage()` into reports.
5. Only **verified safe files** may be uploaded to CI; test runner stdout, JUnit XML, and auxiliary files must be controlled separately.
6. Whenever a safe report cannot be generated or a check detects a leak, **the quality gate must fail**, never silently skip.

This lesson covers **test reports, report artifacts, and surfaces generated during testing**, without rewriting fundamentals of authentication, authorization, or Testcontainers.

## 2. Inventory every place data can flow into reports

It is not only custom-generated files that count as "reports." CI and test tooling routinely produce multiple copies of test execution output.

| Surface | Data that may be collected | Typical risk | Rule |
| --- | --- | --- | --- |
| **JUnit XML** | Test name, failure message, stack trace, system-out, system-err | Assertion prints entire token or JSON with PII | Control assertion/log sources; audit XML separately |
| **Gradle HTML/XML reports** | Test names, exceptions, console output per tool/config | `@ParameterizedTest` name contains email; actual object dumped | Fixed test names; never print sensitive objects |
| **Maven Surefire/Failsafe output** | XML, text, stdout/stderr per plugin | `redirectTestOutputToFile` only moves where data is stored | Never treat redirecting as redaction |
| **SLF4J/Logback test logs** | Messages, MDC, exceptions, request details | `log.error("{}", exception)` logs URL with credentials | Log safe error codes/enums |
| **MockMvc/HTTP clients** | URI, headers, cookies, bodies | `andDo(print())` or HTTP wire logs print `Authorization` | Enable controlled logging only for synthetic data |
| **Testcontainers** | Container logs, env, startup stack traces | DB URI/password or service-printed payloads | Never upload raw `getLogs()` indiscriminately |
| **Database/broker diagnostics** | SQL bind parameters, topics/keys/payloads, outbox rows | Email, token, tenant ID in queries/logs | Isolate internal telemetry with restricted access |
| **Snapshots/screenshots/attachments** | HTML, response JSON, UI state, temp files | PII remaining in snapshots/screenshots | Export only sanitized evidence |
| **CI artifact uploads** | File/folder globs | Uploading `target/**`, `build/**`, coverage/temp dumps | Publish a **narrow path allowlist** |
| **File names, links, and metadata** | Filenames, URLs, job parameters | Customer email in filename; token in URL query | Fixed names or synthetic test codes |

Per the OWASP Logging Cheat Sheet, access tokens, session identifiers, passwords, keys, and many personal data fields **should not be logged directly**. They must be omitted, masked, or handled per policy before entering logs. In the context of test reports, the lowest-risk approach is **never letting them enter the report record in the first place**.

### Classify data before exporting

| Category | Examples | Default decision |
| --- | --- | --- |
| **Secrets/credentials** | Passwords, API keys, access/refresh tokens, cookies, private keys, DB URLs with credentials | **Do not export** |
| **Personal/tenant data** | Emails, phone numbers, addresses, real names, lookupable customer IDs | **Do not export by default**; handle per legal policy if required |
| **Raw requests/responses** | Headers, query strings, JSON payloads, error bodies | **Do not export**; contents often mix in secrets |
| **Exception details** | `Throwable#getMessage()`, SQL with bind values, client URLs | **Never copy verbatim** |
| **Operational identifiers** | Correlation/request IDs, test case IDs | Export only when IDs are **synthetic, meaningless outside tests**, and permitted |
| **Allowlisted metadata** | `CHECK_ID` enum, `PASSED/FAILED`, schema version, duration bucket | Exportable per policy |

A UUID is not inherently "non-sensitive": if it is a real invoice or customer ID, it can link back to personal data. The examples below use only **test-generated IDs and canaries**, never production values.

## 3. Design the report around an allowlist before writing files

A **safe-by-design** schema has a small value domain:

```text
format_version=1
check=INVOICE_OWNER_GUARD
outcome=FAILED
```

The fields `format_version`, `check`, and `outcome` are **test-application constants and enums**, independent of user input. There is no `principal.email`, `Authorization`, URL path, payload, or `error.message`.

### Why is an allowlist better than "write first, redact later"?

Example **to avoid**:

```java
// Anti-pattern: toString() may include tokens/emails/bodies.
String raw = "result=" + observation;
String masked = raw.replaceAll(
        "(?i)Bearer\\s+\\S+", "Bearer [REDACTED]");
Files.writeString(reportPath, masked);
```

Problems:

- Tokens can appear in **query parameters**, cookies, nested JSON, URL-encoded text, or stack traces that do not match the regex.
- The raw string was already constructed and can accidentally enter debug logs before redaction runs.
- Regex can mask one secret format while missing new formats; changing serializers can reintroduce leaks.
- `record.toString()` and Lombok `@Data` automatically print all fields, including newly added ones.
- Once a report has been uploaded, redacting the local copy **does not recall** existing copies.

**Rule:** build exported output from an **independent projection** using only permitted fields. Use scanners and redaction patterns as a **second line of defense**, not the primary mechanism.

### Finite, verifiable schema

| Field | Type | Source | Permitted? |
| --- | --- | --- | --- |
| `format_version` | Constant `1` | Report writer | Yes |
| `check` | `SecurityCheckCode` enum | Test/quality gate | Yes |
| `outcome` | `CheckOutcome` enum | Verified outcome | Yes |
| `duration_bucket` | `FAST/MEDIUM/SLOW` enum, if needed | Quantized timer | Policy-dependent |
| `actor_email` | Unbounded string | Request/fixture | No |
| `authorization` | Header string | SecurityContext/HTTP | No |
| `error_message` | Unbounded string | Throwable/log | No |
| `request_uri` | String, may contain queries | HTTP | No |

When deep investigation of a failure is needed, use a **separate restricted diagnostic channel** with access controls, retention limits, and approval workflows instead of pushing raw errors into widely accessible reports.

## 4. Java implementation: write only safe enums to files

Suppose the `com.acme.securityreport` module has a Spring component responsible for generating a **report artifact** after a security test completes. Sensitive fields exist on the observation **solely so tests can verify the exclusion rules**; production should limit holding raw credentials right at the source.

### 4.1. Verification contract

`src/main/java/com/acme/securityreport/SecurityCheckCode.java`:

```java
package com.acme.securityreport;

public enum SecurityCheckCode {
    REPORT_FIELD_ALLOWLIST,
    INVOICE_OWNER_GUARD,
    MODULE_DEPENDENCY_RULES
}
```

`src/main/java/com/acme/securityreport/CheckOutcome.java`:

```java
package com.acme.securityreport;

public enum CheckOutcome {
    PASSED,
    FAILED
}
```

`src/main/java/com/acme/securityreport/SecurityCheckObservation.java`:

```java
package com.acme.securityreport;

import java.util.Objects;

public record SecurityCheckObservation(
        SecurityCheckCode check,
        CheckOutcome outcome,
        String actorEmail,
        String authorizationHeader,
        String requestUrl,
        String rawFailureMessage) {

    public SecurityCheckObservation {
        Objects.requireNonNull(check, "check");
        Objects.requireNonNull(outcome, "outcome");
    }

    @Override
    public String toString() {
        // Limits one common leak vector if the object is accidentally logged.
        // Does not replace the allowlist and is unsafe if a framework
        // serializes fields via reflection.
        return "SecurityCheckObservation[redacted]";
    }
}
```

**Never log `SecurityCheckObservation` or run reflection serializers over it.** Overriding `toString()` blocks one leak vector, yet the fields still hold sensitive data in memory. In production, it is even better to build reports from an **object already restricted at the source**, without passing raw tokens through the reporting subsystem.

### 4.2. Writer reading only permitted enums

`src/main/java/com/acme/securityreport/SafeSecurityReportWriter.java`:

```java
package com.acme.securityreport;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;

import org.springframework.stereotype.Component;

@Component
public class SafeSecurityReportWriter {

    public Path save(
            SecurityCheckObservation observation,
            Path trustedReportDirectory) throws IOException {

        Objects.requireNonNull(observation, "observation");
        Objects.requireNonNull(trustedReportDirectory,
                "trustedReportDirectory");

        // Fixed filename, never built from email, URL, or tenant ID.
        Path reportPath = trustedReportDirectory
                .resolve("security-summary.txt");

        String safeText =
                "format_version=1\n"
                + "check=" + observation.check().name() + "\n"
                + "outcome=" + observation.outcome().name() + "\n";

        Files.createDirectories(trustedReportDirectory);
        Files.writeString(
                reportPath,
                safeText,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE);

        return reportPath;
    }
}
```

**Proof in code:** the writer reads only `check()` and `outcome()`; it never reads `actorEmail()`, `authorizationHeader()`, `requestUrl()`, or `rawFailureMessage()`. Therefore, any new token, phone number, or full URL added to observations will **never appear in reports** unless someone alters the allowlist.

**Important operational conditions:**

- `trustedReportDirectory` must be a path **managed by the test runner/CI**, never derived directly from user input.
- A fixed filename should have **only one writer** in a report-export job. If multiple tests/threads write concurrently, use an aggregator/locking or safe test-ID-scoped files to avoid races and overwrites.
- `TRUNCATE_EXISTING` writes fresh contents but does **not** guarantee atomic writes; when artifact integrity is required, write to staging on the same filesystem and perform a verified move.
- Filesystems and artifact stores still need ACLs, retention, and encryption policies per environment. A "content-safe" file does not replace access governance.
- When extending the schema, add only fields with **bounded value domains** and tests proving they carry no secrets.

## 5. JUnit + `@ApplicationModuleTest`: file readback for both PASSED and FAILED

This is an **actionable** check: generate a **completely synthetic** canary, save the file through the real Spring bean, read the bytes back, and verify both outcomes **contain no forbidden data**. No PostgreSQL, Kafka, or Docker is needed, because the claim under test is the **report writer policy**.

`src/test/java/com/acme/securityreport/SafeSecurityReportModuleTests.java`:

```java
package com.acme.securityreport;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class SafeSecurityReportModuleTests {

    @Autowired SafeSecurityReportWriter writer;

    @ParameterizedTest(name = "outcome={0}")
    @EnumSource(CheckOutcome.class)
    void savedReportContainsOnlyAllowlistedFields(
            CheckOutcome outcome,
            @TempDir Path isolatedDirectory) throws Exception {

        // Synthetic canary; NEVER use production tokens or emails.
        String canary =
                "TEST_ONLY_CANARY_" + UUID.randomUUID();

        SecurityCheckObservation observation =
                new SecurityCheckObservation(
                        SecurityCheckCode.REPORT_FIELD_ALLOWLIST,
                        outcome,
                        "synthetic+" + canary + "@example.invalid",
                        "Bearer " + canary,
                        "https://example.invalid/invoices?"
                                + "access_token=" + canary,
                        "Synthetic failure contains " + canary);

        Path file = writer.save(observation, isolatedDirectory);
        String saved = Files.readString(
                file, StandardCharsets.UTF_8);

        String expected = "format_version=1\n"
                + "check=REPORT_FIELD_ALLOWLIST\n"
                + "outcome=" + outcome.name() + "\n";

        // Boolean assertions: failure output does not print raw
        // reports or secrets as actual/expected values.
        assertThat(saved.equals(expected))
                .as("report fields must match the strict allowlist")
                .isTrue();

        assertThat(saved.contains(canary))
                .as("synthetic canary must never reach report")
                .isFalse();

        assertThat(saved.contains("Bearer "))
                .as("Authorization header must be omitted")
                .isFalse();

        assertThat(saved.contains("access_token="))
                .as("request query secret must be omitted")
                .isFalse();

        assertThat(Files.isRegularFile(file)).isTrue();
    }
}
```

### Why is this a meaningful check?

1. The test runs the **real Spring bean** `SafeSecurityReportWriter` within the application module scope.
2. `@TempDir` allocates an **isolated directory** per invocation, avoiding accidental leaks into default CI artifacts.
3. `@EnumSource` runs for both `PASSED` and `FAILED`. Note: `FAILED` here is the **observation's metadata value**, not an intentionally failing JUnit test.
4. Inputs include **synthetic** email, bearer header, URI/query, and raw failure message.
5. The test reads back the **persisted file**, rather than checking only the in-memory string before writing.
6. Assertions use **booleans** after comparison, avoiding dumping the entire `saved` content into failure messages.

**Do not write**:

```java
// Anti-pattern in report-security tests:
// On failure, AssertJ may print the actual String containing secrets.
assertThat(saved).isEqualTo(expected);
assertThat(saved).doesNotContain(observation.authorizationHeader());
```

If a buggy writer accidentally writes raw bearer headers, the second assertion could print the **actual report** or part of the forbidden data into JUnit XML/console. Use `assertThat(saved.contains(canary)).isFalse()` to fail **via a boolean signal**, and use **synthetic** canaries.

**Safe negative control:** on an experimental branch, have the writer **temporarily append** `observation.authorizationHeader()` to the file; the test must FAIL, using only synthetic canary data. Revert the code immediately afterward. Never use real tokens to verify redaction features.

## 6. Keep JUnit failures, logs, and test names free of secrets

Even if the custom report in section 4 is safe, **JUnit/Surefire/Gradle reports can still leak data** if tests or frameworks print raw inputs elsewhere.

### 6.1. Assertion messages are part of the security surface

Compare:

```java
// Weak on privacy if response/toString() holds tokens.
assertThat(response).isEqualTo(expectedResponse);

// Safer when what needs proving is a status:
boolean denied = response.statusCode() == 403;

assertThat(denied)
        .as("unauthorized invoice access must be denied")
        .isTrue();
```

`response` here is an **illustrative** application HTTP response object. The second form omits raw bodies from assertion failures, though it **does not automatically scrub** logs already emitted earlier by the HTTP client or server.

For exceptions:

```java
// Anti-pattern: exception.getMessage() may carry URLs/tokens.
logger.warn("Verification failed: {}", exception.getMessage());

// Better once errors are classified:
logger.warn("security_check={} outcome={} error_code={}",
        SecurityCheckCode.INVOICE_OWNER_GUARD,
        CheckOutcome.FAILED,
        "ACCESS_DENIED");
```

`logger` is an assumed SLF4J logger for the app; the snippet illustrates policy rather than a standalone class. **Never pass raw Throwables into logging overloads** if exception messages or stack traces can contain secret data. For causes needing deep investigation, log to a restricted diagnostic channel per separate policy.

### 6.2. JUnit `TestReporter` is not a "private" storage area

JUnit 5 supports publishing report entries:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestReporter;

class SafeReportingEntryTests {

    @Test
    void publishesOnlyKnownSafeValues(TestReporter reporter) {
        reporter.publishEntry(
                "security_check", "INVOICE_OWNER_GUARD");
        reporter.publishEntry(
                "outcome", "PASSED");
    }
}
```

Depending on the test engine and reporter, entries can appear in console, XML, or reporting outputs. Therefore **publish only allowlisted values**. Never use:

```java
// Never publish emails/tokens/full exception messages:
reporter.publishEntry("request", rawHttpRequest);
```

`rawHttpRequest` is just an illustrative variable; this is an anti-pattern, not complete code.

### 6.3. Test names and parameterized display names are also published data

```java
// Avoid turning emails/tokens into JUnit report display names:
@ParameterizedTest(name = "user={0}")
@ValueSource(strings = {"synthetic-alice@example.invalid"})
void authorizationCase(String userName) {
    // ...
}
```

The snippet above uses fake data so no real data leaks, yet if the source is replaced with production data or a bearer token, the test name can show up in **CI dashboards, XML, and notifications**.

Better: use **role/scenario codes**, containing no emails, account IDs, or customer references:

```java
@ParameterizedTest(name = "role-case={0}")
@EnumSource(RoleCase.class)
void authorizationCase(RoleCase roleCase) {
    // ...
}
```

`RoleCase` is a test-defined enum such as `OWNER_ALLOWED` or `OTHER_OWNER_DENIED`. Never print raw user objects or `@ArgumentsSource` inputs containing PII.

### 6.4. Do not use "error-hiding" reports in place of safe tests

Never set `showExceptions=false` and conclude leaks are gone. Reducing console logs only **changes display**, without guaranteeing failure details are removed from XML/HTML and artifacts. Tests must still **fail genuinely** when policy breaks; safety comes from never putting raw secrets into errors at the source.

## 7. Spring Modulith, HTTP, and Testcontainers: specific leakage paths

A module test may involve multiple observability surfaces: Spring SecurityContext, databases, the event publication registry, Kafka/RabbitMQ, and container logs.

### 7.1. `@ApplicationModuleTest` and `Scenario`

When testing that `OrderPaid(id)` causes the shipping module to emit events or write to the DB, observe **boolean/sanitized state** by synthetic ID:

```java
// Illustrative snippet inside @ApplicationModuleTest
// using the app's real Scenario, repository, and event contract:
scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(8))
        .forStateChange(
                () -> shippingRepository.statusOf(orderId),
                status -> status.filter("READY"::equals)
                        .isPresent())
        .andVerify(status ->
                assertThat(status.isPresent())
                        .as("shipment readiness should be committed")
                        .isTrue());
```

`OrderPaid`, `shippingRepository`, and `Scenario` are project-defined components; the snippet illustrates **how to avoid dumping entities with sensitive fields**, not a complete test. For committed data, clean up by `orderId`; never rely on `@Transactional` test rollback to automatically undo `@ApplicationModuleListener`'s separate transaction.

**Avoid**:

```java
// Do not do this with entities holding ownerEmail, paymentInfo, or tokens:
assertThat(actualShipmentEntity).isEqualTo(expectedShipmentEntity);
logger.info("event={}", fullDomainEvent);
```

If an assertion fails, `actualShipmentEntity.toString()` or a record's auto-`toString()` can print sensitive contents.

### 7.2. HTTP security tests: avoid printing headers/bodies

Some tools print requests and responses effortlessly:

```java
// Anti-pattern when Authorization/cookies/PII are present:
mvc.perform(request).andDo(print());
```

Here `mvc`, `request`, and `print()` belong to MockMvc. `andDo(print())` is helpful when debugging **non-sensitive synthetic** requests, yet should not remain by default in security suites with real-looking headers. Also audit HTTP client logging, RestAssured log-all, and wiretap.

HTTP 401/403 checks typically need only **status codes**:

```java
mvc.perform(get("/api/invoices/{id}", syntheticInvoiceId))
        .andExpect(status().isForbidden());
```

This snippet runs inside MockMvc with an appropriate security filter chain; imports `MockMvcRequestBuilders.get` and `MockMvcResultMatchers.status`. The pattern never prints `Authorization` or response bodies into reports when assertions fail.

### 7.3. Testcontainers logs and DB/Kafka

- `container.getLogs()` can return the container service's full stdout/stderr. If the app logs credentials, SQL bind values, or request bodies, **never upload raw logs**.
- `@ServiceConnection` and `@DynamicPropertySource` configure datasources safely, yet logging `spring.datasource.password`, `jdbcUrl` with embedded credentials, or environment dumps remains a separate risk.
- Spring JDBC/Hibernate at TRACE level can log bind parameters (email, tenant ID, payment info).
- Kafka `ConsumerRecord.toString()`, headers, or JSON payloads can carry user data; never print raw records on assertion failure.
- Spring Modulith's Event Publication Registry may store serialized event data for recovery. **The registry table is not a public test report**; when exporting snapshots for debugging, classify and govern them like application data.

**Two distinct evidence groups:**

1. **Business contract evidence:** right event type, pass/fail, SQL state by synthetic ID, latency, counts; may enter safe reports when permitted.
2. **Raw diagnostics:** HTTP bodies, Kafka payloads, database rows, input-bearing stack traces, Docker env; store only in approved restricted channels, never upload broadly with default reports.

If `Scenario` times out, public reports can record `check=EVENT_STATE_REACHED;outcome=FAILED;error_code=TIMEOUT` instead of dumping a full serialized event containing personal data.

## 8. CI artifacts: export only verified files, never upload whole directories

A safe `security-summary.txt` does no good if the pipeline still automatically uploads all **JUnit XML, Gradle HTML, raw logs, or dumps**.

### 8.1. Generate artifacts at a CI-trusted location

Example of a **dedicated report-export test** inside the `com.acme.securityreport` module package. This test is selected individually in CI, never run concurrently with another writer targeting the same file:

`src/test/java/com/acme/securityreport/SafeReportExportTests.java`:

```java
package com.acme.securityreport;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@Tag("safe-report-export")
@ApplicationModuleTest
class SafeReportExportTests {

    @Autowired SafeSecurityReportWriter writer;

    @Test
    void exportsOnlyAfterCanaryVerification(@TempDir Path staging)
            throws Exception {

        String configuredDirectory =
                System.getProperty("safe.report.dir");

        assertThat(configuredDirectory != null
                && !configuredDirectory.isBlank())
                .as("CI must supply safe.report.dir")
                .isTrue();

        String canary = "TEST_ONLY_CANARY_" + UUID.randomUUID();

        var observation = new SecurityCheckObservation(
                SecurityCheckCode.REPORT_FIELD_ALLOWLIST,
                CheckOutcome.PASSED,
                "synthetic+" + canary + "@example.invalid",
                "Bearer " + canary,
                "https://example.invalid/?token=" + canary,
                "Synthetic exception with " + canary);

        Path candidate = writer.save(observation, staging);
        String content = Files.readString(
                candidate, StandardCharsets.UTF_8);

        boolean safe = content.equals(
                "format_version=1\n"
                + "check=REPORT_FIELD_ALLOWLIST\n"
                + "outcome=PASSED\n")
                && !content.contains(canary);

        // Do not copy/publish if verification fails.
        assertThat(safe)
                .as("allowlist verification must pass before export")
                .isTrue();

        Path destination = Path.of(configuredDirectory);
        Files.createDirectories(destination);

        Files.copy(candidate,
                destination.resolve("security-summary.txt"),
                java.nio.file.StandardCopyOption.REPLACE_EXISTING);
    }
}
```

**What the export test actually proves:** *REPORT_FIELD_ALLOWLIST* was verified with a synthetic canary, and **only the verified file** was copied from staging to the CI directory. This is **not** a rollup of the entire security suite, so never present `outcome=PASSED` in this file as "all security tests passed." Overall suite status still depends on the build's **exit code and test reports**.

**Why use `@TempDir` before copying?** If the writer accidentally writes the canary to the file, the test fails **before** copying to the upload path. Staging still holds synthetic data during execution, so never upload staging and let JUnit clean up temp dirs per its lifecycle.

To produce a **multi-test summary report**, run a **post-suite aggregator** taking verified outcomes and an allowlisted schema as inputs; never let multiple test methods race to write a shared file.

### 8.2. GitHub Actions illustration: upload only a narrow path

This workflow **illustrates a job in GitHub Actions** with Java/Maven, using the Maven wrapper and the test class written above:

```yaml
name: security-report-safe

on:
  pull_request:

jobs:
  security:
    runs-on: ubuntu-latest
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run report safety verification
        run: >
          ./mvnw -B
          -Dtest=SafeReportExportTests
          -Dsafe.report.dir=target/safe-reports
          test

      - name: Check only the sanitized artifact
        run: |
          test -f target/safe-reports/security-summary.txt
          if grep -Eqi 'Bearer |authorization|access_token|password|@' \
              target/safe-reports/security-summary.txt; then
            echo "Unsafe field marker detected in report" >&2
            exit 1
          fi

      - name: Upload sanitized report only
        uses: actions/upload-artifact@v4
        with:
          name: safe-security-report
          path: target/safe-reports/security-summary.txt
          if-no-files-found: error
          retention-days: 7
```

**Accompanying conditions:**

- This is an **illustrative report-safety stage**, not a replacement for full architecture/security/DB/broker tests. Production pipelines must run **all required gates** in their respective jobs.
- `grep -Eqi` is only a **defense-in-depth heuristic**; it cannot detect every secret. The primary defense is the writer allowlist and byte-level readback tests.
- `grep -q`/`-q` returns exit status **without printing matching lines**, preventing CI logs from exposing tokens when violations are detected.
- `if-no-files-found: error` prevents missing reports from turning into silent successes.
- `retention-days` is a platform-supported **artifact retention limit**, not an access control. Review repository/org settings and legal policies too.
- `permissions: contents: read` restricts job permissions in the example; artifact view/download access remains governed by platform and repository policies.
- On public repositories or untrusted PRs, assess disclosure/poisoning risks before uploading; never access secrets or upload raw logs just to debug.

### Never perform the following actions

```yaml
# Anti-pattern: accidentally uploading unvetted sensitive data
with:
  path: |
    target/**
    build/**
    **/*.log
```

Also never run `cat target/surefire-reports/*.xml` or `grep -n "token" ...` in CI to inspect leaks: those commands can print **the sensitive content itself** to the console. Scanners/gates should report **error codes and violation categories**, while detailed samples, if truly needed, belong in an appropriately restricted channel.

## 9. Maven/Gradle reports: configure properly without creating a false sense of security

How build tools emit outputs varies across versions. The goal here is to **identify all copies of reports**, not mask failures or skip tests.

### Maven Surefire/Failsafe

Maven Surefire provides settings affecting test output:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <!-- Console output is redirected to files.
             This is NOT a secret redaction mechanism. -->
        <redirectTestOutputToFile>true</redirectTestOutputToFile>
    </configuration>
</plugin>
```

When `redirectTestOutputToFile` is enabled, raw stdout/stderr moves into files rather than the console. Surefire XML can also contain `<system-out>`/`<system-err>` depending on version and configuration; current Surefire documentation provides `enableOutErrElements`. **Never** toggle one option and claim data leaks are solved—audit everywhere output is persisted.

If your project uses Maven Failsafe for `*IT`, it produces separate reports/outputs. Never audit only `target/surefire-reports/` while overlooking integration reports.

**Rule:** tests must never emit raw secrets to stdout or failure messages in the first place; report generators receive only allowlisted fields; raw build outputs need strict access control, clear retention, and incident procedures on failures.

### Gradle TestLogging

Example configuration to **reduce console log verbosity**, not sanitize XML:

```groovy
tasks.withType(Test).configureEach {
    testLogging {
        events 'failed', 'skipped'
        exceptionFormat = 'short'
        showStandardStreams = false
    }
}
```

Gradle documentation distinguishes **console test logging** from **file test reports**. `showStandardStreams=false` does not mean `system-out` is removed from all reports or that test processes stop writing output elsewhere. `exceptionFormat='short'` does not strip failure messages constructed from raw data.

Also note:

- Gradle typically generates XML/HTML reports under `build/test-results` and `build/reports/tests`; paths can be customized.
- Maven Surefire/Failsafe write XML/text reports under `target`.
- Report entries, screenshots, request dumps, and attachments from other plugins live in **different** paths.
- Never allow data to leak to the console hoping CI artifact uploads exclude console logs: CI logs themselves are storage requiring protection.

### Verify the full lifecycle

1. Run tests with **synthetic canaries**, never real tokens.
2. Check console output (printing no forbidden content even when detecting violations).
3. Check JUnit XML/HTML, Surefire/Failsafe/Gradle report files, and test result attachments.
4. Check actual artifact upload paths and download permissions.
5. Check the **failure path** using a synthetic mutation; confirm that when tests fail, reports and logs still reveal no canary.
6. If any leak indicator is found, **fail the gate and handle the report as a security incident**—do not merely delete the local file.

## 10. Runbook, checklist, and exercises

### 10.1. Runbook when a scanner or reviewer finds sensitive data

| Situation | Priority action | What NOT to do |
| --- | --- | --- |
| Synthetic canary appears in safe report | Fail test/gate; locate the field serialized outside the allowlist | Loosen regex to "make it green" |
| Real token/PII appears in CI logs/artifacts | Restrict access; revoke/rotate secrets if needed; follow incident process | Re-run and assume the old copy vanished |
| JUnit XML contains raw exception | Fix assertion/error mapping; inspect report builders too | Only turn off console output |
| HTTP request dump includes `Authorization` | Disable raw request logs; replace with allowlisted status/route codes | Print more logs to debug publicly |
| Testcontainers `getLogs()` contains credentials | Stop uploading raw logs; identify who writes credentials to container stdout | Run `docker logs` in public CI logs |
| Report exports cleanly while all tests skipped | Fail pipeline via executed-count/required-gate policy | Manually mark `PASSED` |
| Artifact has excessive retention / broad access | Fix ACLs, retention, lifecycle; audit existing artifacts | Change retention only for future runs |

**Handle incidents properly:** if a real token was exposed, treat it as compromised; depending on credential type, revoke/rotate it, assess who had access, purge artifacts/logs per platform policy, and record the incident. Deleting a file from the workspace after upload **does not revoke** copies in artifact stores or caches.

### 10.2. Checklist before saving and publishing reports

- [ ] Reports have a finite **allowlist schema**, never serializing raw test/domain objects.
- [ ] Both **PASSED and FAILED** outcomes are exported under the same safety policy.
- [ ] Zero passwords, bearer tokens, API keys, cookies, refresh tokens, private keys, or DB credentials.
- [ ] Zero real emails, phone numbers, addresses, or sensitive resource/customer IDs.
- [ ] Zero raw requests/responses, URL query strings, or unclassified `Throwable#getMessage()`.
- [ ] Test names, filenames, and parameterized display names contain no user data.
- [ ] Failing assertions never print actual objects, records, or HTTP responses carrying secrets.
- [ ] `@TempDir`/staging is used when verifying files prior to publishing; staging is never uploaded.
- [ ] Readback tests verify **the saved file's bytes** match the allowlist.
- [ ] Canaries/negative controls use **test-only synthetic secrets** with zero external validity.
- [ ] JUnit XML, Maven/Gradle reports, stdout/stderr, and stack traces are audited separately.
- [ ] MockMvc, SQL bind logging, Testcontainers `getLogs()`, Kafka payloads, and event registries are never uploaded raw.
- [ ] CI artifacts specify **only the verified file**, never broad globs like `target/**` or `build/**`.
- [ ] Scanners fail with **error codes/labels**, never printing matched secret snippets.
- [ ] Retention, access permissions, handling of existing artifacts, and runner security are defined.
- [ ] If reports fail to generate or zero required tests executed, the gate never passes falsely.
- [ ] `ApplicationModules.verify()` and behavioral security tests continue running independently of report-privacy checks.

### 10.3. Practice exercises

1. **Classification:** Given fields `checkId`, `outcome`, `ownerEmail`, `Authorization`, `fullUrl`, and `errorMessage`, define a minimal report allowlist.
2. **`toString()` risk:** Why can a Java `record` containing `authorizationHeader` expose tokens during `log.info("{}", record)`?
3. **Writer:** Implement `SafeSecurityReportWriter` emitting only `format_version`, `check`, and `outcome` as enums.
4. **Readback:** Use `@TempDir` to write a file and read it back with `Files.readString`; assert the schema without printing the full actual report on failure.
5. **Both states:** Run `@EnumSource(CheckOutcome.class)` and verify neither `PASSED` nor `FAILED` contains the synthetic canary.
6. **Mutation:** Temporarily append `observation.authorizationHeader()` in the writer. Why must the canary test fail and be reverted immediately?
7. **Assertions:** Compare `assertThat(response).isEqualTo(expected)` against checking `status == 403` via a boolean. Which risks printing raw responses on failure?
8. **TestReporter:** Write `reporter.publishEntry("check", "INVOICE_OWNER_GUARD")`. Why must `requestBody` never be published?
9. **JUnit XML:** A suite prints no tokens to the console, yet XML still contains `system-out`. What is the next check?
10. **Maven/Gradle:** Why are `redirectTestOutputToFile=true` and `showStandardStreams=false` not redaction controls?
11. **Spring Modulith:** A `Scenario` times out and the exception holds a serialized `OrderPaid` with an email. Which error code can enter a public report instead of the raw payload?
12. **Testcontainers:** When a PostgreSQL container fails, should the entire `container.getLogs()` be uploaded as a CI artifact? Describe a controlled diagnostic approach.
13. **CI artifacts:** You change a workflow from `target/**` to allowlist `target/safe-reports/security-summary.txt`; why is fixing the path still insufficient to protect console logs?
14. **Incidents:** If a real access token is found in an artifact uploaded yesterday, why is deleting today's local file insufficient?
15. **Quality gates:** The report-privacy test passes while all DB security tests were skipped. How do you design the gate so it never falsely states "all security tests passed"?

**Hints:** (1) enum metadata only; (2) auto-`toString()`; (3) projection; (4) boolean assertions; (5) both outcomes; (6) test fails without printing raw content; (7) comparing raw objects leaks easily; (8) report entries can be persisted; (9) audit XML/plugin outputs; (10) they only alter storage location or console display; (11) `EVENT_STATE_TIMEOUT`; (12) sanitized diagnostics needed; (13) console logs are a separate surface; (14) rotate/revoke and handle stored copies; (15) executed-count checks, independent quality gates.

### 10.4. References

- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): categories of data to exclude from logs, input handling, storage protection, and access control.
- [JUnit Jupiter — TestReporter](https://docs.junit.org/current/api/org.junit.jupiter.api/org/junit/jupiter/api/TestReporter.html): `publishEntry(...)` and reporting entries.
- [JUnit Jupiter — TempDir](https://docs.junit.org/current/api/org.junit.jupiter.api/org/junit/jupiter/api/io/TempDir.html): isolated temporary directories for tests.
- [Maven Surefire — Plugin Parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo): `redirectTestOutputToFile`, `enableOutErrElements`, and reports.
- [Maven Surefire — Report Plugin](https://maven.apache.org/surefire/maven-surefire-report-plugin/): test report aggregation.
- [Gradle — Testing in Java and JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): XML/HTML test reports and console test logging.
- [Gradle — TestLogging DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.logging.TestLogging.html): `showStandardStreams`, exception formatting, and limits of console settings.
- [GitHub Actions — upload-artifact](https://github.com/actions/upload-artifact): `path`, `if-no-files-found`, `retention-days`.
- [GitHub Docs — Artifact and Log Retention](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository): retention and administrative controls.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and module test lifecycles.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication registry, event payloads, and async handling.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): architecture gates separate from runtime security/report gates.
- [Testcontainers Java — Container Logs](https://java.testcontainers.org/features/container_logs/): `getLogs()` and `followOutput(...)`, requiring dedicated policies when persisted.
