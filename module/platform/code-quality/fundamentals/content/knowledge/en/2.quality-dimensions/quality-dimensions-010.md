# Compatibility and Environment Adaptability

A Java application works fine on a developer's laptop yet fails during deployment: the report directory path exists only on Linux, the server's JDK version lacks a newer API, or a partner system cannot parse the returned data. Each bug surfaces in a different place, yet all raise the same quality question: **does the source code work properly in the environments and with the systems it must serve?**

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that make source code **reliable, understandable, and easy to change**. This lesson belongs to the **Quality Dimensions** group and focuses on two closely linked capabilities: **compatibility** with other systems and **adaptability** when the execution environment changes.

## Learning Objectives

After this lesson, you can:

- Distinguish **interoperability**, **co-existence**, **environment adaptability**, and **backward compatibility**.
- Spot implicit assumptions regarding OS, JDK, configuration, data, resources, and integration interfaces.
- Apply Java coding practices that help applications adapt to file paths, time zones, and deployment configs.
- Establish evaluation criteria and tests suited to the environments, versions, and systems genuinely requiring support.

## 1. Understanding Both Capabilities Properly

**Compatibility** reflects how well software operates when **sharing an environment or exchanging information with other software**. Two common facets are:

1. **Co-existence:** applications share resources without causing unacceptable impact on one another, such as avoiding port conflicts or exhausting CPU, RAM, or database connections.
2. **Interoperability:** systems exchange and use information meaningfully through agreed APIs, messages, files, or protocols.

**Environment adaptability** reflects how well software can operate across **defined environments** with reasonable code changes and adjustment effort. Environments may differ in OS, JDK, database, deployment config, locale, or network infrastructure. This capability connects to **portability**; it does not mean one application must run on every possible platform.

Additionally, **backward compatibility** addresses the **relationship between versions**: after an upgrade, whether previously supported usage patterns or legacy data formats continue working. This specific concern frequently arises in both integrations and environment migrations.

| Concept | Key question | Example |
| --- | --- | --- |
| Co-existence | Does it run stably when sharing resources? | Two services on the same host do not collide on ports or exceed memory limits |
| Interoperability | Do systems exchange and interpret data consistently? | Order service sends the exact expected currency unit to payment service |
| Environment adaptability | Does it run properly in required target environments? | A program runs on both Linux and Windows when configured appropriately |
| Backward compatibility | Does the new version preserve the old contract within supported scope? | API adds an optional field while older clients still process responses |

**Key point:** software may run across multiple operating systems yet integrate poorly via APIs; conversely, it may exchange data smoothly with partner systems yet only run in a single deployment setup. Evaluate each aspect separately.

## 2. Why Does This Capability Connect Directly to Code Quality?

Source code frequently embeds **implicit assumptions** that only hold in development environments:

- A directory always exists and the process always has write permission.
- The server uses the same time zone, locale, and character encoding as the developer's machine.
- Every environment runs the same JDK version or database configuration.
- Other services return JSON fields in a fixed format and never add new fields.
- Network ports, database connections, and memory are always available.

When the environment shifts, these assumptions turn into failures. If they are scattered throughout the codebase, fixing bugs touches many places, resists testing, and invites regressions. Conversely, **separating config from business logic**, **explicit communication contracts**, and **isolated dependencies** make code easier to understand, modify, and operate.

This relationship follows a clear chain:

~~~
Implicit assumptions in code
        ↓
Environment / version / partner changes
        ↓
Unexpected behavior or integration failure
        ↓
Urgent fixes, higher risk and maintenance cost
~~~

The design goal is not adding abstraction layers for every imaginable scenario, but **placing genuinely needed variations where they are easy to configure, test, and replace**.

## 3. Adapting to Operating Systems and File Paths

Suppose an application must export CSV reports both on a developer's machine and on a deployment server. The following snippet depends on one specific path:

~~~java
Path output = Path.of("/opt/service/output/report.csv");
Files.writeString(output, csvContent);
~~~

That path may not exist, lack write permissions in another environment, or lack equivalent meaning across operating systems. The issue lies in **hard-coded assumptions about directory layout and access rights**.

A more flexible approach receives the target directory from deployment configuration:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReportExporter {
    public void export(String csvContent) throws Exception {
        String reportDir = System.getenv("REPORT_DIR");
        if (reportDir == null || reportDir.isBlank()) {
            throw new IllegalStateException("REPORT_DIR must be configured");
        }

        Path output = Path.of(reportDir).resolve("report.csv");
        Files.createDirectories(output.getParent());
        Files.writeString(output, csvContent, StandardCharsets.UTF_8);
    }
}
~~~

In this example:

