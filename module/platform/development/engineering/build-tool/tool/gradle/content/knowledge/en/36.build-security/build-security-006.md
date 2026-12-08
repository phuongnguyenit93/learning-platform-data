# Reducing Sensitive Data in Gradle Logs, Test Reports, and Build Scans

## 1. Why Is This Lesson Important?

Gradle is a build tool, yet it also concentrates a large amount of technical data: repository configuration, compiler errors, test results, Java process outputs, developer machine paths, account names, OS info, CI logs, and release metadata. That data aids debugging, but a single uncontrolled log line can expose a repository password, API token, personal data, or customer data.

An often-overlooked risk: **a secret can appear in multiple places at the same time**. For instance, a test prints an access token with `System.out.println`; depending on configuration, that string can enter:

- The Gradle or IDE console.
- Logs saved by the CI provider.
- JUnit XML, inside `system-out` or `system-err`.
- HTML test reports or binary test results used to generate reports.
- Build Scan/Develocity if test output capture is enabled.
- Artifacts automatically uploaded to CI storage.
- Tickets, chats, or screenshots copied by an investigator.

Merely "hiding a line on the console" does not make the other copies safe. Aim to **avoid generating sensitive content in logs and reports in the first place**, and then use Gradle settings, access controls, and inspection processes as additional layers of defense.

This lesson belongs to **Build Tool Gradle**, group **Build Security**, titled **"Reducing Sensitive Data in Gradle Logs, Test Reports, and Build Scans"**.

After completing it, you will be able to:

1. Identify secrets, personal data, internal information, and sensitive metadata in a build.
2. Map data paths across stdout/stderr, exception messages, JUnit XML/HTML, Build Scans, and CI artifacts.
3. Distinguish **collection minimization**, **redaction/masking**, **obfuscation**, **access restriction**, and **post-incident deletion**.
4. Configure Groovy DSL to reduce console test logging and omit stdout/stderr from JUnit XML.
5. Understand why test failures and HTML reports can still retain data even after disabling XML stdout.
6. Retrieve credentials via Gradle typed APIs or environment providers without hardcoding or printing them.
7. Configure the Develocity Gradle plugin to disable build/test output capture and obfuscate certain identifying metadata, with its limitations clearly explained.
8. Write a deterministic **Java 17 + Gradle + JUnit 5** lab requiring no real secrets.
9. Run a Java 17 canary report scanner without re-printing matched content.
10. Design fail-closed CI for uninspected reports with retention and permission controls.
11. Respond properly if data has already appeared in logs, test reports, or a Build Scan.
12. Avoid security misconceptions around **`--quiet`**, **`--stacktrace`**, **`--debug`**, **`showStandardStreams=false`**, CI masking, or Build Scan viewer permissions.

## 2. What Is "Sensitive Data" in a Gradle Context?

Sensitivity comes in many levels:

| Category | Example | Risk If Leaked into Logs |
| --- | --- | --- |
| **Authentication secrets** | Maven repository password, deploy token, SSH private key, OIDC token, signing key | Others can access systems or publish forged artifacts |
| **Personal data** | Real email, phone number, address, internal user ID, session identifier | Privacy violation, user identification |
| **System information** | Username/hostname, internal IP, user home, workspace path | Reveals organizational/infrastructure structure |
| **Product information** | Confidential project name, internal endpoint, branch or task name containing customer code | Leaks roadmap, architecture, operations |
| **Test data** | Request/response payloads, production fixtures, assertion values, stack traces | Can contain PII or real business data |
| **Reports/artifacts** | JUnit XML, HTML reports, log bundles, ZIP build outputs, Gradle cache | Can retain copies longer than the original console |
| **Diagnostic metadata** | Build Scan tags/custom values, commit messages, environment info | Shared to external services or unintended viewers |

**Not all data is a secret**, yet being able to observe a value internally does not mean it is permitted to be published to an external service.

Illustrative examples always use **synthetic canaries**, never real passwords or customer data. A string named **TRAINING_CANARY_NOT_A_SECRET** is strictly training text and cannot authenticate to any system.

## 3. Threat Model: Who Can See the Output?

Before enabling logging or scans, answer four questions:

1. **Source**: Which values could be sensitive? Do they come from a CI secret store, `.env` file, API response, database, or test result?
2. **Channel**: Can the value enter stdout, stderr, stack traces, build script loggers, JUnit XML, HTML, Build Scans, artifacts, or Gradle daemon logs?
3. **Audience**: Who can access CI logs, build artifacts, agent machines, Build Scan links, issue trackers, and chat?
4. **Retention**: How long is the data kept? Who can delete it? Are there backups or copies that cannot be immediately revoked?

A model:

~~~text
CI secret store / repository credential / test fixture
                         |
                         v
              Gradle settings + build logic
                         |
        +----------------+----------------+
        |                |                |
        v                v                v
  Task logger       Java/Test JVM     Plugin/HTTP client
        |                |                |
        +--------+-------+----------------+
                 |
        stdout / stderr / failures
                 |
       +---------+------------+----------------+
       |                      |                |
       v                      v                v
  CI console log          JUnit results      Build Scan
       |                 XML / HTML / binary    |
       v                      |                v
  CI retention            artifact upload    scan server
       |                      |                |
       +----------------------+----------------+
                              |
                           readers
~~~

The strongest defense occurs **before data ever becomes a log/report**. Deleting after sharing is only damage control.

### 3.1. Secret Transmission Paths Must Be as Short as Possible

Instead of reading a token into a String and printing it alongside a request, pass secrets through the proper authentication API, avoid keeping unnecessary copies, and never place values in task descriptions, paths, Build Scan custom values, or exceptions.

### 3.2. Environment Variables Are Not Automatically Safe

Storing a token in an environment variable is safer than hardcoding it in Git, **but remains dangerous** if code executes:

~~~groovy
logger.lifecycle(System.getenv('PRIVATE_REPOSITORY_PASSWORD'))
~~~

This is a **bad example to recognize**, not something to put in a runnable lab. Reading from the environment is only safe when build logic and plugins **do not expose it to any output channel**.

## 4. Priority Order for Reducing Leakage

Apply multiple layers in order:

1. **Data minimization**: tests use synthetic data; logs contain only approved statuses, counts, latencies, and correlation IDs.
2. **Safe-by-design APIs**: credentials pass into repository/publishing APIs; never manually construct logs carrying secrets.
3. **Structured logging**: allow only approved public fields; never stringify entire requests/responses.
4. **Report configuration**: reduce stdout/stderr in JUnit XML; configure `testLogging`.
5. **Scan capture controls**: disable unneeded Build Scan output types; obfuscate specific identifying fields.
6. **Access control**: restrict CI artifacts/scans to need-to-know groups using authentication, TLS, and short retention.
7. **Detection**: scan reports, logs, and artifacts with synthetic canaries/test patterns; monitor policy violations.
8. **Incident response**: revoke/rotate secrets, restrict view access, delete/quarantine copies, and investigate the leak source.

String-based masking is only a **fallback defense**; it cannot reliably strip transformed, URL-encoded, base64-encoded, JSON-escaped, multiline, or partially leaked tokens in stack traces.

## 5. Gradle Console Logging: What Users See

Gradle has logging levels such as `QUIET`, `LIFECYCLE`, `INFO`, and `DEBUG`. Common commands:

~~~bash
./gradlew test --console=plain
./gradlew test --quiet
./gradlew test --info
./gradlew test --debug
./gradlew test --stacktrace
~~~

**Key warnings:**

