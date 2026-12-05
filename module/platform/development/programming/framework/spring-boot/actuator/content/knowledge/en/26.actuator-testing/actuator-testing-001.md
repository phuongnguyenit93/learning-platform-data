# Unit-testing HealthIndicator and InfoContributor beans

`HealthIndicator` and `InfoContributor` are Spring Boot Actuator extension points, yet their internal logic does not have to be tested by booting the entire application. You can instantiate them directly, control dependencies, and verify outcomes with JUnit.

In the **Testing Actuator** chapter, this lesson focuses on unit-testing two contributor types in isolation: health evaluation policy and published info contents. Examples use Java 17, JUnit Jupiter, and Spring Boot 3.5 APIs. Dependencies are replaced with test data or stubs without connecting to external services.

## 1. Define the exact scope of unit tests

Two primary contracts:

| Subject | Controlled input | Output to verify |
|---|---|---|
| HealthIndicator | Probe results, threshold data, dependency errors | Health status and details |
| InfoContributor | Supplied metadata | Entries added to Info.Builder |

`HealthIndicator` provides `Health` via `health()`. `InfoContributor` adds data to a builder via `contribute(builder)`. Both can be tested with ordinary Java calls; no HTTP server is needed just to verify that a failing probe produces `DOWN`. See [HealthIndicator API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/HealthIndicator.html) and [InfoContributor API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/info/InfoContributor.html).

What these unit tests **do not yet prove**:

- That the object was registered as a Spring bean.
- Whether the endpoint is exposed or mapped at the right path.
- Which callers are allowed to see details.
- Whether aggregate health or a health group includes this contributor.
- How status maps to an HTTP code.
- Whether JSON serializes properly on a real endpoint.
- Whether the dependency client has proper timeouts and protocol handling.

Those questions belong to tests at their corresponding layers. Never use a direct `health()` test to conclude HTTP readiness is right.

## 2. Minimal test dependencies