- `REPORT_DIR` is configured per environment; business code needs no edits when changing directories.
- `Path.resolve()` joins path segments according to OS rules.
- `StandardCharsets.UTF_8` explicitly specifies text encoding.
- Missing-config exceptions surface early with a clear message, avoiding silently writing to an unintended location.

However, the code still requires **valid write permissions**, sufficient disk space, and clear rules for handling an already-existing file. Adaptability is only achieved once both code and deployment config are verified.

## 4. Adapting to Time, Locale, and Data

The same instant in time displays differently in Vietnam and Japan. Likewise, decimal separators or text collation can vary by `Locale`. If business logic implicitly relies on the server's default time zone, switching environments can corrupt payment deadlines, report dates, or job schedules.

For example, store absolute timestamps with `Instant`, then convert to the required time zone for display:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant createdAt = Instant.parse("2026-11-16T02:30:00Z");

ZonedDateTime vietnamTime = createdAt.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
);
~~~

`Instant` represents a specific point on the timeline. `ZoneId` clarifies regional time interpretation. This avoids relying on the machine's default time zone, though **business rules** still decide when to use absolute instants versus local wall-clock dates/times (such as opening daily at 09:00).

For monetary values or data passed between systems, clearly define **units, data types, and interchange formats**. For instance, `"1,500"` can be parsed as fifteen hundred or one point five depending on convention. Use fixed machine-readable formats internally; format by `Locale` only at the user-facing boundary.

## 5. Interoperability Between Systems: Valid Syntax Is Not Enough

Suppose an ordering service returns:

~~~json
{
  "orderId": "A-102",
  "totalAmount": 150000,
  "currency": "VND",
  "createdAt": "2026-11-16T02:30:00Z"
}
~~~

For another service to **use this data properly**, both sides must agree on at least:

- `orderId` is a string identifier, not automatically converted to a number.
- `totalAmount` is an amount in the defined unit (e.g., whole VND), not an undocumented smaller subunit.
- `currency` specifies the currency explicitly; never guess from user language.
- `createdAt` is an ISO 8601 timestamp with explicit time zone (`Z` denotes UTC).
- How to respond on missing data, bad formats, timeouts, or retried requests.

Two systems can succeed over HTTP and both parse JSON while **still failing semantic interoperability**. For example, if one side treats `totalAmount` as whole currency units and the other as cents, values are off by 100x without any syntax error.

### When an API Contract Changes

Suppose a new version adds:

~~~json
{
  "orderId": "A-102",
  "totalAmount": 150000,
  "currency": "VND",
  "createdAt": "2026-11-16T02:30:00Z",
  "note": "Deliver during business hours"
}
~~~

Adding an **optional** field can preserve backward compatibility **if** the contract and legacy clients allow ignoring unknown fields. A client enforcing strict schema validation may still fail. Therefore, **you cannot inspect JSON alone to declare a change safe**.

Contract-breaking changes include renaming fields, changing data types, altering unit meaning, turning optional fields into required ones, or changing error-response rules. When such changes are needed, teams may need API versioning, transition windows, or data adapters.

## 6. Co-Existence and Shared Resources

A service that runs fine alone can still cause incidents when co-existing with other systems. Examples:

| Situation | Risk | Mitigation |
| --- | --- | --- |
| Two services use the same network port | One service fails to start | Configure ports, check conflicts at deployment |
| Every request opens a DB connection without releasing it | Connection exhaustion affecting other services | Bound pools, close resources, monitor connection counts |
| Background job saturates all CPU | Latency spikes for co-located apps | Resource limits, task scheduling, load testing |
| Multiple processes write the same temp file | Data corruption or overwrites | Use unique files, locking, or an appropriate data store |
| Calling partner systems without timeouts | Worker resources held indefinitely | Timeouts, concurrency limits, bounded retries |

Co-existence therefore spans both **coding practices** (resource management, closing connections, bounding retries) and **operational configuration** (CPU, RAM, ports, accounts, permissions, and isolation policies).

## 7. Frequently Overlooked Environment Changes

| What changes | Example deviation | Required evidence |
| --- | --- | --- |
| JDK version | Compiled on JDK 21 yet deployed on JDK 17 using unsupported APIs | Compile and test on target version; use `--release` properly in Java builds |
| OS and filesystem | Hard-coded paths, case-sensitivity differences, differing permissions | Test read/write tasks on target OS |
| Database | SQL relying on syntax, collation rules, data types, or transaction quirks | Integration tests against target DB version and config |
| Network and infra | DNS, proxies, TLS certificates, timeouts, service startup order | Test connectivity, network faults, and recovery |
| Locale | Parsing dates/months or decimals via machine defaults | Test supported `Locale` and `ZoneId` values |
| External API versions | Renamed fields, new error codes, rate limits | Contract tests and integration tests with supported API versions |
| Operational resources | Production memory, CPU, or connection limits differ | Load tests and measurements under equivalent configs |