- **`--quiet`** reduces lines printed to the console, but does not make a secret placed inside an exception safe. Nor does it sanitize JUnit XML, HTML, or Build Scans.
- **`--info`** and especially **`--debug`** can surface extra details from tasks, plugins, HTTP clients, and Gradle internals. Do not run debug on CI holding credentials without controlling log output.
- **`--stacktrace`** aids error diagnosis, yet exception messages, file paths, package names, and nested causes can be sensitive.
- **`--console=plain`** only changes console formatting; it is not a security feature.
- **`logger.lifecycle`**, **`logger.info`**, **`println`**, and **`System.out.println`** must never receive raw tokens or personal data.
- Build scripts/plugins can emit logs during the configuration phase, before Test tasks even run.

### 5.1. Example Against Indiscriminate Logging

Do not do:

~~~groovy
def accessToken = providers
        .environmentVariable('DEPLOY_TOKEN')
        .orNull

logger.lifecycle('Deploy token: ' + accessToken)
~~~

This is an anti-pattern—**never run with a real secret**. When checking whether configuration is present, report only non-disclosing info:

~~~groovy
def hasToken = providers
        .environmentVariable('DEPLOY_TOKEN')
        .map { !it.isBlank() }
        .getOrElse(false)

logger.lifecycle('Deploy credential configured: ' +
        (hasToken ? 'yes' : 'no'))
~~~

The second snippet only illustrates a **yes/no** signal. For some systems, even disclosing whether a credential was supplied is metadata that should not be published; better still is validating only when the task needing the secret is selected.

### 5.2. Never Put Secrets in Task Names or Command Lines

Avoid:

~~~bash
./gradlew publish -PreleasePassword=THIS_IS_NOT_A_REAL_PASSWORD
~~~

Even though the string is fake, **this way of passing values must not be used for real secrets**: CLI arguments can appear in shell history, process inspection, or command-invocation audit logs.

Similarly, a task name containing a real email/user ID can appear in timelines, reports, and Build Scans. Keep task names stable and free of user data.

## 6. Prefer Gradle Typed Credentials APIs

Gradle provides Typed Credentials APIs so repository credential handling stays clear without manually printing or embedding tokens in URLs. Gradle security guidance recommends typed credentials and secret stores instead of placing secrets in checked-in `gradle.properties`.

**Optional repository example** (not part of the runnable lab, as `.invalid` intentionally has no real server):

~~~groovy
repositories {
    maven {
        name = 'privateArtifacts'
        url = uri('https://repository.example.invalid/releases')
        credentials(PasswordCredentials)
    }
}
~~~

Gradle reads credentials by repository name: for example, **`privateArtifactsUsername`** and **`privateArtifactsPassword`** via Gradle properties/environment-backed project properties. CI can supply them from a secret store as environment variables:

~~~text
ORG_GRADLE_PROJECT_privateArtifactsUsername
ORG_GRADLE_PROJECT_privateArtifactsPassword
~~~

Never write real values of these variables into `build.gradle`, committed `gradle.properties`, logs, or test reports. With the fake `.invalid` repository, the snippet illustrates the API only and cannot resolve real dependencies.

### 6.1. Why Are Typed Credentials Better Than Constructing URLs?

Never construct URLs like:

~~~text
https://username:password@repository-host/path
~~~

because the URL can be printed when a request fails, in proxy logs, exception messages, or diagnostic tools.

With **`credentials(PasswordCredentials)`**, Gradle manages credential fields through the API and supports redaction in Gradle/Build Scan-managed channels. **This is not an absolute shield:** a plugin calling `logger.lifecycle(password)` can still expose the value.

### 6.2. Put Secrets in the Right Place

- **CI**: use a runner-provided secret store, least-privilege roles/permissions, and environment variables restricted to trusted jobs.
- **Developer machines**: prefer credential managers/environment providers over plain-text files.
- **Gradle User Home**: protect filesystem permissions since it can hold Gradle properties, init scripts, credentials, and daemon logs.
- **Repository source**: never commit tokens; never hardcode "temporary" sample credentials and forget to remove them.
- **Untrusted PRs**: never supply publish/signing tokens, and never let them trigger trusted credentialed jobs arbitrarily.

### 6.3. Configuration Cache and Secrets

The Configuration Cache stores build configuration state. Do not resolve secrets early in the configuration phase and store Strings inside task inputs, cacheable outputs, or static objects. Use Providers/typed credential APIs following their proper lifecycle to avoid turning secrets into serializable/loggable data.

Passing secrets via providers also **does not eliminate the need to audit plugins**: `build.gradle`, `settings.gradle`, `buildSrc`, and init scripts can run arbitrary code with the user's privileges.

## 7. Test JVM Stdout/Stderr and Gradle Console Are Distinct

A `Test` task runs JUnit in a forked JVM. Test code may call:

~~~java
System.out.println("Status: OK");
System.err.println("Diagnostic: safe-category");
~~~

These are **safe strings**, used only as examples. Replacing them with an HTTP response body or an `object.toString()` containing a credential makes the output sensitive.

In Gradle Groovy DSL, control console logging:

~~~groovy
tasks.withType(Test).configureEach {
    testLogging {
        events 'failed', 'skipped'
        showStandardStreams = false
        exceptionFormat =
                org.gradle.api.tasks.testing.logging
                    .TestExceptionFormat.SHORT
    }
}
~~~

**Meaning:**

- Requests only `failed`/`skipped` console test events per chosen policy.
- **`showStandardStreams=false`** tells Gradle not to display test STDOUT/STDERR on the console.
- **`exceptionFormat=SHORT`** trims stack trace details in regular test logs.
- This configuration **does not alter the nature of failures**, does not sanitize what tests actually write, and does not clean all reports.
- Other log levels/plugin listeners can still output more info; **`--debug`** makes no security promise.

Do not set **`showExceptions=false`** blindly to hide test failures. What matters is that **exception messages in application code and tests are written safely**.

## 8. JUnit XML: Captures Stdout/Stderr by Default

The Gradle `Test` task generates JUnit-compatible XML (plus HTML/binary results) by default. Per Gradle Java testing documentation, these options:

- **`includeSystemOutLog`** defaults to **`true`**.
- **`includeSystemErrLog`** defaults to **`true`**.

Thus, even when the console hides `System.out` lines, the XML can still contain them.

To stop writing stdout/stderr into XML:

~~~groovy
tasks.withType(Test).configureEach {
    reports {
        junitXml {
            required = true
            includeSystemOutLog = false
            includeSystemErrLog = false
        }
    }
}
~~~

This setting only controls **`system-out`/`system-err` elements inside JUnit XML**. It **does not guarantee** the XML is free of sensitive data in:

- **`testcase` names** or dynamic/parameterized test display names.
- **`failure` messages** and assertion actual/expected values.
- **Stack traces** or exception causes.
- **Class/package names** and source paths.
- **Other report formats** produced by Gradle or plugins.

### 8.1. Example Leak from an Assertion

Do not write:

~~~java
assertEquals(expectedSecret, actualSecret);
~~~

when an assertion failure can print both actual and expected values into JUnit XML and the CI console.

Instead, verify **non-disclosing behavior** or sanitized results. For example:

~~~java
assertTrue(result.isAuthorized());
~~~

using appropriate types, and avoid building failure messages containing passwords, tokens, cookies, or raw payloads. **Do not replace strong assertions with vague ones just to avoid logs:** design assertions that still test logic thoroughly while keeping failure output safe.

### 8.2. Test Names Can Also Leak Data

Do not generate dynamic test names like:

~~~text
test_login_user@example.com_token_XYZ
~~~