In a project already using Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The test starter supplies JUnit Jupiter and common testing libraries; use Boot-managed versions. See [Spring Boot: Testing](https://docs.spring.io/spring-boot/3.5/reference/testing/index.html).

Tests in this lesson do not use `@SpringBootTest`, `SpringExtension`, or `ApplicationContext`. Omitting those annotations is intentional: they test objects and data contracts.

Mockito can be used when dependencies are complex. For a single-method interface, a lambda or small fake is usually clear enough without extra mocking machinery.

## 3. Write the contract before writing tests

Suppose the application needs to check an inventory service:

| Scenario | Status | Published details |
|---|---|---|
| Probe returns true | UP | dependency=inventory |
| Probe returns false | DOWN | dependency=inventory, reason=unavailable |
| Probe throws IOException | DOWN | dependency=inventory, reason=probe-io-failure |
| Dependency recovers after error | UP on next check | Does not retain previous failure reason |

This is an example application policy. `DOWN` is not a mandatory choice for every external failure. In real usage, determine which health group includes this contributor; do not put shared external dependencies into liveness indiscriminately.

Do not return raw exception messages in details in this example. URLs containing passwords, tokens, or customer data can appear in error messages. Tests must verify permitted published content rather than checking status alone.

## 4. A HealthIndicator with an explicit dependency

File `InventoryHealthIndicator.java`:

```java
package com.example.operations;

import java.io.IOException;
import java.util.Objects;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;

public final class InventoryHealthIndicator implements HealthIndicator {

    private final InventoryProbe probe;

    public InventoryHealthIndicator(InventoryProbe probe) {
        this.probe = Objects.requireNonNull(probe);
    }

    @Override
    public Health health() {
        try {
            if (probe.available()) {
                return Health.up()
                        .withDetail("dependency", "inventory")
                        .build();
            }
            return Health.down()
                    .withDetail("dependency", "inventory")
                    .withDetail("reason", "unavailable")
                    .build();
        }
        catch (IOException ex) {
            return Health.down()
                    .withDetail("dependency", "inventory")
                    .withDetail("reason", "probe-io-failure")
                    .build();
        }
    }

    @FunctionalInterface
    public interface InventoryProbe {
        boolean available() throws IOException;
    }
}
```

The design separates two responsibilities:

- The probe reads dependency state.
- The indicator maps the result to `Health`.

In unit tests, the probe does not need to be a real HTTP client. In the application, it can adapt a client already configured with timeouts and network policies.

The example catches only `IOException` per the probe contract. Do not assume every `RuntimeException` automatically converts to `DOWN`. `HealthIndicator` is an interface and does not wrap exceptions of an arbitrary implementation by itself.

`Health` exposes status and details directly; there is no need to convert to strings or JSON before asserting. See [Health API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/Health.html).

## 5. Testing normal, failure, and recovery states

File `InventoryHealthIndicatorTest.java`, in the same package under test sources:

```java
package com.example.operations;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.Status;

class InventoryHealthIndicatorTest {

    @Test
    void reportsUpWhenInventoryIsAvailable() {
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(() -> true);

        Health result = indicator.health();

        assertAll(
                () -> assertEquals(Status.UP, result.getStatus()),
                () -> assertEquals(
                        Map.of("dependency", "inventory"),
                        result.getDetails())
        );
    }

    @Test
    void reportsDownWhenInventoryIsUnavailable() {
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(() -> false);

        Health result = indicator.health();

        assertAll(
                () -> assertEquals(Status.DOWN, result.getStatus()),
                () -> assertEquals(
                        Map.of(
                                "dependency", "inventory",
                                "reason", "unavailable"),
                        result.getDetails())
        );
    }

    @Test
    void convertsIoFailureToSanitizedDownDetails() {
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(() -> {
                    throw new IOException(
                            "Cannot reach https://secret.example?token=private");
                });

        Health result = indicator.health();

        assertAll(
                () -> assertEquals(Status.DOWN, result.getStatus()),
                () -> assertEquals(
                        Map.of(
                                "dependency", "inventory",
                                "reason", "probe-io-failure"),
                        result.getDetails())
        );
    }

    @Test
    void reportsRecoveryWithoutRetainingPreviousReason() {
        AtomicBoolean available = new AtomicBoolean(false);
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(available::get);

        Health first = indicator.health();
        available.set(true);
        Health second = indicator.health();

        assertAll(
                () -> assertEquals(Status.DOWN, first.getStatus()),
                () -> assertEquals(Status.UP, second.getStatus()),
                () -> assertEquals(
                        Map.of("dependency", "inventory"),
                        second.getDetails())
        );
    }
}
```

The failure test uses a message containing fake sensitive data. Comparing the entire map against the contract catches accidental inclusion of exceptions or URLs in the result.

The recovery test has distinct value: it catches indicators retaining a shared builder or caching error state improperly, leaving an old reason present after the dependency recovers.

Do not assert map entry order. Do not compare `Health.toString()` because formatting is not the contract this example protects. Direct assertions are supported by [JUnit Assertions](https://docs.junit.org/5.11.0/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html).

### Choosing the right assertion granularity

Comparing the whole details map fits when the published field set is a strict contract. If a contributor is designed to permit extra metadata, assert required entries and forbidden fields instead.

Avoid both extremes:

- Only asserting `result != null`: misses wrong statuses and leaked data.
- Snapshotting full internal log/JSON formatting: breaks tests on unrelated changes.

## 6. When extending AbstractHealthIndicator

`AbstractHealthIndicator` supplies `Health` construction and handles `Exception` from `doHealthCheck` by reporting `DOWN`. Use it only when that policy fits the application. See [AbstractHealthIndicator API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/AbstractHealthIndicator.html).

If your project class extends it:

- Call `health()` in tests to exercise the public behavior.
- Do not call `doHealthCheck` directly and bypass exception handling.
- Do not default to `assertThrows` on dependency errors when the contract expects `DOWN`.
- Inspect generated details, because exception attachment may expose more information than project policy allows.
- Test only the behavior your custom class owns; do not write numerous tests re-testing framework builders.

Conversely, implementing `HealthIndicator` directly as in the example gives the application ownership of error policy. Switching superclasses can change behavior and should be reviewed with these contract tests.

## 7. InfoContributor should test data, not builder calls

`InfoContributor` typically publishes metadata such as application version, commit hash, or build info. Unit tests should use a **real `Info.Builder`**, invoke the contributor, and inspect the resulting `Info`.

Do not mock `Info.Builder` solely to verify `withDetail` was called. A builder call with the right name does not prove the final structure is right, especially with multiple contributors or nested data.

`Info.Builder` constructs `Info` from added details; see [Info.Builder API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/info/Info.Builder.html).

Example contract:

| Field | Rule |
|---|---|
| release.version | Required, non-blank; trim whitespace |
| release.commit | Missing or blank defaults to `unknown` |
| release.builtAt | When present, output ISO string; when absent, omit field |
| Entries from other contributors | Must not be removed by the release contributor |
| Secrets | Must not be included in release content |

This is the exercise's schema, not a built-in mandatory schema from Spring Boot.

## 8. A testable metadata contributor

File `ReleaseInfoContributor.java`:

```java
package com.example.operations;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.boot.actuate.info.Info;
import org.springframework.boot.actuate.info.InfoContributor;

public final class ReleaseInfoContributor implements InfoContributor {

    private final String version;
    private final String commit;
    private final Instant builtAt;

    public ReleaseInfoContributor(
            String version, String commit, Instant builtAt) {
        if (version == null || version.isBlank()) {
            throw new IllegalArgumentException(
                    "Release version must not be blank");
        }
        this.version = version.trim();
        this.commit = (commit == null || commit.isBlank())
                ? "unknown" : commit.trim();
        this.builtAt = builtAt;
    }

    @Override
    public void contribute(Info.Builder builder) {
        Map<String, Object> release = new LinkedHashMap<>();
        release.put("version", version);
        release.put("commit", commit);
        if (builtAt != null) {
            release.put("builtAt", builtAt.toString());
        }
        builder.withDetail("release", release);
    }
}
```

The contributor accepts pre-supplied metadata. It does not invoke Git commands, hit the network, or query the system clock on every `contribute`. Output is thus fully controllable.

Fields are chosen explicitly rather than copying the entire environment or a config object that could hold secrets.

Each `contribute` call creates a fresh map instead of keeping a shared builder across requests. Registering the bean and reading build metadata belong to application wiring, tested at another layer.

## 9. Testing Info content and optional fields

File `ReleaseInfoContributorTest.java`:

```java
package com.example.operations;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.boot.actuate.info.Info;

class ReleaseInfoContributorTest {

    @Test
    void contributesReleaseWithoutRemovingExistingDetails() {
        Instant builtAt = Instant.parse("2026-12-05T02:30:00Z");
        ReleaseInfoContributor contributor =
                new ReleaseInfoContributor(
                        " 1.4.2 ", " abc123 ", builtAt);
        Info.Builder builder = new Info.Builder()
                .withDetail("team", Map.of("name", "platform"));

        contributor.contribute(builder);
        Map<String, Object> details = builder.build().getDetails();

        assertAll(
                () -> assertEquals(
                        Map.of(
                                "version", "1.4.2",
                                "commit", "abc123",
                                "builtAt", "2026-12-05T02:30:00Z"),
                        details.get("release")),
                () -> assertEquals(
                        Map.of("name", "platform"),
                        details.get("team"))
        );
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void usesUnknownForMissingCommit(String commit) {
        ReleaseInfoContributor contributor =
                new ReleaseInfoContributor("1.4.2", commit, null);
        Info.Builder builder = new Info.Builder();

        contributor.contribute(builder);

        assertEquals(
                Map.of(
                        "version", "1.4.2",
                        "commit", "unknown"),
                builder.build().getDetails().get("release"));
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void rejectsMissingVersionAtConstruction(String version) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new ReleaseInfoContributor(
                        version, "abc123", null));
    }

    @Test
    void producesConsistentDetailsForIndependentBuilders() {
        ReleaseInfoContributor contributor =
                new ReleaseInfoContributor(
                        "1.4.2",
                        "abc123",
                        Instant.parse("2026-12-05T02:30:00Z"));
        Info.Builder first = new Info.Builder();
        Info.Builder second = new Info.Builder();

        contributor.contribute(first);
        contributor.contribute(second);

        assertEquals(
                first.build().getDetails(),
                second.build().getDetails());
    }
}
```

The missing-commit test also verifies `builtAt` is omitted when absent, because the expected map does not contain that field.

Parameterized tests distinguish `null`, empty, and whitespace-only strings. These are distinct inputs and should not be tested with only a single case. See [JUnit ParameterizedTest](https://docs.junit.org/5.11.0/api/org.junit.jupiter.params/org/junit/jupiter/params/ParameterizedTest.html).

The test with a pre-existing `team` entry protects the contribution contract: adding `release` preserves independent data. It does not yet test all ordering rules of multiple real contributors on the endpoint.

## 10. InfoContributor error handling requires an explicit policy

`InfoContributor` has no `UP`/`DOWN` status. Missing release metadata does not automatically become a failing `HealthIndicator`.

For critical static data, you can choose to fail fast when `version` is missing. That catches a configuration bug at construction time rather than waiting for a client to hit the endpoint.

If a project contributor calls a provider that can fail, decide explicitly:

- Omit the optional section.
- Publish a safe marker such as `unavailable`.
- Serve a previously valid cached copy along with freshness.
- Or let the error propagate if the contract truly requires it.

Then test that exact policy. Do not catch all exceptions and return an empty map solely to keep the endpoint looking normal; do not turn exception messages into public content.

A unit test should distinguish “metadata absent” from “provider unreadable.” The two cases may warrant different behavior.

## 11. Use fakes or mocks at the right boundary

For a boolean health probe, the lambda in the example suffices. When a dependency returns multiple fields, a small fake makes states clear.

Only use mocks when you need to control or observe a meaningful boundary:

- The client returns a predetermined result.
- The client throws an exception type specified by the contract.
- The health check does not invoke state-mutating operations.
- A call-rate limit policy genuinely needs protection.

Do not verify every internal method call just because a mocking framework allows it. Renaming a helper or extracting a method should not break contract tests.

Nor should you mock `HealthIndicator` itself and assert the mock returns `Health.UP`. Such a test verifies mock configuration, not application logic.

## 12. Keep tests independent of time and environment

Sources of flaky tests:

| Source | How to control |
|---|---|
| `Instant.now` or `LocalDate.now` | Inject `Clock` or pass a fixed timestamp |
| Real `Environment` | Pass explicit configuration |
| Git commands or active build | Supply metadata fixtures |
| Real network services | Fake/mock adapter in unit tests |
| Current working directory | Test-managed fixtures or paths |
| Mutable static state | Construct fresh instances or reset intentionally |
| Order-dependent tests | Each test prepares its own inputs |

If you need to test an HTTP client timeout, that is an adapter contract and typically needs a controlled mock server. A lambda returning immediately in an indicator unit test does not prove network timeouts work.

Do not use `Thread.sleep` to wait for a state you “hope has changed.” Do not use a few-millisecond `assertTimeout` threshold as proof of a dependency SLA. Performance and timeouts need appropriate environments, measurement scopes, and test methods.

## 13. Additional cases driven by real logic

Do not add every case below if the class has no corresponding behavior:

| Logic | Valuable cases |
|---|---|
| Capacity thresholds | Just below, equal to, and just above threshold |
| Health result caching | Before/after TTL via a controlled `Clock` |
| Maintenance state | Mapping `OUT_OF_SERVICE` per specification |
| Dependency errors | Distinguishing timeout, rejection, and invalid payload |
| Optional metadata | Missing, blank, or omitted fields |
| Sensitive data | Permitted fields vs. forbidden fields |
| Repeated calls | Not retaining stale errors or mis-sharing builders |
| Mutable data | Prior results not unintentionally mutated |

Pick tests from business decisions. Do not write tests for every setter/builder line unless they guard behavior that could regress.

If a custom `Status` is needed, test the status code in unit tests and test aggregation, severity order, and HTTP mapping separately in integration tests.

## 14. Connecting to higher-level Actuator tests

After unit tests pass, other layers are needed depending on the goal:

| Question | Appropriate test layer |
|---|---|
| Is true/false/error logic correct? | Object unit test |
| Is the bean registered with the right name? | Appropriately scoped context test |
| Is the contributor in readiness? | Health group/configuration test |
| Does DOWN return the expected HTTP code? | Endpoint integration test |
| Are details hidden from anonymous callers? | Endpoint and security test |
| Does the Info schema serialize properly? | HTTP/JSON test |
| Are real dependency timeouts and protocol right? | Adapter integration test |
| Is deployment artifact behavior right? | Deployment environment verification |

`Health` containing details does not mean every HTTP caller sees details. Conversely, a clean map in a unit test does not prove other contributors are not leaking secrets.

The health endpoint also involves aggregation, groups, access, and exposure. The info endpoint involves contributor lists and publication settings. See [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Do not boot the whole application just to repeat dozens of boolean variants already protected by unit tests. Choose targeted integration tests capable of catching real wiring and configuration bugs.

## 15. Running and reading results

Place test classes in test sources under the same package as the example code. Each public class needs a matching Java file.

In a Maven project with wrapper on Windows, you can run:

```powershell
.\mvnw.cmd "-Dtest=InventoryHealthIndicatorTest,ReleaseInfoContributorTest" test
```

This command is a guide for a project containing the example code, not evidence that the code was executed in the lesson environment.

When a test fails:

1. Read expected vs. actual status or map.
2. Check whether the fake input matches the scenario.
3. Determine whether the contract changed or the implementation has a bug.
4. Do not relax assertions to accept any status or map just to make the suite pass.
5. If published schema changes intentionally, review affected clients and access permissions.

Resolve import or dependency issues according to project version; do not slap `@SpringBootTest` onto unit tests as a fix-all.

## 16. Hands-on exercise

1. Create both example classes and their unit tests.
2. Change the probe returning `false` to `true` and observe which test catches the difference.
3. Intentionally add an exception message to details and verify the error test catches out-of-contract content.
4. Intentionally keep a shared health builder across calls and evaluate the recovery test.
5. Change `builtAt` to `null` and verify the field is omitted.
6. Test `version` metadata with `null`, empty, and whitespace-only values.
7. Add a `team` entry before `contribute` and verify it survives.
8. Write a short list of what unit tests cannot yet conclude about the live endpoint.

Be able to explain:

- Why is no `ApplicationContext` needed for these tests?
- Why must details be checked in addition to status?
- Why does a direct `HealthIndicator` not automatically have `AbstractHealthIndicator`'s error handling?
- Why is a real `Info.Builder` better than mocking builder calls in the example?
- Why is missing metadata different from a failing provider?
- Why does a `DOWN` unit test not prove HTTP readiness returns 503?
- Which cases should move to adapter or endpoint integration tests?

Isolated testing keeps health policies and info schemas clear and easy to diagnose on change. Combining it with targeted wiring and HTTP tests produces stronger evidence for Actuator behavior in production.