**A note on Java:** the JVM's cross-platform nature reduces OS coupling, yet does not automatically resolve file paths, native libraries, configs, encodings, networking, or JDK version differences. Containerizing applications also aids environment reproducibility without eliminating differences in CPU architecture, resource limits, permissions, or external infrastructure.

## 8. Designing Code to Lower Adaptation Cost

Several practices routinely help:

**Separate config from business logic.** Paths, endpoints, timeouts, connection settings, and resource limits need clear configuration homes. Required values should be validated at startup to catch mismatches early. Never place access secrets in source code.

**Push volatile dependencies to clear boundaries.** Pricing logic does not need to know how HTTP calls reach a partner; it should receive data in agreed domain types. When a partner changes its API, edits remain confined to the integration layer.

**Prefer standard APIs and explicit conventions.** Use `Path` for paths, `StandardCharsets` for encodings, and `java.time` for dates and times. Document format, units, time zones, and error-handling rules in data contracts.

**Manage versions and contract changes.** Define supported JDK, library, API, and database versions. Check compatibility before upgrading. Never assume all dependency upgrades are purely internal changes invisible to users.

**Design for testability.** Inject `Clock`, HTTP clients, or config sources into components under test so varying conditions can be simulated without altering real environments.

Not every project needs to support multiple databases or every OS. Adding unused abstraction layers harms understandability and maintainability. **Optimize only for variations backed by product requirements or identified material risks.**

## 9. Evaluating with Verifiable Criteria

A statement like "the app has good compatibility" is too vague. Build a **support matrix** showing environments, contracts, and acceptance conditions. The table below is a **hypothetical example**, not a universal baseline:

| Committed scope | Acceptance criteria | Verification method |
| --- | --- | --- |
| Ubuntu 22.04, JDK 17 | Starts, reads/writes reports, and runs core flows cleanly | Integration tests on target environment |
| Windows 11, JDK 17 | No hard-coded Linux paths | Report export test on Windows |
| Customer API v1 | Legacy clients still read responses after adding `note` field | Consumer contract tests with v1 client |
| Order and payment systems | Aligned currency codes, money units, and error rules | Bidirectional contract tests, transaction tests |
| Co-existing with other services | Stays within allowed CPU/RAM and connection budgets at expected load | Load tests, resource monitoring |

An evaluation workflow should include:

1. **Define supported scope:** which OSes, runtimes, databases, API versions, configs, and load profiles are truly required.
2. **Inventory contracts and assumptions:** data formats, permissions, time zones, ports, timeouts, dependencies.
3. **Test across layers:** unit tests for logic, contract tests for communication, integration tests for target environments, load tests for co-existence.
4. **Test adverse scenarios:** missing env vars, unwritable directories, slow partners or new response fields, resource-constrained servers.
5. **Record results by condition and version pair:** tests passing on JDK 21 do not prove execution on JDK 17; mocks do not fully replace live integration.
6. **Repeat when environments or contracts change:** add CI/CD checks for committed combinations to catch regressions.

Testing every possible combination can be prohibitively costly. Prioritize environments serving live users, committed versions, critical integration boundaries, and high-failure-risk differences.

## 10. Case Study Exercise

A Java invoicing service has these traits:

- Writes files to `/home/dev/invoices`.
- Uses `LocalDate.now()` to set the "invoice closing date" without aligning on a business time zone.
- Sends the `amount` field as string `"1,500"` to the accounting service.
- Performs unlimited retries when the accounting system fails to respond.

**Question 1.** What risks can each trait pose to adaptability, interoperability, or co-existence?

**Question 2.** Propose one code or contract change and one verification method for each risk.

### Answer Hints

| Issue | Improvement direction | Verification |
| --- | --- | --- |
| Path tied to dev machine | Move output directory to config, use `Path` and check write access | Test on deployment env and unwritable-dir case |
| Closing date uses host time zone | Define business time zone, pass `Clock` or `ZoneId` explicitly | Test around midnight transitions across time zones |
| Amount sent as ambiguous string | Define money unit, machine-readable format, and `currency` field | Contract tests with accounting including edge cases |
| Unlimited retries | Enforce timeouts, max retry count, backoff, and concurrency caps | Simulate slow partner, verify call count and resource usage |

## Summary

Compatibility answers **whether software can co-exist and interoperate properly with related systems**. Adaptability answers **whether software can operate across required environments with reasonable change effort**. Both contribute to making code **reliable, understandable, and easy to change**.

Quality along these two dimensions cannot be verified by "it works on my machine." Define **supported scope**, publish **contracts and assumptions**, design **configurable boundaries**, and verify with **tests on appropriate environments and versions**.