if the email/token is real data. Test names appear in XML, HTML, Build Scans, and CI test history. Name tests by *behavior*:

~~~text
rejectsExpiredCredential
returnsUnauthorizedForInvalidSession
masksSensitiveFields
~~~

### 8.3. Test Data from Production

Do not copy production user records or raw database dumps into fixtures merely because they reproduce a bug quickly. Build synthetic datasets preserving the needed shape/constraints using fake user IDs, `.invalid` or `.example` email domains, and unprivileged canary tokens.

## 9. HTML and Binary Test Results Remain a Separate Channel

Gradle Java testing produces HTML reports, JUnit XML, and binary results for reporting. Each type may have a different retention policy.

- HTML test reports usually reside in **`build/reports/tests/test/`**.
- XML results usually reside in **`build/test-results/test/`**.
- Binary test results may reside under **`build/test-results/test/binary/`**; do not upload the entire folder when only XML is needed.
- Plugins that aggregate test reports can copy/render errors or stdout elsewhere.
- CI JUnit parsers can extract failure text and display it in a web UI.

**Do not assume disabling `includeSystemOutLog`/`includeSystemErrLog` also cleans HTML/binary reports.** Whether those formats include stdout/errors can vary by Gradle/plugin version. Most importantly: **test code must not print secrets**.

### 9.1. Upload Only What CI Needs

If CI only needs test outcomes, upload only the appropriate files after policy review. Avoid:

~~~yaml
path: |
  .
~~~

because uploading the entire workspace can include caches, `.env`, build intermediates, key files, and debug logs.

Narrow the scope:

~~~yaml
path: |
  build/test-results/test/TEST-*.xml
~~~

Even JUnit XML with stdout/stderr omitted still requires auditing failure messages and test names. If your organization requires storing HTML, apply the same inspection, permission, and retention policies rather than treating it as a filtered copy of the XML.

## 10. What Is a Build Scan and What Can It See?

Build Scan/Develocity helps inspect the task graph, dependency behavior, cache hits, test outcomes, JVM/environment metadata, and other diagnostics. It is very helpful, yet it is also **a data egress channel**.

Example invocation:

~~~bash
./gradlew build --scan
~~~

Depending on the Gradle/Develocity plugin version, configuration, and service, this command can apply scan integration or use a declared plugin. If the scan is published to an external service, data leaves the local/CI environment. Before enabling it, check:

1. Which server/tenant receives the scan?
2. Which accounts can view it?
3. Which terms and data collection scope apply?
4. Does the data include source-derived identifiers, test failures, or environment metadata?
5. Which obfuscation/capture controls are enabled?
6. Are scan links posted into public CI logs or issue trackers?
7. What are the retention, deletion, access audit, and incident response policies?

Do not paste a Build Scan link into public chat just because the URL is hard to guess. **An unguessable URL does not replace access control.**

### 10.1. Notable Metadata Categories

Depending on plugin/version/configuration, a scan can record:

- Gradle/JDK/OS details.
- Username, hostname, IP addresses, and user home information.
- Tasks, dependencies, project names, and source file paths.
- VCS metadata, branch/commit information.
- Test class names, results, durations, and failures.
- Console build output or test output if capture is enabled.
- Custom values, tags, and links added by the team.
- Resource/process information.
- Compiler/test errors that may carry data from sources or fixtures.

Per Develocity documentation, **source code and produced artifacts are not uploaded as a full source bundle by default**, yet error messages and metadata can reveal content. Do not turn that statement into a promise that "scans contain no sensitive data."

## 11. Disabling Build/Test Output Capture in Develocity

With the modern Develocity Gradle plugin, capture properties exist. **This is an optional `settings.gradle` configuration for organizations that have approved Develocity**, not part of the basic lab that runs without a scan plugin.

Groovy DSL example:

~~~groovy
plugins {
    id 'com.gradle.develocity' version '4.6.0'
}

rootProject.name = 'gradle-report-privacy-lab'

develocity {
    buildScan {
        capture {
            buildLogging = false
            testLogging = false
            resourceUsage = false
        }
    }
}
~~~

Conditions for each item:

- The plugin must resolve from an allowed source, and its version must be compatible with the Gradle Wrapper in use.
- **`buildLogging=false`** disables capturing build output logging into the scan.
- **`testLogging=false`** disables capturing test output logging into the scan.
- **`resourceUsage=false`** reduces a form of system telemetry when unnecessary.
- **Critically important:** Per Develocity docs, **disabling test output capture does not disable collecting test failures**. Exception/failure text can still expose PII/secrets.
- The configuration above **does not prevent the Gradle console or JUnit XML/HTML from storing data**; manage each channel separately.
- Nor does it clean previously published scans.

In self-hosted environments, configure **`develocity.server`** and authentication/tenant policies per organizational docs. Never hardcode a scan access key, disable TLS verification, or auto-accept terms on behalf of other users.

### 11.1. Disabling Output Capture via JVM System Properties

With the Develocity Gradle plugin properly applied, you can use:

~~~bash
./gradlew build \
  -Dscan.capture-build-logging=false \
  -Dscan.capture-test-logging=false \
  --scan
~~~

System properties are a layer of capture control, **not a secret redactor**. If plugins add custom values holding tokens, if failure text contains PII, or if data sits in other metadata, it can still appear.

### 11.2. Do Not Enable `--scan` Without Approval

If data must stay strictly internal and there is no approved Develocity server, use **`--profile`**, controlled local **`--info`**, and managed JVM profilers rather than publishing scans. Never enable scans on PRs from untrusted sources or when test fixtures are not yet synthetic/sanitized.

## 12. Obfuscation in Build Scans: Scope and Limits

The Develocity plugin provides obfuscation functions for certain identifying metadata fields. Example **added to `develocity.buildScan` in settings**, not a built-in Gradle core plugin feature:

~~~groovy
develocity {
    buildScan {
        obfuscation {
            username { ignored -> 'hidden-user' }
            hostname { ignored -> 'hidden-host' }
            ipAddresses { addresses ->
                addresses.collect { address -> '0.0.0.0' }
            }
            externalProcessName { ignored -> 'external-process' }
        }
    }
}
~~~

This is illustrative Groovy DSL per Develocity 4.6.0. In production, verify the exact API for your plugin version. Obfuscation affects **only those corresponding fields**, not a regex run across the entire scan.

For example, replacing `username` with **`hidden-user`** does not mean:

- Real emails in test exceptions are hidden.
- Tokens in custom values are hidden.
- Secrets written in task paths will not appear.
- Hostnames/IPs elsewhere in the scan disappear.
- Usernames are hidden in the CI console/JUnit HTML.
- Scans published yesterday are updated.

**Attribute obfuscation is not global redaction.** If requirements demand broader protection than the plugin offers, do not publish scans or enforce stricter server/capture policies.

## 13. Never Put Secrets in Custom Build Scan Data

Build Scans support tags, links, and custom values to analyze builds by environment/CI job. Add only information confirmed to be non-sensitive.

**Appropriate data examples:** job type **`verify`**, Gradle version, public build type, category **`jdk17`** if policy permits.

**Inappropriate:**

- CI tokens or signing private keys.
- Raw environment variables.
- Basic Authorization headers.
- Full URLs containing userinfo/query tokens.
- User/customer emails taken from production fixtures.
- Database connection strings.
- Unsanitized HTTP request/response bodies.
- Unnecessary phone numbers, person names, or internal hostnames.

Do not use:

~~~groovy
// ANTI-PATTERN: illustrative only, never apply in practice.
develocity {
    buildScan {
        value 'deploy-token',
                System.getenv('DEPLOY_TOKEN')
    }
}
~~~

Even when Team/CI allows private scans, do not turn them into a secrets store. Build Scans may have broader access permissions than a secret manager.

## 14. Java 17 Lab — Safe at the Source

We will build a simple Java 17 Gradle project needing no real secrets. Goals:

- A function that takes **synthetic** inputs and returns only a redacted summary.
- A Java `main` printing only the public summary.
- JUnit 5 tests verifying the function **does not place sensitive inputs in output**.
- The Gradle `Test` task prints no stdout/stderr to the console or JUnit XML.
- Keep JUnit XML so CI can read results, while reminding that HTML/failure messages still need inspection.
- A small Java 17 tool scanning reports/fixtures with a synthetic canary **without printing matched contents**.
- A CI workflow that uploads reports only after the audit step succeeds.

**Directory tree:**

~~~text
gradle-report-privacy-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/
│   ├── main/java/org/example/safety/ReportSummary.java
│   └── test/java/org/example/safety/ReportSummaryTest.java
├── tools/
│   └── src/main/java/org/example/audit/ArtifactAudit.java
├── audit-fixtures/
│   ├── clean/report.xml
│   └── leaky/report.xml
└── .github/workflows/report-hygiene.yml
~~~

Requires JDK 17 and a compatible Gradle Wrapper. If no wrapper exists yet, generate one from an organization-trusted Gradle installation via **`gradle wrapper`**, verify Wrapper JAR/distribution URL/SHA-256 per policy, and commit the wrapper files. Never run the wrapper of an unfamiliar repository before inspecting trust boundaries.

### 14.1. settings.gradle

~~~groovy
rootProject.name = 'gradle-report-privacy-lab'
~~~

The lab **does not enable Build Scan automatically**. This is intentional: a first security example must run locally without sending metadata to an external service. Apply the Develocity configuration from Section 11 only once a real server/approval is in place.

### 14.2. build.gradle

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'org.example.safety.ReportSummary'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    testLogging {
        events 'failed', 'skipped'
        showStandardStreams = false
        exceptionFormat =
                org.gradle.api.tasks.testing.logging
                    .TestExceptionFormat.SHORT
    }

    reports {
        junitXml {
            required = true
            includeSystemOutLog = false
            includeSystemErrLog = false
        }
        html.required = true
    }
}
~~~

**Detailed explanation:**

- **`application`** adds the Java plugin and **`run`** task.
- Java toolchain and **`options.release`** lock target 17.
- JUnit Jupiter/Launcher sit on the test classpath, not production `runtimeClasspath`.
- **`useJUnitPlatform()`** is configured on `Test` tasks.
- **`showStandardStreams=false`** suppresses test JVM console output.
- **`includeSystemOutLog=false`/`includeSystemErrLog=false`** stop XML from saving stdout/stderr.
- **`html.required=true`** keeps HTML for diagnostics; HTML is not guaranteed clean automatically. The lab is safe because tests do not log sensitive inputs; before uploading HTML from a real application, audit it.
- **`exceptionFormat=SHORT`** trims stack trace info in normal console output without altering exception messages.
- No task prints environment variables, no secrets are in the build script, and `--scan` is not enabled.

### 14.3. ReportSummary.java

Create **`src/main/java/org/example/safety/ReportSummary.java`**:

~~~java
package org.example.safety;

import java.util.Objects;

public final class ReportSummary {
    private ReportSummary() {
    }

    public static String safeSummary(
            String principal,
            String credential,
            int processed) {

        Objects.requireNonNull(principal);
        Objects.requireNonNull(credential);

        if (processed < 0) {
            throw new IllegalArgumentException(
                    "processed must be non-negative");
        }

        return "STATUS=OK;processed=" + processed
                + ";principal=[REDACTED]"
                + ";credential=[REDACTED]";
    }

    public static void main(String[] args) {
        String result = safeSummary(
                "person@example.invalid",
                "TRAINING_CANARY_NOT_A_SECRET",
                3);

        System.out.println(result);
    }
}
~~~

**Exact stdout of Java Main:**

~~~text
STATUS=OK;processed=3;principal=[REDACTED];credential=[REDACTED]
~~~

No real secret in the code. Both email and credential are synthetic test data. **`safeSummary` does not return those two values**, outputting only the status/counter and fixed markers.

In production, there is often no reason to pass a token into a summary function at all: a better architecture completely separates authentication/secret handling from logging. The lab passes the values deliberately to teach preventing disclosure.

### 14.4. ReportSummaryTest.java

Create **`src/test/java/org/example/safety/ReportSummaryTest.java`**:

~~~java
package org.example.safety;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReportSummaryTest {
    @Test
    void masksSensitiveInputs() {
        String actual = ReportSummary.safeSummary(
                "person@example.invalid",
                "TRAINING_CANARY_NOT_A_SECRET",
                3);

        assertEquals(
                "STATUS=OK;processed=3;principal=[REDACTED]"
                + ";credential=[REDACTED]",
                actual);

        assertFalse(
                actual.contains("person@example.invalid"));

        assertFalse(
                actual.contains("TRAINING_CANARY_NOT_A_SECRET"));
    }

    @Test
    void rejectsNegativeCountWithoutEchoingInputs() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ReportSummary.safeSummary(
                        "person@example.invalid",
                        "TRAINING_CANARY_NOT_A_SECRET",
                        -1));
    }
}
~~~

Both JUnit test methods are designed to pass. Do not use **`System.out.println`** inside tests and do not put input values inside assertion failure messages.

**If a failure occurs:** asserting the fixed expected string only reveals the safe summary string. The exception **`processed must be non-negative`** contains neither principal nor credential. This illustrates non-disclosing exception message design.

### 14.5. Running the Lab with Gradle

Linux/macOS:

~~~bash
./gradlew clean test --console=plain
./gradlew -q run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean test --console=plain
.\gradlew.bat -q run
~~~

Main program stdout:

~~~text
STATUS=OK;processed=3;principal=[REDACTED];credential=[REDACTED]
~~~

Gradle may add task status lines on the `test` command; there is no fixed exact stdout for the entire build log.

### 14.6. Compiling/Running Java 17 Without Gradle

Linux/macOS from root:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
  -d out \
  src/main/java/org/example/safety/ReportSummary.java
java -cp out org.example.safety.ReportSummary
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -encoding UTF-8 -d out src\main\java\org\example\safety\ReportSummary.java

java -cp out org.example.safety.ReportSummary
~~~

Identical stdout:

~~~text
STATUS=OK;processed=3;principal=[REDACTED];credential=[REDACTED]
~~~

`javac`/`java` verifies the Java source and stdout, **not Gradle logging, JUnit XML, or Build Scan settings**. Those require observing actual Gradle tasks/reports.

## 15. Java 17 `ArtifactAudit`: Detecting Canaries Without Printing Secrets

A common mistake when scanning logs is using `grep` to print the entire matching line, thereby re-introducing the sensitive value into CI logs. The tool below prints only **`PASS`/`FAIL` and file counts**, never contents or matching lines.

Create **`tools/src/main/java/org/example/audit/ArtifactAudit.java`**:

~~~java
package org.example.audit;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;

public final class ArtifactAudit {
    private ArtifactAudit() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: ArtifactAudit <directory> <synthetic-canary>");
        }

        Path directory = Path.of(args[0]);
        String canary = args[1];

        if (!Files.isDirectory(directory) ||
                canary.isBlank()) {
            throw new IllegalArgumentException(
                    "A report directory and canary are required");
        }

        List<Path> files;

        try (Stream<Path> stream = Files.walk(directory)) {
            files = stream
                    .filter(Files::isRegularFile)
                    .filter(path -> {
                        String name = path.getFileName()
                                .toString().toLowerCase(Locale.ROOT);

                        return name.endsWith(".xml")
                                || name.endsWith(".html")
                                || name.endsWith(".txt")
                                || name.endsWith(".log")
                                || name.endsWith(".json");
                    })
                    .sorted()
                    .toList();
        }

        if (files.isEmpty()) {
            throw new IllegalStateException(
                    "No eligible report files found");
        }

        int matchedFiles = 0;

        for (Path file : files) {
            String content = Files.readString(
                    file, StandardCharsets.UTF_8);

            if (content.contains(canary)) {
                matchedFiles++;
            }
        }

        if (matchedFiles == 0) {
            System.out.printf(
                    Locale.ROOT,
                    "AUDIT=PASS;FILES=%d%n", files.size());
        } else {
            System.out.printf(
                    Locale.ROOT,
                    "AUDIT=FAIL;FILES=%d;MATCHED_FILES=%d%n",
                    files.size(), matchedFiles);
            System.exit(2);
        }
    }
}
~~~

Advantages:

- **Never prints matched contents**, even on failure.
- Never prints filenames, as filenames can also contain private identifiers.
- Scans common text report formats (`XML`/`HTML`/`TXT`/`LOG`/`JSON`).
- **Exit code 2** when a canary is found; CI can fail.
- **Fail closed** if the directory is missing, the canary is blank, or no files exist.
- Uses Java 17 **`Stream.toList()`**, `Files.readString`, UTF-8, and try-with-resources.

**Limitation:** This is strictly a training tool for a *synthetic canary*. It does not detect all tokens/PII, alternate encodings, binary data, compressed archives, or images. A production security scanner requires governed policy/multi-pattern detection and must never log sensitive content when reporting findings.

### 15.1. Two Illustrative Fixtures

Create **`audit-fixtures/clean/report.xml`**:

~~~xml
<testsuite tests="1" failures="0">
    <testcase name="safeTest"/>
</testsuite>
~~~

Create **`audit-fixtures/leaky/report.xml`**:

~~~xml
<testsuite tests="1" failures="0">
    <testcase name="unsafeTest"/>
    <system-out>TRAINING_CANARY_NOT_A_SECRET</system-out>
</testsuite>
~~~

The second fixture **intentionally leaks a harmless canary** to test the scanner. Never use a real secret. Both fixtures are standalone training files, not Gradle `Test` task reports, and must not be uploaded with production artifacts.

### 15.2. Compiling and Running the Scanner

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
  -d out \
  tools/src/main/java/org/example/audit/ArtifactAudit.java

java -cp out org.example.audit.ArtifactAudit \
  audit-fixtures/clean TRAINING_CANARY_NOT_A_SECRET
~~~

Exact stdout:

~~~text
AUDIT=PASS;FILES=1
~~~

Run with the fixture containing the canary:

~~~bash
java -cp out org.example.audit.ArtifactAudit \
  audit-fixtures/leaky TRAINING_CANARY_NOT_A_SECRET
~~~

Exact stdout before the process returns exit code 2:

~~~text
AUDIT=FAIL;FILES=1;MATCHED_FILES=1
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null

javac --release 17 -encoding UTF-8 -d out tools\src\main\java\org\example\audit\ArtifactAudit.java

java -cp out org.example.audit.ArtifactAudit audit-fixtures\clean TRAINING_CANARY_NOT_A_SECRET
~~~

**Pass only a synthetic canary as a CLI argument.** Never pass a real credential as a process argument for scanning: secrets can appear in shell history/process listings. Production tools should read detection rules from a file/secret-safe channel without disclosing them.

### 15.3. Scanning Gradle Test Results

After **`./gradlew test`** succeeds:

~~~bash
java -cp out org.example.audit.ArtifactAudit \
  build/test-results/test TRAINING_CANARY_NOT_A_SECRET

java -cp out org.example.audit.ArtifactAudit \
  build/reports/tests/test TRAINING_CANARY_NOT_A_SECRET
~~~

File counts can vary across Gradle versions, so a fixed `FILES` stdout count is not promised. In the lab, reports are designed to contain no canary because tests do not log values, assertion/exception text is safe, and JUnit XML stdout/stderr is disabled.

**Important:** The scanner checks for the canary in text reports; it is not proof that zero private data exists. A failing test with raw exception messages from another module can still leak secrets undetected by a canary scanner.

## 16. Why Trimming Console + XML Is Still Not Enough

Analyze a failing test:

~~~java
throw new IllegalStateException(
        "Authentication failed for user=" + userEmail
        + ";token=" + accessToken);
~~~

This is an **illustrative anti-pattern**, not applied in the lab. Even with **`showStandardStreams=false`** and **`includeSystemOutLog=false`**, the exception message can enter the **JUnit XML `failure` element**, HTML, CI test summaries, or Build Scan failure records.

Better approach:

~~~java
throw new IllegalStateException(
        "Authentication failed: CREDENTIAL_REJECTED");
~~~

Operators still know the failure category without needing the email or token. If correlation for investigation is needed, generate a policy-approved identifier containing no PII/secrets, and look it up in a separately access-controlled system.

### 16.1. Assertion Failures

Do not build an assertion message from an entire HTTP response or an `object.toString()` of a token-bearing object. Instead use:

- HTTP status code.
- Standardized error category.
- Non-sensitive field names.
- Item counts or booleans.
- Shareable request ID.
- Sanitized result.

### 16.2. Stack Traces

Even when the exception message is safe, file paths, class names, SQL error context, or nested causes can be sensitive. **`exceptionFormat=SHORT`** only controls one display format. For production exceptions, design an exception hierarchy and safe error envelopes to protect data at the source.

### 16.3. Test Fixtures

Use fake user records, synthetic access tokens, and `.invalid` endpoints. If a production bug must be reproduced, create a **sanitized reproduction** through an approved process; never copy raw database rows into Git/CI.

## 17. Gradle Daemon Logs, Caches, and Other Copies

Build output can be retained outside **`build/reports/`**:

- Gradle Daemon logs under **`GRADLE_USER_HOME/daemon/`**.
- CI job logs/console captures.
- IDE run/debug logs.
- Gradle local configuration cache under **`.gradle/configuration-cache/`**.
- Task output build cache when task outputs hold data.
- External report aggregation services.
- CI notifications/webhooks/emails/chat.
- Build Scan server and scan link metadata.

**Do not misunderstand:**

- **Task output build cache** stores outputs of cacheable tasks, creating risk if a task writes a secret to its output.
- **Dependency cache** stores Maven artifacts/metadata; not a safe place for private user files.
- **Configuration cache** stores configuration state; it has its own protections, yet you should not deliberately serialize secrets into the task model.
- **Daemon** is a long-lived process that can retain state/logs across builds. Never share user homes/daemons between jobs across different trust boundaries.

Disabling Build Scans **does not delete content already sitting in other caches/log files**. Incident response must locate every copy.

## 18. CI: Scanning Before Uploading Reports

A GitHub Actions workflow for the **lab**, using no real secrets:

Create **`.github/workflows/report-hygiene.yml`**:

~~~yaml
name: Gradle report hygiene

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Gradle environment
        uses: gradle/actions/setup-gradle@v6

      - name: Verify tests without Build Scan
        run: |
          ./gradlew --no-daemon test --console=plain

      - name: Compile report auditor
        shell: bash
        run: |
          mkdir -p out
          javac --release 17 -encoding UTF-8 \
            -d out \
            tools/src/main/java/org/example/audit/ArtifactAudit.java

      - name: Audit JUnit XML
        run: |
          java -cp out org.example.audit.ArtifactAudit \
            build/test-results/test \
            TRAINING_CANARY_NOT_A_SECRET

      - name: Audit HTML report
        run: |
          java -cp out org.example.audit.ArtifactAudit \
            build/reports/tests/test \
            TRAINING_CANARY_NOT_A_SECRET

      - name: Upload reviewed JUnit XML
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: safe-test-summary
          path: build/test-results/test/TEST-*.xml
          if-no-files-found: error
          retention-days: 7
~~~

**Intentional security choices:**

- Does not run **`--scan`** or **`--debug`**.
- Does not inject signing/repository tokens into untrusted pull requests.
- **`permissions: contents: read`** limits the job's GitHub token privileges.
- Does not enable test **`showStandardStreams`**.
- Runs the auditor over JUnit XML and HTML with the synthetic canary.
- Uploads JUnit XML only when both tests and audits succeed.
- Does not upload HTML/binary reports or the entire workspace.
- **`retention-days: 7`** is illustrative; follow organizational retention policies.
- Failing tests keep CI red; no **`continue-on-error`** or **`|| true`**.

**Limitation:** If tests fail, the scan/archival steps do not run by default; this reduces the risk of uploading unreviewed reports, yet leaves no diagnostic artifacts in CI. In production, design a **quarantine/limited-access** channel to store diagnostic reports after scanning/appropriate redaction, even on test failure. Never "fix" it by uploading all failure logs publicly.

### 18.1. GitHub Secret Masking Does Not Replace Safe Design

CI providers can mask declared secrets, yet masking is often not guaranteed for:

- Transformed values (hashes, base64, URL encoding).
- Substrings of a token.
- Structured JSON or multiline output.
- Dynamic secrets not registered with the runner.
- Reports/artifacts that bypass the console masker.
- Data published before masking is applied.

Prevent code from writing secrets first, and treat masking as an extra layer of defense. Never use **`echo`** on a real secret to test whether masking works.

## 19. Testing with Synthetic Canaries

A verification technique needing no real secrets:

1. Use an easily recognizable canary that has **zero access** to any system.
2. Pass the canary into a **safe** handler/report function.
3. Run unit tests and the Gradle build.
4. Scan permitted inspection channels: JUnit XML, HTML, CI logs, custom reports.
5. Ensure the scanner **never prints the value** when detected.
6. Fix at the source if the canary ever appears.
7. Repeat for plugins and custom tasks that can log.
8. Do not publish scans until capture policies and server access have been verified.

A canary scanner is only a regression check for **chosen paths**. It does not detect all secrets/PII; real governance requires approved secret scanners, DLP policies, code reviews, and permission checks.

### 19.1. Why Not `grep` Out the Entire Matching Line?

A command like:

~~~bash
grep -R "TRAINING_CANARY_NOT_A_SECRET" build/reports
~~~

is harmless in training with a fake canary, yet doing the equivalent with a **real secret pattern** can leak even more data to the CI console. The lab scanner prints **the count of matching files**, never the lines holding data.

### 19.2. Never Let a Scanner Create Another Sensitive Copy

Keep scan output free of:
- Full matching lines.
- Raw binary dumps.
- Raw JSON payloads.
- Stack traces containing secrets.
- File paths containing customer names unnecessarily.

A safe finding can include category, severity, count, and an internal incident ID; sensitive details belong only in an access-controlled quarantine store.

## 20. Test Task Policy Across Multiple Modules

In a multi-project build, each module may use JUnit/TestNG and its own `Test` task. Configuring only root **`:test`** leaves **`:api:test`**, **`:cli:test`**, or **`integrationTest`** with default stdout/stderr XML capture.

Package the policy into a convention plugin or apply it deliberately:

~~~groovy
// Illustrative snippet inside a Java convention plugin.
tasks.withType(Test).configureEach {
    testLogging {
        events 'failed', 'skipped'
        showStandardStreams = false
    }
    reports.junitXml.includeSystemOutLog = false
    reports.junitXml.includeSystemErrLog = false
}
~~~

**Key point:** Use **`configureEach`** so it applies to `Test` tasks created later. Plugin policies should be opted into by modules or enforced via approved mechanisms. Never scatter root **`subprojects {}`** blocks carelessly without understanding the task graph, isolated projects, and plugin scopes.

### 20.1. Other Test Task Executions

- `UnitTest`, `IntegrationTest`, and `ContractTest` can have distinct sources/outputs.
- Third-party report plugins can produce separate XML/HTML with their own settings.
- Test retry plugins can record failed attempts; initial failures can still contain sensitive data.
- Test report aggregation creates additional storage/publishing locations.
- JUnit parameterized display names must be sanitized even when `TestLogging` suppresses stdout.

### 20.2. Never Turn Off All Test Diagnostics

Silencing all failures just to "prevent leaks" lets bugs slip through. The right solution is:
- Safe exception and assertion messages.
- Limited detail in public CI.
- Access-controlled quarantine for detailed diagnostics.
- Red build status on test failures.
- Structured failure categories instead of request/response dumps.

## 21. Dependency/Publishing Failures Can Also Leak Data

Although the exercises focus on logs/test reports/Build Scans, Gradle dependency and publishing tasks are a common leak source:

- HTTP 401/403 response bodies can echo request context.
- Repository URLs containing userinfo or query tokens.
- Proxy/HTTP debug output can include headers depending on libraries/plugins.
- Publishing exceptions include destination URLs, artifact coordinates, and stack traces.
- Task descriptions or custom loggers printing credentials when debugging.
- Gradle Build Scans recording project/task/plugin/dependency metadata.

Recommendations:

1. Never embed credentials inside repository URLs.
2. Use **`credentials(PasswordCredentials)`**, environment/secret providers, or approved signing solutions.
3. Never enable HTTP wire logging in jobs holding tokens without redaction.
4. Separate trusted release jobs from PR verification.
5. Report only policy-approved status codes/categories and request IDs.
6. Never automatically print entire response bodies on authentication failures.
7. Review plugin versions, Wrapper integrity, and init scripts because they run with the build user's permissions.

## 22. Governing Build Scan and Artifact Access

### 22.1. Access Control

- Only staff/teams with a need may view scans holding sensitive project details.
- Use identity providers/SSO per policy.
- Never treat an unguessable URL as the sole data protection.
- Never paste scan links into unclassified tickets or public forums.
- Configure view permissions, retention, and deletion policies on the server.
- Maintain an audit trail when access/exports are allowed.

### 22.2. Data Retention

If reports are only needed for CI debugging for 7 days, do not keep them for 365 days by default. Minimum retention may still be governed by compliance/audit rules; pick per policy rather than guessing.

**Retention does not replace source prevention:** a log holding a secret for even a few seconds can be accessed before expiration.

### 22.3. Never Make Access Public to Fix Permission Errors

When someone cannot open a Build Scan/CI artifact, do not switch it to public just to send a link to an external person. Use access-request mechanisms or a sanitized summary.

## 23. Distinguishing Masking, Redaction, and Obfuscation

| Technique | Example | Benefit | Limitation |
| --- | --- | --- | --- |
| **Avoid generating data** | Log only `STATUS=OK` instead of full request | Lowest risk | Must be designed at source |
| **Redaction** | `Credential=[REDACTED]` | Preserves field meaning | Must cover every path |
| **Masking** | CI replaces a known token with asterisks | Console fallback layer | Can miss variants and artifacts |
| **Obfuscation** | Scan `username` → `hidden-user` | Reduces identifiers in a field | Does not mean the entire scan is clean |
| **Truncation** | Print only first 30 chars | Reduces exposure volume | For tokens, even a prefix can be sensitive |
| **Hashing** | Hash user ID | Preserves correlation | Vulnerable to brute-force/re-identification if input space is small |
| **Access control** | Scan restricted to project team | Limits viewers | Does not remove data from storage |
| **Retention** | Reports deleted after policy window | Reduces exposure duration | Cannot revoke already-copied data |

**Do not automatically assume a "hash" is anonymous** when email/phone input spaces are small. When correlation is required, consider keyed HMAC or system-generated opaque correlation IDs per security policy. Never print signing/HMAC keys in logs.

## 24. Common Errors and Misconceptions

| Symptom | Misconception / Cause | Resolution |
| --- | --- | --- |
| Console hides stdout, yet XML still has it | `showStandardStreams` is console-only | Disable XML `includeSystemOutLog`/`ErrLog` |
| Disabled XML stdout, yet failure holds token | Assertion/exception message contains token | Fix exception/assertion at source |
| HTML report holds sensitive inputs | HTML is a separate channel from XML | Avoid logging raw data; audit HTML |
| Build Scan still shows test failures | `testLogging` capture false does not omit test failures | Safe failure messages or do not publish scan |
| Username still leaks elsewhere | Obfuscation affects only specific fields | Audit all scan metadata |
| Build Scan link posted in public issue | Crossed trust boundary | Restrict access, revoke/delete per policy |
| Used `--quiet` and thought logs were clean | Only reduces console verbosity | Audit other reports/artifacts/scans |
| `--debug` exposed a token | Plugin/library debug output | Disable debug, rotate token if exposed |
| Credential in URL | Embedded userinfo/query token | Typed credentials, secret store |
| Email leaked in test name | Dynamic display name held real user | Name by behavior, synthetic data |
| Test output uploaded inside ZIP | Entire workspace uploaded | Allowlist required artifacts |
| Canary scan PASSES yet secret still present | Scanner only knows one marker | Multi-rule/DLP scanner and review |
| CI masked console, yet artifact leaked | Masker does not run on ZIP/XML | Inspect each artifact separately |
| Build cache holds secret output | Task cached sensitive data | Never cache secret-dependent tasks |
| Configuration cache holds sensitive value | Secret read eagerly at configuration | Providers/typed credentials; protect cache dir |
| Failed CI job has no report | Upload gated behind security check | Access-controlled quarantine channel |
| Output printed in stack trace | Exception carried raw payload | Safe exception envelope |
| Community plugin logs headers itself | Third-party logging | Review/update/replace plugin |
| Token appeared, then log was deleted | Token could already have been copied | Revoke/rotate first, incident process |
| Cannot delete scan immediately | Server retention/delete policy | Admin/security team; restrict access while handling |

## 25. Incident Response When a Secret Appears in Logs

If a real credential has appeared in the CI console, JUnit report, or Build Scan:

1. **Stop sharing** the link/report; restrict access immediately where possible.
2. **Classify the data:** which token, what permissions, which environment, whether PII is involved.
3. **Revoke/rotate the secret immediately** per policy; never wait simply because "the link is private."
4. **Identify all copies:** CI logs, artifacts, binary results, HTML, Build Scans, daemon logs, caches, chat/issues, backups.
5. **Contact the security/incident team** to delete or quarantine data per retention/compliance rules.
6. **Review access logs** for signs of credential misuse.
7. **Fix the leak source:** exceptions, test stdout, plugin loggers, request dumps, CI scripts, custom scan tags.
8. **Retest with a synthetic canary**; never re-print the real secret to "verify."
9. **Add a regression gate** and update onboarding/review procedures.
10. **Document lessons learned** using sanitized info without copying credentials into the postmortem.

Deleting the report file alone is **not enough**: secrets can persist in copies, CI-managed logs, or prior downloads. Rotation/revocation is usually mandatory.

### 25.1. When Data Is PII Rather Than a Credential

There is not always a "token to rotate." Follow organizational privacy incident procedures: restrict access, investigate scope, delete/quarantine copies, assess notification obligations if applicable, and fix the code so that data is no longer emitted.

### 25.2. Do Not Unlawfully Destroy Evidence

Incidents may require preserving evidence per procedure. Do not delete production/CI logs arbitrarily before the security team instructs you. Access restriction and rotation can proceed immediately per runbook, while retention/legal holds must obey policy.

## 26. Code Review Checklist for Gradle Build Logic

When reviewing `build.gradle`, `settings.gradle`, convention plugins, `buildSrc`, or init scripts, ask:

- Do any **`println`/`logger.lifecycle`/`info`/`debug`** calls concatenate tokens, passwords, cookies, or PII?
- Does anything call **`System.getenv()`** and print names/values or dump the whole env?
- Are secrets passed via **`-P`/`-D`/command line**?
- Do any repository URLs embed usernames/passwords?
- Are `gradle.properties` files containing secrets committed?
- Do task names, output directories, or Build Scan custom values carry customer data?
- Is HTTP request/response dumping enabled?
- Do test assertions/failures stringify raw sensitive expected/actual objects?
- Do dynamic test display names include PII?
- Is **`showStandardStreams`** enabled in CI?
- Do **`includeSystemOutLog`/`includeSystemErrLog`** match policy?
- Are HTML/binary report outputs audited/upload-restricted?
- Is there a Build Scan capture/obfuscation/access policy?
- Are scans auto-published without consent/approval?
- Does CI upload all of **`build/`**, **`.gradle/`**, **`~/.gradle/`**, or env dumps?
- Are trusted release credentials separated from untrusted PR jobs?
- Are caches/configuration caches/daemons isolated across trust boundaries?
- Are there synthetic canary regression tests and non-disclosing finding reports?
- Are incident response owners, retention, and revocation policies defined?

## 27. Practical Exercises

### Exercise 1 — Data Map

Trace an environment variable **`PUBLISH_TOKEN`** (without using a real value) through `build.gradle`, an HTTP client, console, JUnit XML, HTML, CI artifacts, and Build Scan. Which channels are default, and which require configuration?

### Exercise 2 — Console and XML

Run the lab tests, open **`build/test-results/test/`** and **`build/reports/tests/test/`**. Explain why disabling **`showStandardStreams`** differs from **`includeSystemOutLog=false`**.

### Exercise 3 — Assertion Messages

On a test branch, write a failing assertion using only a synthetic canary (not a secret). Observe the failure text in XML/HTML. Then change the assertion to a safe status and revert the test failure.

### Exercise 4 — Test Names

Create a JUnit parameterized test whose display name carries a fake email. Check whether the test name enters the report; rewrite it as a behavior-based name.

### Exercise 5 — `ArtifactAudit`

Run the scanner on **`audit-fixtures/clean`** and **`audit-fixtures/leaky`**; confirm `PASS` and `FAIL` without printing the canary in scanner stdout.

### Exercise 6 — Scanner Limitations

Create a fixture containing a base64 encoding of the synthetic canary. Why does a simple substring matcher miss it? Outline a controlled detection approach that still avoids printing raw data.

### Exercise 7 — Credentials

Convert an example repository containing a fake userinfo URL to **`credentials(PasswordCredentials)`**. Name the properties and explain why plugin logging still needs review.

### Exercise 8 — Configuration Cache

Find where a build script resolves an env var early and stores a secret String in the task model (using only a fake canary). Refactor it to use Provider/typed credential APIs. Explain the risk with serialized state.

### Exercise 9 — Scan Capture

In a sandbox permitted to publish scans, set Develocity capture flags to `false` and compare which categories remain. Why can test failure metadata still appear?

### Exercise 10 — Obfuscation

Configure scan username/hostname/IP obfuscation per the plugin docs. Verify that a custom value containing a fake email is not automatically scrubbed.

### Exercise 11 — CI Artifact Allowlist

Change a workflow from uploading all of `build/` to uploading only XML when the audit `PASSES`. Explain the impact on HTML/binary reports and retention.

### Exercise 12 — Security Incident

Assume a fake token with deploy rights was printed in a CI log. Write the handling sequence: revoke, containment, audit copies, rotation, regression test; why is deleting the log insufficient?

### Exercise 13 — Build Scan Link Sharing

Someone suggests making a scan public to debug faster. Design a way to share sanitized information instead of opening scan access to everyone.

### Exercise 14 — Third-Party Plugin

Review a plugin that produces its own JSON/HTML report. Why is configuring Gradle JUnit XML alone not enough? Which fields must be audited?

### Exercise 15 — DLP Gate

Draft a scanner policy covering multiple secret/PII types, severity classification, non-disclosing findings, false-positive review, and fail-closed artifact upload.

## 28. Self-Check Questions

1. Why can a secret have multiple copies after a single test run?
2. Does `showStandardStreams=false` make JUnit XML completely clean?
3. Is `includeSystemOutLog` `true` or `false` by default?
4. Is `includeSystemErrLog` `true` or `false` by default?
5. Which JUnit XML fields can still reveal data after disabling stdout?
6. Why must HTML test reports be checked separately?
7. Which categories of information can a Build Scan contain?
8. Does Develocity `buildLogging=false` block JUnit XML?
9. Does Develocity `testLogging=false` remove test failures?
10. Does obfuscating `username` hide an email in an exception?
11. Why not put tokens in Build Scan custom values?
12. How does `--quiet` differ from security redaction?
13. Why does `--debug` increase leakage risk?
14. Why are credentials in URLs dangerous?
15. How do Gradle typed credential APIs help?
16. Can you commit a `gradle.properties` containing a password?
17. Why can a CI environment variable still be exposed?
18. Why not pass real tokens in CLI args?
19. Why can `assertEquals(rawSecret, rawSecret)` be unsafe on failure?
20. Why can dynamic test names be sensitive?
21. Does the lab's `ArtifactAudit` catch every secret?
22. Why does `ArtifactAudit` omit matching lines?
23. Why must a canary be synthetic and unprivileged?
24. If the JUnit XML scanner FAILS, should the artifact be uploaded publicly?
25. When tests fail, how do you retain diagnostics securely?
26. Why does masking not protect ZIP artifacts?
27. Why is an unguessable Build Scan link not access control?
28. What state can the Configuration Cache store?
29. Why is a cache output containing a credential dangerous?
30. Once a secret is exposed, which critical step cannot be replaced by deleting logs?
31. Who must be involved in incident response?
32. Why can a Build Scan still leak even though source code is not uploaded by default?
33. Which build entry points execute code before normal tasks?
34. When should `--scan` not be used?
35. Why is prevention at the source stronger than downstream redaction?

**Suggested Answers:** (1) console/reports/scans/CI all capture outputs; (2) no; (3) true; (4) true; (5) failure/stack/name/class; (6) different format; (7) environment/tasks/dependencies/tests/logs; (8) no; (9) no; (10) no; (11) scans are not secret stores; (12) only reduces verbosity; (13) adds diagnostics; (14) URLs leak easily; (15) managed API/redaction; (16) no; (17) code can log it; (18) history/process capture; (19) failure prints raw values; (20) reports save names; (21) no; (22) avoids secondary leaks; (23) avoids exposing real secrets; (24) no; (25) restricted quarantine channels; (26) console maskers do not edit files; (27) view permissions are required; (28) task graph/configuration model; (29) caches distribute outputs; (30) revoke/rotate; (31) security/privacy/owners; (32) metadata/failures expose data; (33) init/`buildSrc`/included builds/plugins; (34) without policy/server approval; (35) prevents all copies.

## 29. Checklist for CI and Development Teams

- [ ] No production credentials or PII in test fixtures.
- [ ] Log only structured safe fields; never dump request/response objects.
- [ ] Exception messages free of tokens, passwords, cookies, or personal identifiers.
- [ ] Assertions do not put raw sensitive expected/actual values into failures.
- [ ] Dynamic test names and report links free of PII.
- [ ] Gradle `TestLogging` suppresses console stdout/stderr per policy.
- [ ] JUnit XML `includeSystemOutLog=false`, `includeSystemErrLog=false` if unneeded.
- [ ] Never assume XML settings sanitize HTML/binary reports.
- [ ] All `Test` tasks, including integration tests, follow policy.
- [ ] Build Scan server/tenant and Terms of Use approved.
- [ ] Develocity output capture/obfuscation matches plugin version.
- [ ] Understand that test failures are still collected when test output capture is off.
- [ ] No secrets added to Build Scan tags/custom values/links.
- [ ] Build Scan access control and retention governed.
- [ ] CI avoids arbitrary `--debug` when secrets are present.
- [ ] Credentials live in secret stores/typed APIs, not hardcoded in source.
- [ ] Avoid secrets in CLI args or repository URLs.
- [ ] Gradle User Home and daemon logs protected by permissions.
- [ ] Never share configuration cache/build cache across inappropriate trust boundaries.
- [ ] Upload only allowlisted artifacts after inspection.
- [ ] Artifact scanners never print matching lines or secret values.
- [ ] Synthetic canary regression tests and broader scanner policies in place.
- [ ] Quarantine channel exists for failure reports needed for investigation.
- [ ] Appropriate CI retention and log access auditing configured.
- [ ] Never attach raw logs/artifacts to public support tickets.
- [ ] Revoke/rotate procedures ready if a token leaks.
- [ ] Separate privacy incident workflow for PII.
- [ ] Security review required for third-party Gradle plugins.
- [ ] Never auto-publish `--scan` on untrusted code/unreviewed fixtures.
- [ ] Verify runtime Gradle/JUnit/Develocity versions before relying on any property.
- [ ] Test every security policy against actual reports, not just by reading `build.gradle`.

## 30. Official Documentation

- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html)
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle — Test Task DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html)
- [Gradle — TestLogging DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.logging.TestLogging.html)
- [Gradle — Build Scan Basics](https://docs.gradle.org/current/userguide/build_scans.html)
- [Gradle — Logging and Output](https://docs.gradle.org/current/userguide/logging.html)
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html)
- [Gradle — Supported Repository Protocols and Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html)
- [Develocity Gradle Plugin 4.6 User Manual](https://docs.develocity.ai/gradle/4.6/gradle-plugin/)
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [GitHub Actions — Security Hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)

**Conclusion:** Securing logs, reports, and Build Scans starts with **keeping sensitive data out of those channels**. Gradle provides tools to reduce console test output and configure JUnit XML; Develocity supports limiting output capture and obfuscating certain identifying info. Yet these controls **do not automatically sanitize exceptions, assertions, test names, HTML/binary reports, custom values, or previously published data**. With a Java 17 lab, synthetic canaries, a fail-closed scanner, CI artifact allowlists, typed credentials, and clear incident response, a team can preserve needed diagnostics while sharply reducing data leakage risk.
