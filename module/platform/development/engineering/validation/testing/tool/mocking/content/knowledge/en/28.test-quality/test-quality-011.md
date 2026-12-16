# Evaluate Gaps That Mocks Can Hide Using Complementary Testing

## 1. When All Unit Tests Are Green Yet Production Still Breaks

An order total service needs to fetch tax rates from an external provider. A unit test configures:

~~~java
when(taxRates.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

TaxBill bill = service.calculate(
        "VN", new BigDecimal("100.00"));

assertEquals(
        new BigDecimal("110.00"),
        bill.total());
~~~

This test has value: it proves **the service's calculation logic**, when the collaborator returns rate `0.10`, yields `110.00`. However, production can still fail because:

- The adapter calls the wrong URL or HTTP method.
- The provider sends JSON `{"tax_rate":"0.10"}`, while the adapter expects field `rate`.
- The provider returns tax rates in a different format than assumed.
- HTTP `503`, timeouts, `429`, or error bodies are not handled properly.
- Authentication or `Accept` headers are wrong.
- Base URL configuration differs between test and production.
- In-memory calculations succeed, yet state fails to commit to the database.
- Two concurrent requests pass a duplicate check and trigger two external effects.

**Mocks make unit tests deterministic and fast, yet they replace real dependency behavior with what the test author believes is true.** If that assumption is wrong, mocks still return "clean" responses and tests still pass.

This lesson belongs to the **Test Quality** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module. The module scope covers practicing test doubles and Mockito to isolate dependencies in Java unit tests, from stubbing and argument matchers to `verify` and `ArgumentCaptor`; distinguishing mock, stub, fake, and spy; and verifying interactions just enough so tests do not break during refactoring. The direct topic here is **evaluating gaps that mocks can hide using complementary testing**.

By the end of this lesson, you can:

1. State accurately **what a mock-based unit test proves and what it does not prove**.
2. Map risks across service, adapter, protocol, database, concurrency, and configuration boundaries.
3. Choose **unit, adapter/contract, integration, component, or end-to-end tests** for each gap.
4. Write Mockito tests verifying business logic without booting external infrastructure.
5. Add tests with a **real HTTP client and loopback server** to catch URL, header, HTTP status, and JSON format bugs.
6. Recognize that even a mock HTTP server is a **model** needing alignment with the real provider contract.
7. Design tests for databases, transactions, idempotency, timeouts, retries, and concurrency without treating `verify(mock)` as proof the real system works.
8. Use risk-based testing, mutation testing, and invariant checks to find uncovered areas.
9. Avoid replacing all mocks with slow E2E tests, while also avoiding an all-mock suite that creates false safety.

## 2. Where Are the Limits of Evidence from a `verify` Call?

Consider:

~~~java
verify(payments).charge(
        eq("ORD-7"),
        eq(new BigDecimal("100.00")));
~~~

It proves the **Mockito mock** received a matching call. It does not prove:

- The HTTP client serialized the request properly.
- The payment server actually received the request.
- Payment executed exactly once externally.
- The database transaction committed.
- Other consumers received an event.
- Network timeouts/cancellations are handled properly.
- Production API keys and base URLs are valid.

Similarly:

~~~java
verify(repository).save(expected);
~~~

only proves the mock's `save` method was called with a matching argument. It does **not** prove ORM mapping, unique constraints, isolation levels, or durable writes.

This is not a flaw making Mockito "unusable." It is **the intended scope of a unit test**. Mistakes happen when teams **extrapolate beyond the evidence** a unit test actually provides.

### 2.1. Accurate Claims vs. Overstated Claims

| Test Result | Accurate Conclusion | Overstated Conclusion |
| --- | --- | --- |
| `when(rates.rateFor("VN")).thenReturn(0.10)` + assert total | Service computes right total if port returns rate 0.10 | Real provider always returns 0.10 in that exact type |
| `verify(gateway).charge(...)` | Service requested charging the payment gateway | Real transaction succeeded |
| `verify(repo).save(receipt)` | Service issued a save command | Database definitely committed |
| `verify(publisher).publish(event)` | Service called publish on the port | Event reached broker and consumers |
| Stub exception + assert fallback | Service handles the simulated error path | Real HTTP timeouts and retries are verified |
| Fake `HashMap` returns saved data | Sequential save/find logic works with the fake | SQL transactions and concurrent updates are right |

### 2.2. "Green Tests" Is Not a Blanket Property of the Whole System

A test answers **one designed question** in a controlled environment. Suite quality comes from complementary layers of evidence, not merely "how many mocks were verified."

When teams watch only test count or line coverage, they can overlook gaps **between components that each test replaced with mocks**.

## 3. Distinguishing Isolation and Fidelity

**Isolation:** tests replace dependencies with doubles to control data and remove unwanted I/O.

**Fidelity:** the test environment faithfully reflects part of the production system's behavior.

The two often involve trade-offs:

| Test Type | Isolation | External System Fidelity | Typical Speed | Primary Question |
| --- | --- | --- | --- | --- |
| Unit with Mockito | High | Low for mocked parts | Fast | Does the SUT decide rightly given simulated responses/exceptions? |
| Unit with handwritten stub/fake | High | Moderate for modeled fake rules | Fast | Are simple state and SUT invariants right? |
| Adapter test with local HTTP server | Moderate | Higher for HTTP/JSON via real adapter | Usually fast | Does client build requests and read responses per simulated contract? |
| DB integration test on target engine | Lower | Higher for SQL/transactions | Slower than unit | Do schema, mapping, and constraints work for real? |
| Provider sandbox/contract | Environment-dependent | Higher for provider protocol | Variable | Do consumer assumptions match provider? |
| E2E through deployed app | Low | Covers multiple components together | Slow, environment-fragile | Do critical flows integrate across systems? |

Do not treat this table as a ranking. A good suite uses **multiple test layers with distinct goals**; not every input needs to pass through the entire stack.

### 3.1. Stating Assumptions Clearly Is Part of Test Quality

Uninformative statement:

> Tax service unit tests exist, so we are done.

More accurate statement:

> Unit tests cover total math and invalid rate handling via mocked `TaxRatePort`. Still missing HTTP adapter tests for URL, headers, JSON, and status codes; rate contract still needs alignment with the real provider.

A sentence clarifying **what is proven and what is not** guides complementary testing far better than adding pointless `verify` calls.

## 4. Mental Model: Replaced Boundaries Are Where to Look

In a real system:

~~~mermaid
flowchart LR
    UI["Caller"] --> S["TaxBillService"]
    S --> PORT["TaxRatePort"]
    PORT --> AD["HttpTaxRateAdapter"]
    AD --> HTTP["HTTP client"]
    HTTP --> P["Tax provider API"]
    S --> STORE["OrderRepository"]
    STORE --> DB["Database"]
~~~

A unit test mocking `TaxRatePort` cuts off:

~~~mermaid
flowchart LR
    T["JUnit"] --> S["Real TaxBillService"]
    S --> M["Mockito TaxRatePort"]
    M --> R["Rate 0.10 / exception defined by test"]
~~~

Therefore bugs **to the right of the port** (HTTP path, auth, provider JSON, timeouts, mapping) cannot be caught by this test. The test never executes adapter code.

### 4.1. Locate Every Double's Cut Point

Whenever you see:

~~~java
@Mock TaxRatePort rates;
@Mock OrderRepository orders;
@Mock EventPublisher events;
~~~

ask three questions:

1. **What real code does this double replace?** Only an interface, or adapter + network + persistence?
2. **Which contract is assumed true?** Shape, status, nullability, ordering, transactions, retries, timeouts?
3. **What evidence verifies the cut-off side?** Adapter test, DB integration, contract test, provider sandbox, or E2E?

Clarifying these three questions makes mocks purposeful rather than accidental blind spots.

## 5. Risk Map: What Can Mocks Hide?

| Boundary | Bugs Mocks Easily Miss | Appropriate Complementary Test |
| --- | --- | --- |
| HTTP route & verb | Wrong `/rates/VN`, POST vs. GET | Adapter test with loopback HTTP server |
| Headers/auth | Missing `Authorization`, `Accept`, content type | Adapter test + provider contract/sandbox if available |
| JSON schema | Wrong field names, types, nulls, new fields | Adapter/consumer-driven contract test |
| HTTP status | Mishandling `400`, `401`, `429`, `500`, or empty body | Status-based adapter tests |
| Timeout/retry | Hanging indefinitely, wrong retry policy, duplicate side effects | Controlled clock/scheduler, fake server, integration |
| DB/ORM | Wrong column, null constraints, queries, IDs, optimistic locks | Integration against matching DB engine |
| Transactions | `save` called yet rollback/commit misbehaves | Transaction integration test |
| Broker/outbox | `publish` called yet event never arrives or payload wrong | Broker/adapter integration, outbox test |
| Concurrency | Lost updates, double charges, race conditions | Concurrency test + unique constraint/idempotency test |
| Configuration | Wrong URL, secret injection, profiles, TLS | Smoke/config test in representative environment |
| Time/currency | Time zones/DST, decimal scale, rounding | Unit with `Clock`; boundary/property tests; integration as needed |
| Cache/state | Simple fake `Map`, stale data, different TTL semantics | Component/integration test with real cache |
| Security boundary | Different tenant ID, missing auth, trusting external input | Policy unit tests + layered security integration |

Not every project carries every risk. Build your list from **the dependencies actually being mocked** and prioritize by impact.

### 5.1. Focus on Failure Modes, Not "Tool Completeness"

Wrong goal: "We must have Mockito, Testcontainers, Pact, Selenium, and JMeter."

Right goal: "When the provider returns `429`, how do the adapter and service behave? Could it return wrong results or retry a charge causing duplicates? Do current tests exercise that scenario?"

Choose test types and libraries after describing failure modes.

## 6. Risk-Based Gap Ranking

A simple scoring approach:

- **Impact (I):** if the bug hits production, severity from 1 to 5.
- **Likelihood (L):** probability based on complexity and defect history, from 1 to 5.
- **Detection gap (D):** lack of existing test evidence, from 1 to 5.

Reference score:

\[
R = I \times L \times D
\]

This is a **qualitative internal prioritization scale**, not a literal probability or mandatory ISO standard. Teams must define what each level means before applying it.

Illustrative example:

| Gap | I | L | D | R | Complementary Focus |
| --- | ---: | ---: | ---: | ---: | --- |
| Provider JSON renames field `rate` | 4 | 4 | 5 | 80 | Adapter + provider contract |
| Rounding bug at half-cent boundaries | 4 | 3 | 2 | 24 | Unit boundary/property |
| Wrong auth header | 5 | 3 | 4 | 60 | Adapter + sandbox smoke |
| Duplicate order saved on concurrent identical IDs | 5 | 4 | 5 | 100 | DB unique/idempotency + concurrency |
| Pure formatter displays wrong spacing | 1 | 2 | 2 | 4 | Small unit test |

You do not need E2E tests for everything. Prioritize gaps with **high impact, high likelihood, and zero existing protection**.

### 6.1. Rule for Deciding "Enough" for a Gap

A risk has acceptable evidence when:

1. There is a **clear contract** (e.g. `GET /api/rates/VN` returns JSON with decimal string `rate`).
2. There is a **test at the layer capable of verifying the contract**.
3. Assertions catch concrete errors (not just "does not throw").
4. It is reproducible in a stable test environment.
5. Someone owns updating tests when the external contract changes.

If evidence is missing, record **residual risk**, rather than claiming "covered" via mocks alone.

## 7. Running Problem: Tax Calculation from an HTTP Port

We use a Java 17 example with `TaxBillService` (real SUT) and `TaxRatePort` (tax-rate lookup port).

Illustrative rules:

1. `country` must be exactly two uppercase Latin letters such as `VN`, `US` (demo only, not replacing full ISO country validation).
2. `subtotal` must be non-null and non-negative, allowing at most two decimal places.
3. `TaxRatePort.rateFor(country)` returns a `BigDecimal` between `0` and `1`, e.g. `0.10` means 10%.
4. Tax equals `subtotal × rate` rounded to two decimal places using `RoundingMode.HALF_UP`.
5. Total = scale-2 normalized subtotal + tax.
6. If rate is null or out of range, the service throws `IllegalStateException`.
7. Provider errors from the adapter propagate up; the service does not silently turn errors into 0 tax.

**This is the example's policy**, not claiming all real-world taxes work this way. Real applications must define country/region rules, exemptions, currencies, and rounding per business specifications.

### 7.1. Two Test Layers to Combine

**Layer A — Unit tests for `TaxBillService`**

Uses mocked `TaxRatePort`: fast, deterministic, covering validation, rounding, abnormal rates, and error propagation.

**Layer B — Adapter tests for `HttpTaxRateAdapter`**

Uses **real `HttpClient`** and JDK **loopback `HttpServer`** as a controllable endpoint: checking URL, HTTP GET, headers, response status, JSON fields, data types, and timeouts/errors.

Layer B does not replace connecting to the real provider; it proves **the real adapter handles the contract simulated by the test server**. That contract must still be checked against provider documentation/evidence.

## 8. Java 17 Code: Real SUT and Small Port

Create `src/main/java/com/example/tax/TaxBillService.java`:

~~~java
package com.example.tax;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

public final class TaxBillService {
    private final TaxRatePort rates;

    public TaxBillService(TaxRatePort rates) {
        this.rates = Objects.requireNonNull(rates);
    }

    public TaxBill calculate(
            String country,
            BigDecimal subtotal) {

        if (country == null
                || !country.matches("[A-Z]{2}")
                || subtotal == null
                || subtotal.signum() < 0) {
            throw new IllegalArgumentException(
                    "Invalid tax bill request");
        }

        final BigDecimal money;
        try {
            // Do not silently round the supplied subtotal.
            money = subtotal.setScale(
                    2, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException invalidPrecision) {
            throw new IllegalArgumentException(
                    "Subtotal has more than 2 decimal places",
                    invalidPrecision);
        }

        BigDecimal rate = rates.rateFor(country);

        if (rate == null
                || rate.signum() < 0
                || rate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalStateException(
                    "Invalid provider tax rate");
        }

        BigDecimal tax = money.multiply(rate)
                .setScale(2, RoundingMode.HALF_UP);

        return new TaxBill(
                country,
                money,
                tax,
                money.add(tax));
    }
}

interface TaxRatePort {
    BigDecimal rateFor(String country);
}

record TaxBill(
        String country,
        BigDecimal subtotal,
        BigDecimal tax,
        BigDecimal total) {}
~~~

One public class and package-private top-level types in the same file compile in Java 17. In production, you can split files per package and add domain validation.

### 8.1. What Is Tested at the Service Layer?

- Rejecting invalid country/subtotal before calling dependencies.
- Avoiding `double` for monetary math.
- Checking null, negative, or >100% rates.
- Rounding tax at one deliberate point.
- Not swallowing dependency errors.

That is **pure logic and orchestration** where Mockito unit tests shine.

### 8.2. What Is NOT Tested at the Service Layer?

- Whether the HTTP adapter sends `GET` to the right route.
- Whether the real provider returns `{"rate":"0.10"}`.
- Whether networking reads bodies, closes streams, and handles timeouts.
- Whether URI, TLS, and header config are accurate.

Because those parts **never run** when `TaxRatePort` is a Mockito mock.

### 8.3. Note on `BigDecimal` and Monetary Data

`BigDecimal("10.05") × BigDecimal("0.10")` produces `1.0050`; with `HALF_UP` to two decimals, that yields `1.01`. A test using only round `100.00` would miss rounding bugs. Unit tests therefore need **boundary values**, not only happy paths.

Never convert results to `double` for approximate assertions when the domain uses exact decimals. Also remember `BigDecimal.equals` checks scale: `0.1` and `0.10` represent the same number yet are unequal under `equals`.

## 9. Gradle Configuration for Both Test Layers

Example uses Java 17, JUnit Jupiter, Mockito 5, and Jackson to parse JSON in the real adapter. `build.gradle` in Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.18.2'

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

These versions are **merely pinned illustrative versions**, not claims of latest releases or universal suitability. Real projects should verify dependency management, security policies, and compatibility.

`com.sun.net.httpserver.HttpServer` is provided by the JDK's `jdk.httpserver` module, not a Spring Boot API or production server. It suffices for creating a tiny loopback endpoint in a JDK 17 test where that module is present. When running on a custom JPMS module path, tests may need `requires jdk.httpserver`. If running on a stripped-down JDK lacking that module, use a project-supported HTTP mock server library.

Project layout:

~~~text
src/
├── main/java/com/example/tax/
│   ├── TaxBillService.java
│   └── HttpTaxRateAdapter.java
└── test/java/com/example/tax/
    ├── TaxBillServiceTest.java
    └── HttpTaxRateAdapterTest.java
~~~

Run the two layers separately once created:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.tax.TaxBillServiceTest"
.\gradlew.bat test --tests "com.example.tax.HttpTaxRateAdapterTest"
~~~

~~~bash
# macOS/Linux
./gradlew test --tests 'com.example.tax.TaxBillServiceTest'
./gradlew test --tests 'com.example.tax.HttpTaxRateAdapterTest'
~~~

The unit tests open no sockets. The adapter tests open **a random port strictly on loopback `127.0.0.1`** and shut down the server after every test; they send zero requests to real providers or the Internet.

## 10. Unit Test Suite: Protecting Logic Even with Mocked Rates

Create `src/test/java/com/example/tax/TaxBillServiceTest.java`:

~~~java
package com.example.tax;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TaxBillServiceTest {
    @Mock
    TaxRatePort rates;

    private TaxBillService service;

    @BeforeEach
    void setUp() {
        service = new TaxBillService(rates);
    }

    @Test
    void calculatesTaxWithKnownRate() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("0.10"));

        TaxBill bill = service.calculate(
                "VN", new BigDecimal("100.00"));

        assertEquals(
                new TaxBill(
                        "VN",
                        new BigDecimal("100.00"),
                        new BigDecimal("10.00"),
                        new BigDecimal("110.00")),
                bill);

        verify(rates).rateFor("VN");
    }

    @Test
    void roundsHalfUpAtCentBoundary() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("0.10"));

        TaxBill bill = service.calculate(
                "VN", new BigDecimal("10.05"));

        assertEquals(
                new BigDecimal("1.01"),
                bill.tax());

        assertEquals(
                new BigDecimal("11.06"),
                bill.total());
    }

    @Test
    void rejectsInvalidInputWithoutConsultingProvider() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        "vn", new BigDecimal("10.00")));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("-1.00")));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("1.001")));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.calculate(
                        null, new BigDecimal("10.00")));

        verifyNoInteractions(rates);
    }

    @Test
    void rejectsMissingRate() {
        when(rates.rateFor("VN"))
                .thenReturn(null);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));

        assertEquals(
                "Invalid provider tax rate",
                error.getMessage());

        verify(rates).rateFor("VN");
    }

    @Test
    void rejectsNegativeRate() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("-0.01"));

        assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));
    }

    @Test
    void rejectsRateAboveOne() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("1.01"));

        assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));
    }

    @Test
    void preservesProviderFailure() {
        RuntimeException failure =
                new IllegalStateException(
                        "Tax provider unavailable");

        when(rates.rateFor("VN"))
                .thenThrow(failure);

        RuntimeException observed = assertThrows(
                RuntimeException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));

        assertSame(failure, observed);
    }

    @Test
    void zeroSubtotalIsAllowed() {
        when(rates.rateFor("VN"))
                .thenReturn(new BigDecimal("0.10"));

        TaxBill bill = service.calculate(
                "VN", BigDecimal.ZERO);

        assertEquals(
                new BigDecimal("0.00"),
                bill.tax());

        assertEquals(
                new BigDecimal("0.00"),
                bill.total());
    }
}
~~~

This suite has **eight unit tests** with real `TaxBillService` and a Mockito mock `TaxRatePort`. Tests need no network, no server, and do not depend on HTTP statuses.

### 10.1. Bugs This Unit Suite Catches Well

| Fault Introduced into SUT | Relevant Test |
| --- | --- |
| Skip country validation | `rejectsInvalidInputWithoutConsultingProvider` |
| Use `RoundingMode.DOWN` instead of `HALF_UP` | `roundsHalfUpAtCentBoundary` |
| Omit null rate check | `rejectsMissingRate` |
| Accept negative tax rate | `rejectsNegativeRate` |
| Accept rate over 100% | `rejectsRateAboveOne` |
| Silently turn provider failure into zero tax | `preservesProviderFailure` |
| Call provider on invalid input | `verifyNoInteractions(rates)` |
| Miscalculate tax total | `calculatesTaxWithKnownRate` |

### 10.2. Why Not `verifyNoMoreInteractions` in Every Test?

Each test asserts outcomes/exceptions, and some verify mandatory boundaries with `verify`. There is no need to lock every implementation detail just to look "strict." If the service changes logging or caching while keeping the contract right, the suite should not break needlessly.

### 10.3. Unused Stubbing Is Not How to Increase Coverage

`rejectsInvalidInputWithoutConsultingProvider` needs no `when`. Placing shared stubs in `@BeforeEach` triggers `UnnecessaryStubbingException` under Mockito strict stubbing. Keeping fixtures minimal avoids relying on meaningless mock responses.

### 10.4. Bugs This Unit Suite CANNOT Catch

Try intentionally breaking the production adapter, e.g. changing `"/rates/VN"` to `"/rate/VN"` or JSON field `"rate"` to `"tax_rate"`. **All eight unit tests still pass** because adapter code never runs.

That is the exact gap needing complementary tests, not a sign unit tests were useless.

## 11. Real HTTP Adapter Code Showing What Mocks Hide

Create `src/main/java/com/example/tax/HttpTaxRateAdapter.java`:

~~~java
package com.example.tax;

import java.io.IOException;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;
import java.util.Objects;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class HttpTaxRateAdapter implements TaxRatePort {
    private final URI baseUri;
    private final HttpClient client;
    private final ObjectMapper mapper;

    public HttpTaxRateAdapter(
            URI baseUri,
            HttpClient client,
            ObjectMapper mapper) {

        this.baseUri = Objects.requireNonNull(baseUri);
        this.client = Objects.requireNonNull(client);
        this.mapper = Objects.requireNonNull(mapper);

        String scheme = baseUri.getScheme();

        if (baseUri.getHost() == null
                || !("http".equalsIgnoreCase(scheme)
                || "https".equalsIgnoreCase(scheme))
                || !baseUri.toString().endsWith("/")) {
            throw new IllegalArgumentException(
                    "Base URI must be absolute HTTP(S) with trailing slash");
        }
    }

    @Override
    public BigDecimal rateFor(String country) {
        if (country == null
                || !country.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException(
                    "Invalid country code");
        }

        URI endpoint =
                baseUri.resolve("rates/" + country);

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response =
                    client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString(
                                    StandardCharsets.UTF_8));

            if (response.statusCode() != 200) {
                throw new RateLookupException(
                        "Upstream HTTP " + response.statusCode());
            }

            String contentType = response.headers()
                    .firstValue("Content-Type")
                    .orElse("");

            if (!contentType.toLowerCase(Locale.ROOT)
                    .startsWith("application/json")) {
                throw new RateLookupException(
                        "Unexpected content type");
            }

            JsonNode document = mapper.readTree(
                    response.body());

            if (document == null
                    || !document.isObject()
                    || !document.has("rate")
                    || !document.get("rate").isTextual()) {
                throw new RateLookupException(
                        "Missing textual rate");
            }

            try {
                return new BigDecimal(
                        document.get("rate").asText());
            } catch (NumberFormatException invalidDecimal) {
                throw new RateLookupException(
                        "Invalid decimal rate",
                        invalidDecimal);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new RateLookupException(
                    "Interrupted while calling provider",
                    interrupted);
        } catch (IOException transportOrJsonError) {
            throw new RateLookupException(
                    "Transport or JSON parsing failure",
                    transportOrJsonError);
        }
    }
}

final class RateLookupException extends RuntimeException {
    RateLookupException(String message) {
        super(message);
    }

    RateLookupException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This is **real** adapter code using JDK `HttpClient` and Jackson `ObjectMapper`, not a Mockito mock. It constructs the HTTP request, validates status/Content-Type, and parses JSON per the chosen contract:

~~~json
{"rate":"0.10"}
~~~

This simulated contract intentionally uses a **decimal string** to avoid numeric representation ambiguity. If the real provider returns a JSON number instead of a string, the adapter rejects it — which is why contracts must be checked against the provider rather than guessed.

### 11.1. Assumptions Worth Putting into Tests

1. Base URI has a trailing `/`; `resolve("rates/VN")` produces the right route.
2. Scheme is HTTP(S), not a relative URI or local file.
3. `GET`, not `POST`.
4. `Accept: application/json` header.
5. Success status is strictly `200` per the simulated contract.
6. Body is a JSON object with string field `rate`.
7. `rate` parses into `BigDecimal`.
8. Invalid JSON or transport failures become `RateLookupException`.
9. `InterruptedException` restores the interrupt flag.
10. Adapter does not turn HTTP errors into `BigDecimal.ZERO`.

If one assumption is wrong for the real provider, all unit tests using `when(rateFor(...))` can still pass. Adapter tests catch discrepancies in the **adapter implementation**, while provider contracts/sandboxes verify **external assumptions**.

### 11.2. Why Set a Request Timeout?

~~~java
.timeout(Duration.ofSeconds(2))
~~~

is a **per-HTTP-request deadline**, not a retry policy. Tests do not prove exact timeout timing under every OS scheduler, and this example performs no automatic retries. If the product requires retries, specify which errors are retryable, backoff, total deadline, and idempotency.

### 11.3. Never Log Raw Response Bodies or Credentials in Exceptions

Adapter error messages log only error category and HTTP status, never raw bodies. Provider responses can contain sensitive data, internal details, or tokens. For real HTTP errors, logging/observability systems must enforce redaction policies.

## 12. Adapter Integration Tests with a Loopback HTTP Server

Create `src/test/java/com/example/tax/HttpTaxRateAdapterTest.java`:

~~~java
package com.example.tax;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.OutputStream;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class HttpTaxRateAdapterTest {
    private HttpServer server;
    private HttpTaxRateAdapter adapter;

    private final AtomicInteger replyStatus =
            new AtomicInteger(200);

    private final AtomicReference<String> replyBody =
            new AtomicReference<>("{\"rate\":\"0.10\"}");

    private final AtomicReference<String> replyContentType =
            new AtomicReference<>("application/json");

    private final AtomicReference<String> observedPath =
            new AtomicReference<>();

    private final AtomicReference<String> observedMethod =
            new AtomicReference<>();

    private final AtomicReference<String> observedAccept =
            new AtomicReference<>();

    @BeforeEach
    void startLocalServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/api/rates/", exchange -> {
            observedPath.set(
                    exchange.getRequestURI().getRawPath());
            observedMethod.set(exchange.getRequestMethod());
            observedAccept.set(
                    exchange.getRequestHeaders()
                            .getFirst("Accept"));

            byte[] bytes = replyBody.get()
                    .getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", replyContentType.get());

            exchange.sendResponseHeaders(
                    replyStatus.get(), bytes.length);

            try (OutputStream output =
                         exchange.getResponseBody()) {
                output.write(bytes);
            }
        });

        server.start();

        URI base = URI.create(
                "http://127.0.0.1:"
                        + server.getAddress().getPort()
                        + "/api/");

        adapter = new HttpTaxRateAdapter(
                base,
                HttpClient.newHttpClient(),
                new ObjectMapper());
    }

    @AfterEach
    void stopLocalServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    @Test
    void constructsRealGetRequestAndParsesRate()
            throws Exception {

        BigDecimal rate = adapter.rateFor("VN");

        assertEquals(
                new BigDecimal("0.10"),
                rate);

        assertEquals("GET", observedMethod.get());
        assertEquals(
                "/api/rates/VN", observedPath.get());

        assertEquals(
                "application/json", observedAccept.get());
    }

    @Test
    void serviceCanUseRealAdapterWithLocalProvider() {
        TaxBillService service =
                new TaxBillService(adapter);

        TaxBill bill = service.calculate(
                "VN", new BigDecimal("100.00"));

        assertEquals(
                new BigDecimal("110.00"),
                bill.total());

        assertEquals(
                "/api/rates/VN", observedPath.get());
    }

    @Test
    void nonSuccessHttpStatusIsNotTreatedAsZeroTax() {
        replyStatus.set(503);
        replyBody.set("{\"error\":\"unavailable\"}");

        RateLookupException error = assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));

        assertTrue(error.getMessage().contains("503"));
    }

    @Test
    void missingJsonFieldIsRejected() {
        replyBody.set("{\"tax_rate\":\"0.10\"}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void jsonNumberIsRejectedByTextualRateContract() {
        replyBody.set("{\"rate\":0.10}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void invalidDecimalStringIsRejected() {
        replyBody.set("{\"rate\":\"oops\"}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void invalidJsonIsRejected() {
        replyBody.set("{not-valid-json}");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void wrongContentTypeIsRejected() {
        replyContentType.set("text/plain");

        assertThrows(
                RateLookupException.class,
                () -> adapter.rateFor("VN"));
    }

    @Test
    void serviceStillRejectsOutOfRangeProviderValue() {
        replyBody.set("{\"rate\":\"1.40\"}");

        TaxBillService service =
                new TaxBillService(adapter);

        assertThrows(
                IllegalStateException.class,
                () -> service.calculate(
                        "VN", new BigDecimal("100.00")));
    }
}
~~~

This suite has **nine scenarios**, running the **real adapter** against a loopback server on an OS-assigned port `0`. Tests need no Internet and never touch production providers.

### 12.1. Why Use Port `0`?

~~~java
new InetSocketAddress("127.0.0.1", 0)
~~~

asks the OS to assign an ephemeral free port, reducing collisions between test runs. Avoid hardcoding `8080` since CI or developer machines may already bind that port.

The server binds only to loopback, never exposing a public port. `@AfterEach` stops the server after each test, preventing resource leaks.

### 12.2. Why Use `AtomicReference` in the Server Fixture?

The HTTP server handles requests on threads managed by the JDK server. `AtomicReference` and `AtomicInteger` let tests set responses and inspect observed request details with cross-thread visibility. Each test instance gets fresh fixtures under JUnit Jupiter defaults.

**`AtomicReference` does not mean tests control arbitrary thread schedules.** Complex race scenarios need latches/futures or controllable executors, not atomic fields alone.

### 12.3. Record the Real Request, Do Not Guess What the Adapter Sent

In the handler:

~~~java
observedPath.set(
        exchange.getRequestURI().getRawPath());

observedMethod.set(exchange.getRequestMethod());

observedAccept.set(
        exchange.getRequestHeaders().getFirst("Accept"));
~~~

After `adapter.rateFor("VN")` completes, the test asserts `GET`, route, and headers. If a developer changes the adapter to `GET /api/rate/VN`, the server lacks a matching context and the test fails.

This is a layer of evidence **absent in unit tests that mock `TaxRatePort`**.

### 12.4. Even the Adapter Test Suite Still Has a Blind Spot

The test server returns `{"rate":"0.10"}` chosen by **the development team itself**. If the real provider returns `{"tax_rate":0.10}`, the adapter suite still passes because both test sides share the wrong assumption.

Therefore:

- **Local adapter tests** prove client code obeys **the protocol model written in the test**.
- **Provider contract/sandbox tests** confirm that model **matches the real provider**.
- **Production observability** reveals actual responses, latency, and operational errors in live traffic.

Never call a local HTTP mock server proof of "successful integration with the real provider."

## 13. Contract Tests: Verifying Your Mock's Own Assumptions

A consumer (your application) and a provider (external service) can hold two conflicting views of a protocol while both sides' unit tests stay green.

For example, the consumer assumes:

~~~json
{
  "rate": "0.10"
}
~~~

Yet the real provider defines:

~~~json
{
  "taxRate": 0.10,
  "country": "VN"
}
~~~

If the test server in section 12 was authored by the consumer team under the wrong assumption, **adapter tests still pass**. What is missing is not another `verify`, but **contract validation against an authoritative source**.

Authoritative evidence sources include:

- OpenAPI/JSON Schema maintained and versioned by the provider.
- Consumer-driven contracts executed and verified by the provider.
- Controlled sandbox/provider test environments with proper access.
- Canonical sample responses owned by the provider.
- Scheduled integration smoke tests with managed data and secrets, forbidden from causing unintended real transactions.

### 13.1. What Do Consumer-Driven Contracts Check?

The consumer specifies an actual interaction it relies on:

~~~text
GET /api/rates/VN
Accept: application/json

Expected provider response:
HTTP 200
Content-Type: application/json
Body: {"rate":"0.10"}
~~~

The provider runs/verifies this contract against its own implementation. If the provider renames `rate` to `taxRate` without backward compatibility, contract verification flags the discrepancy **before production consumers hit it**, provided release pipelines run the checks.

**Note:** a contract generated solely by the consumer and sitting on the consumer's machine does not prove the provider accepts it. The crucial step is **provider-side verification or evidence from a real endpoint**.

### 13.2. Never Assume a JSON Field Name Is the Contract

In our example, string field `rate` is an illustrative choice. Before using it in a real project, verify documented specifications for:

- HTTP path and method.
- Field names, types, nullability, and tolerance for extra fields.
- Units: does `0.10` mean 10%, or does `10` mean 10%?
- Does tax rate depend on country, region, or product code?
- Versioning and backward compatibility.
- Committed status codes and error body shapes.
- Authentication, rate limiting, retries, and timeouts.
- Decimal precision and range bounds.

Mocks are strongest when built from **evidenced contracts**, not wishful guesses about what the provider returns.

### 13.3. When Contract Verification Cannot Run in Internal CI

If an external provider does not support automated contract verification:

1. Maintain local adapter tests to prevent client implementation regressions.
2. Use sandboxes with scoped credentials and safe data when available.
3. Track versions/provenance of provider sample responses.
4. Run dedicated smoke checks separately, rather than hitting external endpoints from every unit test.
5. Document residual risk and monitor provider changelogs/incidents appropriately.

Do not turn unit tests into flaky network tests; a separate smoke layer provides complementary evidence while keeping unit suites fast.

## 14. Databases: `verify(save)` Does Not Prove Persistence

Suppose a service saves an order record:

~~~java
orders.save(order);

verify(orders).save(order);
~~~

Mockito confirms the method was called on the mock. It does not check:

- Whether Java entity mappings match column names.
- Whether schema migrations ran.
- Whether `NOT NULL` constraints fit.
- Whether unique indexes block two orders with the same ID.
- Whether transactions commit/rollback at the right scope.
- Whether queries read back the right data from another connection.
- Whether locks/version fields prevent lost updates.

### 14.1. Test Against the Matching Database Engine

If production runs PostgreSQL, critical integration tests should run on PostgreSQL or an environment guaranteeing equivalent behavior for the tested feature. Substituting an in-memory `HashMap` fake or H2 may differ in:

- SQL dialect.
- Constraint behavior.
- Transaction isolation.
- JSON/array/column types.
- Locking/concurrency.
- Default values and timezone conversions.

Testcontainers can spin up containerized databases and clean up per suite **when CI infrastructure permits**. It is a tool for integration tests, unnecessary in every unit test. Where containers are unavailable, use a managed test database with strict data reset policies.

### 14.2. A Trustworthy Persistence Check

With a real `OrderRepositoryAdapter`:

1. Apply required schema/migrations on the test DB.
2. Construct a valid order.
3. Save via the real adapter inside a transaction.
4. Commit.
5. Read back using a fresh connection/transaction.
6. Assert all important fields.
7. Attempt a duplicate key and assert the constraint rejects it.
8. Verify rollback when an operation inside the transaction fails.
9. Clean up test data or roll back per fixture policy.

A valuable assertion is **reading back from the real system after commit**, not merely `verify(repository).save(...)`.

### 14.3. At Which Layer Do You Test Transactions?

If a business service requires "writing the order and outbox event in the **same transaction**," test with a real transaction manager/database at the integration layer. Unit tests confirm the service **requested** both operations, yet cannot prove they **commit or rollback atomically**.

Example invariant to test:

~~~text
If the order transaction rolls back
=> no outbox event may commit independently.

If the order committed
=> the matching outbox record must be durably persisted.
~~~

In many architectures, broker publishing happens **after** commit via an outbox relay; unit mocking publish does not fully test DB–broker consistency.

## 15. Fake Repositories: Useful Yet Can Mask Persistence Differences

A small fake:

~~~java
final class InMemoryOrders {
    private final Map<String, Order> rows =
            new HashMap<>();

    void save(Order order) {
        rows.put(order.id(), order);
    }

    Order find(String id) {
        return rows.get(id);
    }
}
~~~

speeds up multi-step unit tests, yet can accidentally:

- **Overwrite** duplicate IDs instead of throwing unique-constraint errors.
- Return the **exact same mutable object** stored, unlike DB load semantics.
- Skip checking nullable columns.
- Skip simulating transaction rollbacks.
- Skip simulating concurrent updates.
- Skip serialization/precision truncation.

Therefore:

- Use fakes for small, clear stateful logic with independent test lifecycles.
- If tests rely heavily on a fake's behavior, verify the fake itself behaves as intended.
- Never treat a fake as sole proof of properties governed by a real DB.
- For concurrency/idempotency domains, test database adapters and constraints at the integration layer.

### 15.1. A Duplication Anti-Pattern

~~~java
// Fake overwrites silently:
rows.put(order.id(), order);
~~~

If production requires uniqueness, this line **hides bugs**. Write fakes with clear semantics; if modeling uniqueness, `putIfAbsent` throwing an exception may fit. Even then, fake tests still do not prove the production unique index exists.

## 16. Concurrency and Idempotency: Mocks Do Not Test Race Conditions

Suppose two concurrent requests share an order ID:

~~~text
Thread A: findById("ORD-7") -> empty
Thread B: findById("ORD-7") -> empty
Thread A: charge("ORD-7", 100)
Thread B: charge("ORD-7", 100)
Thread A: save(receipt)
Thread B: save(receipt)
~~~

A **sequential** unit test calling the service twice can pass:

- Call 1 sees no receipt, charges, and saves.
- Call 2 sees the receipt and returns the old result.

Yet it **does not prove** two concurrent requests execute only once. A mocked repository with `thenReturn(empty, present)` even makes event ordering look cleaner than reality.

### 16.1. Separate Three Levels of Guarantees

**Level 1 — Unit logic:** does the service inspect request IDs and recognize existing receipts?

**Level 2 — Local synchronization/coordination:** when two workers collide, what do locks/queues/state machines protect?

**Level 3 — Durable/distributed guarantees:** across restarts or multiple instances, do unique constraints, idempotency keys, payment providers, and DB transactions prevent duplicate effects?

A `synchronized` block or `AtomicBoolean` on one JVM protects certain local races; it does not create exactly-once delivery across processes.

### 16.2. Appropriate Complementary Tests

- **Unit tests:** present/absent branches; scenario-based retry paths.
- **Concurrency tests:** use `CountDownLatch`/barriers to force two workers through the same contention point, not `Thread.sleep`.
- **DB integration:** verify unique constraints, optimistic locking, and transactions.
- **Provider contract/integration:** confirm idempotency keys are sent properly and the provider handles duplicates per contract.

Never use a concurrency test against a mock repository to claim a distributed system is exactly-once. The overall guarantee emerges from combining layers.

### 16.3. When Is `verify(times(1))` Right?

~~~java
verify(payments, times(1)).charge(orderId, amount);
~~~

is meaningful for protecting **one invocation per SUT/mock** in a controlled scenario. It does not guard against multiple production instances, network retries, crashes between charge and save, or duplicate callbacks.

Using `times(1)` for **local orchestration** contracts is right; treating it as a system-wide guarantee is wrong.

## 17. Timeouts, Retries, and Network Conditions

A unit test:

~~~java
when(rates.rateFor("VN"))
        .thenThrow(new RateLookupException(
                "Provider unavailable"));
~~~

tests **how the SUT reacts when the port throws**. It does not exercise:

- TCP connection timeouts.
- DNS failures.
- HTTP 429/503 responses.
- Read timeouts.
- Sockets closing mid-response.
- Retries/backoff on a real scheduler.
- Cancellation when caller deadlines expire.

### 17.1. Specify the Retry Policy Before Writing Tests

Key questions:

1. Which statuses are retryable? `429`, `503`, or a provider-specific set?
2. Is the request idempotent? Tax lookups retry more safely than payment charges.
3. Maximum attempts?
4. Where does the total deadline start?
5. Do we honor `Retry-After` per provider contract?
6. Are delays scheduled via an injected scheduler or `Thread.sleep`?
7. On timeout after the server received the request, is the outcome failed or **ambiguous**?

Without answering these, `thenThrow(...).thenReturn(...)` can prove the service transitions through a sequence **that differs from production policy**.

### 17.2. Testing Retries at the Unit Layer

For example, with a `RetryingTaxRatePort` wrapping `TaxRatePort`, you can configure:

~~~java
when(delegate.rateFor("VN"))
        .thenThrow(new RateLookupException("temporary"))
        .thenReturn(new BigDecimal("0.10"));
~~~

Then run the **real retry implementation**, asserting final rate and call counts per contract. To check backoff without sleeping for real, inject a fake `Sleeper`/scheduler.

This is a conceptual snippet for a retry wrapper **not implemented in the lesson's main code**; do not assume the sample `TaxBillService` in section 8 has built-in retries. Never add `Thread.sleep` to unit tests to "wait for retries."

### 17.3. Loopback Adapter Tests Do Not Automatically Test Retries

The loopback test in section 12 verifies the adapter **throws** on HTTP 503. It does not test retries because the sample adapter **has no retry logic**. This illustrates stating coverage accurately: never claim a test verifies features production code does not implement.

## 18. Event Contracts and Message Brokers

A service emitting an event:

~~~java
publisher.publish(new OrderCreated(orderId));
verify(publisher).publish(expected);
~~~

can still fail to interoperate with real consumers if:

- Topic/exchange names are wrong.
- Serializers/schemas mismatch versions.
- Routing/tenant headers are wrong.
- Consumers expect a missing field.
- Publishing occurs before transaction commit.
- Acknowledgement, retry, or dead-letter behavior differs from assumptions.
- Events duplicate or arrive out of order relative to requirements.

Complementary tests:

- **Unit:** verify event payloads and emission conditions.
- **Serializer/contract tests:** check event schemas, backward compatibility, and consumer expectations.
- **Broker integration:** verify real publish/consume with a test broker and matching config.
- **Outbox integration:** verify order + outbox atomic commits.
- **E2E:** check critical cross-component flows when benefits outweigh costs.

Not every test needs a real broker; only risks tied to broker/serialization/commits require that evidence.

## 19. Data Transformations and Security Boundaries

Mockito's `any()` matcher can make a serious bug vanish:

~~~java
when(accounts.findByTenantAndId(
        anyString(), anyString()))
        .thenReturn(account);
~~~

If the SUT sends the wrong `tenantId`, the stub still returns the expected account and the test passes. This is a **stubbing specificity** issue, distinct from HTTP adapter bugs.

### 19.1. Keep Assertions Meaningful for Identifiers

If the contract requires querying only tenant A:

~~~java
when(accounts.findByTenantAndId(
        eq("TENANT-A"), eq("ACC-7")))
        .thenReturn(account);
~~~

And when forwarding the right tenant is contractual:

~~~java
verify(accounts).findByTenantAndId(
        "TENANT-A", "ACC-7");
~~~

You do not need to verify every helper, yet boundaries involving **authorization and identity** should be protected concretely.

### 19.2. Test at the Real Security Layer

Even if unit tests confirm the service picks the right tenant, frameworks/middleware can still be misconfigured:

- JWT signature validation.
- Role/permission mappings.
- HTTP route authorization.
- CORS/CSRF and session policies.
- Tenant context propagation across threads.

Run security integration/component tests at the framework layer, rather than mocking `Authentication` and declaring routes protected. Avoid real credentials or tokens in test fixtures and logs.

### 19.3. Audit/Correlation IDs Are Contracts Too

`verify(audit).record(...)` proves the service made the audit call. To verify a request ID propagates across HTTP headers, MDC, message events, or databases, test at those respective boundaries. `ArgumentCaptor` helps inspect DTOs in unit tests without replacing real serialization/propagation tests.

## 20. Mutation Testing: Do Tests Catch Meaningful Deviations?

Coverage shows only that a line ran, not whether assertions distinguish right from wrong.

For example, a unit test checking only:

~~~java
assertNotNull(service.calculate(
        "VN", new BigDecimal("100.00")));
~~~

would not fail if `RoundingMode.HALF_UP` was broken to `RoundingMode.DOWN`. Line coverage stays high, yet **rounding evidence is weak**.

### 20.1. Introduce a Controlled Mutation

In `TaxBillService`, try changing:

~~~java
.setScale(2, RoundingMode.HALF_UP);
~~~

to:

~~~java
.setScale(2, RoundingMode.DOWN);
~~~

`roundsHalfUpAtCentBoundary` with subtotal `10.05` and rate `0.10` must detect `1.01` versus `1.00`.

Other mutations:

| Hypothetical Mutation | Test That Should Catch It |
| --- | --- |
| Remove uppercase country check | Invalid input test |
| Allow rate `1.40` | Out-of-range rate test |
| Silently convert provider errors to zero rate | Provider failure test |
| Change route `rates/` to `rate/` | HTTP adapter test |
| Drop `Accept` header | HTTP adapter request-headers test |
| Parse JSON field `tax_rate` instead of `rate` | Adapter test |
| Treat HTTP `503` as success | Adapter status test |
| Allow overwriting duplicate ID without error | DB constraint integration test |

Mutations are meaningful only when tests execute **the real code where the mutation lives**. Unit tests mocking `TaxRatePort` cannot kill mutations inside `HttpTaxRateAdapter` because adapter code does not execute.

### 20.2. Mutation Scores Have Limits Too

Mutation tools can generate mutants that do not correspond to real bugs, plus behaviorally **equivalent mutants**. Never run a tool and assume every surviving mutant is a product defect; analyze by risk and contract.

This lesson teaches quality evaluation; **no mutation tool or specialized suite was executed while authoring this document**.

## 21. Boundary Tests and Property-Based Tests Complement Mocks

Mocks do not break pure calculations, yet tests using **overly neat** inputs easily miss bugs.

If every test uses `subtotal=100.00` and `rate=0.10`, rounding edges go untested.

A meaningful test table:

| Subtotal | Rate | Tax (HALF_UP) | Total |
| ---: | ---: | ---: | ---: |
| 0.00 | 0.10 | 0.00 | 0.00 |
| 1.00 | 0.10 | 0.10 | 1.10 |
| 10.05 | 0.10 | 1.01 | 11.06 |
| 0.05 | 0.10 | 0.01 | 0.06 |
| 100.00 | 0.00 | 0.00 | 100.00 |
| 100.00 | 1.00 | 100.00 | 200.00 |

### 21.1. Use JUnit Parameterized Tests

With `junit-jupiter-params` (included by `junit-jupiter` in the sample Gradle setup), you can write:

~~~java
@ParameterizedTest
@CsvSource({
        "0.00, 0.00, 0.00",
        "1.00, 0.10, 1.10",
        "10.05, 0.10, 11.06",
        "0.05, 0.10, 0.06",
        "100.00, 1.00, 200.00"
})
void totalMatchesBoundaryExamples(
        String subtotal,
        String rate,
        String expectedTotal) {

    when(rates.rateFor("VN"))
            .thenReturn(new BigDecimal(rate));

    TaxBill actual = service.calculate(
            "VN", new BigDecimal(subtotal));

    assertEquals(
            new BigDecimal(expectedTotal),
            actual.total());
}
~~~

Place this in `TaxBillServiceTest` with JUnit imports `org.junit.jupiter.params.ParameterizedTest` and `org.junit.jupiter.params.provider.CsvSource`. This is an extra test **beyond the eight core tests**, not counted in section 10's tally.

### 21.2. Properties/Invariants Beat Arbitrary Random Examples

For rates from 0 to 1 and non-negative subtotals, we expect:

- `total >= subtotal`.
- `tax >= 0`.
- `total = subtotal + tax`.
- Both tax and total have scale 2.
- For a fixed rate and increasing valid subtotals, total never decreases.
- Rate zero yields total equal to subtotal.
- Rate one yields total equal to twice subtotal.

You can generate valid inputs deterministically with a fixed seed, or use your project's property-based testing library. **Never use unseeded random data** that makes CI failures hard to reproduce.

Every invariant must match the contract; under complex real-world tax/rounding policies, do not impose a false invariant just because it is easy to code.

## 22. Building a Boundary-Based Test Evidence Register

When reviewing a module heavy on mocks, do not count mocks to judge weakness. Create an **evidence register**: each row tracks an important boundary or failure mode.

Example for checkout + tax:

| Boundary | Existing Unit/Mock | Gap | Complementary Test | Illustrative Priority |
| --- | --- | --- | --- | --- |
| `TaxBillService → TaxRatePort` | Mocked valid rate, null, exception | Boundary rounding logic | Parameterized/property test | High |
| `HttpTaxRateAdapter → HTTP` | Unit service mocks port | URL/GET/headers/JSON/status | Local HTTP adapter test | High |
| Consumer → real provider | Adapter test builds own JSON | Contract drift | Provider verification/sandbox | High |
| `Checkout → PaymentPort` | Verify single charge | API key, timeouts, idempotency | Contract + provider sandbox | Very High |
| `OrderService → OrderRepo` | Verify save or Map fake | SQL mapping, commit, uniqueness | DB integration | Very High |
| `OrderService → BrokerPort` | Verify publish | Serialization and outbox transaction | Schema + broker/outbox integration | High |
| Auth middleware → service | Mock principal/tenant | Route auth & context | Security integration | High |
| Local retry wrapper | `thenThrow` then `thenReturn` | Backoff/deadline with real scheduler | Deterministic retry test | Medium–High |

In code reviews, each row should also carry **owner, link to tests, last verified date, and residual risk** per team process. The table above is illustrative, not a specific existing system.

### 22.1. Meaningful Status Labels

You can use four statuses per failure mode:

- **Covered:** tests exist at the right layer, assertions match contract, executed and maintained.
- **Partially covered:** only partially tested, e.g. local adapter tested without verifying provider contract.
- **Accepted risk:** untested due to cost/benefit or constraints; rationale and owner documented.
- **Open:** significant risk lacking tests or a decision.

Avoid vague statuses like "has mock = covered."

### 22.2. A Risk-Driven Coverage Check Method

For each high-impact mock:

1. Identify the interface and production implementation.
2. Trace the path from SUT to the real system.
3. Document assumed rules for input/output, errors, state, and timing.
4. Highlight real code **not executed** in current unit tests.
5. Add at least one complementary test at the needed layer.
6. Inject a matching mutation or failure and verify assertions are strong enough.
7. Assess remaining gaps and record residual risk rather than claiming "sufficient."

This is a **test-quality review method**, not a mandate to bolt every tool onto every branch.

## 23. Common Mistakes When Filling Mock Gaps

### 23.1. Replacing All Unit Tests with E2E

E2E tests cross many components yet are slow, struggle to trigger rare errors, and obscure failure origins. Keep testing math/validation quickly at the unit layer. Add E2E selectively for critical cross-component journeys.

### 23.2. Writing Mocks to Verify the Mock Itself

~~~java
when(rates.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));

assertEquals(
        new BigDecimal("0.10"),
        rates.rateFor("VN"));
~~~

This test mostly proves Mockito obeys stubs without running the SUT. Test `TaxBillService` logic by calling `service.calculate(...)`.

### 23.3. Mocking the Adapter When Testing the Adapter

If testing `HttpTaxRateAdapter` yet writing:

~~~java
HttpTaxRateAdapter adapter =
        mock(HttpTaxRateAdapter.class);
~~~

no HTTP client, URL construction, or JSON parsing runs. When protocol is the target, use the **real adapter** and a suitable server/contract test.

### 23.4. Calling a Mock HTTP Server Proof That the Real Provider Matches

A local server only reflects expectations configured by the test author. It does not verify the real provider. Anchor contract tests to authoritative sources, with versioning and provider-side verification where possible.

### 23.5. Using a Fake DB to "Test Transactions"

`HashMap.put` does not commit/rollback or enforce unique constraints like a DB. Fakes can check logical state, yet transactions must be tested on components with real transactions.

### 23.6. Collapsing All Network Errors into One `RuntimeException`

If an adapter collapses `401`, `429`, `503`, and timeouts into one indistinguishable error, retry policies or alerting break. Define a contract-faithful error taxonomy and test it at the adapter; no need to duplicate HTTP error parsing inside SUT unit tests.

### 23.7. Treating `verify(times(1))` as Proof of Exactly-Once

`times(1)` on a mock only proves one invocation in a test. It does not verify crashes, retries, multi-instance deployments, or durable idempotency.

### 23.8. Ignoring Invalid Data from Dependencies

~~~java
when(rates.rateFor("VN"))
        .thenReturn(new BigDecimal("0.10"));
~~~

is the happy path. Add tests for null, negative, >1 rates, and exceptions. Likewise, adapter tests must cover malformed JSON/missing fields, not only valid HTTP 200.

### 23.9. Watching Only Line Coverage

A test can execute `tax.setScale(...)` without asserting right rounding. Mutation/boundary testing evaluates assertion strength. Coverage is a supporting signal, **not the sole criterion**.

### 23.10. Letting Integration Tests Touch Production Data

Never use production accounts or trigger real payments in automated suites without strict controls. For sandbox/provider smoke tests, use isolated environments, scoped permissions, safe dummy data, and cleanup rules. Supply credentials via secret management, never hardcoded in repositories.

### 23.11. Writing Integration Tests Dependent on Arbitrary Sleeps

`Thread.sleep(500)` to "wait for events" makes tests flaky. Use bounded-deadline polling, futures/latches, test clocks, or reliable completion signals; for eventually consistent flows, use bounded waits and log conditions clearly.

### 23.12. Over-Isolating Tests from Real Configuration

An HTTP adapter test using a hand-built base URI can miss Spring/profile config binding bugs. When production wiring matters, add a **component/slice test** instantiating the adapter via production config with test settings, asserting routes/credentials inject properly (using dummy credentials).

### 23.13. Coupling Tests Too Tightly to Implementation Details

If refactoring a `HashMap` to an immutable map breaks many tests while contracts stay intact, tests are over-verifying internals. Lock method calls only when they are genuine external effects or key business rules.

## 24. Tiering CI/CD So Complementary Testing Stays Sustainable

Do not hit external provider sandboxes over the Internet on every unit test, nor push every check into one nightly build.

A reference strategy:

| Tier | When It Runs | Characteristics |
| --- | --- | --- |
| Mockito unit + fakes | Every commit/PR | No network, very fast, business branches |
| Loopback HTTP adapter | Every commit/PR if stable | Real client, local server, zero provider dependence |
| DB integration/containers | PR or integration pipeline | Schema, transactions, queries, constraints |
| Consumer/provider contracts | On contract changes / relevant PRs / contract pipeline | Catches protocol drift before deploy |
| Security/component tests | PR or release gate by risk | Config, route auth, wiring |
| Critical-flow E2E | Release gate or dedicated pipeline | End-to-end with controlled data |
| Third-party sandbox/smoke | Scheduled, release, or contract events | Rate-limited/quota/secret-bound, variable stability |
| Load/soak/chaos | Dedicated pipeline | Performance and resilience; does not replace unit tests |

Timings and frequencies are **design suggestions**, not rigid standards. Adjust to build duration, environment stability, SLAs, and risk. High-value DB integration tests may run on every PR if fast and reliable; rate-limited sandbox tests may run on a schedule.

### 24.1. Managing Flaky Tests

Never "fix" intermittent failures by extending sleeps indefinitely or deleting important tests. Instead:

1. Identify non-determinism sources: hardcoded ports, real networks, shared state, schedulers, unreset data.
2. Use dynamic ports, loopback, independent fixtures.
3. Wait on conditions with clear timeouts.
4. Capture redacted logs for investigation.
5. Separate environment-dependent tests from unit suites.
6. If forced to quarantine a test, record owner, restoration criteria, and unprotected risk scope.

Quarantining must be a risk-management decision, not normalizing red builds.

### 24.2. Relationship Between Testing and Observability

Even with strong contract/integration tests, production bugs still happen from networking, configuration, provider changes, or unseen data. Maintain:

- Status/latency metrics.
- Error/timeout and retry alerts.
- Redacted logs with correlation IDs.
- Traces at adapter boundaries where appropriate.
- Contract-drift checks and rollback plans.

This **complements testing** rather than replacing it. Observability does not prove behavior right ahead of time; it detects and diagnoses deviations when reality diverges from expectations.

## 25. Diagnosing an Incident Hidden by Mocks

Scenario: `TaxBillService` unit tests are green, yet staging throws `RateLookupException("Missing textual rate")`.

Instead of "fixing" it with `when(rates.rateFor(anyString())).thenReturn(...)`, analyze:

**Step 1 — Locate the failing layer.** Did the error originate in `TaxBillService` or `HttpTaxRateAdapter`? Here, the message comes from the adapter when the body shape mismatches.

**Step 2 — Identify code skipped by unit tests.** Unit tests mocked `TaxRatePort`, bypassing Jackson parsing and HTTP responses.

**Step 3 — Check the contract.** Does the provider return `rate` or `taxRate`, string or number, and which API version? Is there provider evidence or only a team assumption?

**Step 4 — Write a regression test at the right layer.** Add an adapter test with the real body shape (scrubbed of sensitive data) to reproduce; if the provider changed contracts, coordinate versioning/compatibility.

**Step 5 — Fix the adapter or config.** Do not warp the SUT to work around adapter parsing bugs if tax math remains valid.

**Step 6 — Keep unit tests.** Unit tests still protect rounding and validation, while the new adapter test protects protocol handling. Do not collapse both layers into one E2E test.

**Step 7 — Check related discrepancies.** Did the provider also change error bodies, `Content-Type`, or status codes? Is contract/sandbox verification needed?

**Step 8 — Record residual risk.** If real provider testing is unavailable, document current evidence level and owner.

~~~mermaid
flowchart TD
    A["Unit mocks green, staging fails"] --> B["Identify failing layer"]
    B --> C{"Did mocked code run in unit tests?"}
    C -- "No" --> D["Adapter/contract/integration test"]
    C -- "Yes" --> E["Inspect assertions, fixtures, data branches"]
    D --> F{"Is provider assumption evidenced?"}
    F -- "Not yet" --> G["Provider verification/sandbox"]
    F -- "Yes" --> H["Fix adapter per contract"]
    E --> I["Fix test or SUT per contract"]
    G --> J["Update evidence register"]
    H --> J
    I --> J
    J --> K["Keep complementary tests with distinct goals"]
~~~

### 25.1. Example Investigation Conclusion

Accurate phrasing:

> The failure occurred in the adapter's JSON mapping, not tax math. Unit tests mocking `TaxRatePort` did not run mapping and could not catch it. Added an adapter test for response shape; provider contract verification is required before release.

Inaccurate phrasing:

> Mockito isn't good enough, so delete all unit tests.

The solution is **adding evidence for the replaced part**, not rejecting the value of unit tests.

## 26. Practice Exercises

### Exercise 1 — Map Cut Points

Diagram a service calling a repository, payment gateway, and message broker. Mark which code is replaced by three Mockito mocks. For each cut point, name at least one failure mode unit tests will miss.

### Exercise 2 — Classify Claims

Evaluate three statements: "verify save proves DB commit," "stubbing HTTP response proves provider returns that JSON," "total-calculation unit test proves math under the assumed rate." Which claim has valid supporting evidence?

### Exercise 3 — Happy-Path Unit Test

Use `TaxBillService` and a mocked `TaxRatePort` returning `0.10` for VN. Assert subtotal/tax/total and verify the exact country code.

### Exercise 4 — Rounding Unit Test

Use subtotal `10.05`, rate `0.10`. Assert tax `1.01` and total `11.06`. Try switching rounding mode to `DOWN` and observe which assertion catches the bug.

### Exercise 5 — Boundary Inputs

Write tests rejecting lowercase country, negative subtotal, three-decimal subtotal, and null country. Assert `TaxRatePort` is not called.

### Exercise 6 — Abnormal Rates

Test null, negative, and `1.01` rates. Explain why mocks always returning valid rates can hide missing SUT validation.

### Exercise 7 — HTTP Path and Headers

Run `HttpTaxRateAdapter` against a loopback HTTP server. Assert `GET`, path `/api/rates/VN`, and header `Accept: application/json`.

### Exercise 8 — Wrong JSON Protocol

Change the local response from `{"rate":"0.10"}` to `{"tax_rate":"0.10"}`. Which test must turn red? Why do service unit tests still pass?

### Exercise 9 — Error Status

Configure the local provider to return `503`. Assert the adapter throws `RateLookupException` and does not turn errors into 0 tax.

### Exercise 10 — Field Type Mismatch

Return `{"rate":0.10}` as a number instead of a string. If the real provider contract allows numbers, which code/tests need updating? Why should you not change both sides based on guesswork?

### Exercise 11 — Provider Contract

Write a `GET rate` interaction contract covering path, `Accept` header, status, `Content-Type`, JSON shape, and nullability. State what provider-side verification is needed for the contract to hold value.

### Exercise 12 — Database Unique Constraint

A repository-mocking unit test verifies `save(order)` exactly once. Propose a DB integration test proving two records with the same order ID are rejected by a real unique key.

### Exercise 13 — Transactions and Outbox

Describe an integration test for the invariant "if order rolls back, outbox must not commit." Why is Mockito `InOrder` checking two calls insufficient?

### Exercise 14 — Two Concurrent Requests

Use a latch/barrier to force two workers to observe "not found" simultaneously. Propose idempotency checks at service and DB layers, distinguishing local at-most-once from durable guarantees.

### Exercise 15 — Contractual Retries

For HTTP 429 and 503, determine which are retryable under a stated hypothetical contract, max attempts, and total deadline. Design tests using a fake scheduler without `Thread.sleep`.

### Exercise 16 — Security Tenant Boundary

A mocked repository uses `anyString()` for tenant and account IDs. Write a test forbidding the service from accessing another tenant, then propose a security integration test verifying routes/auth context.

### Exercise 17 — Risk Matrix

Given four risks: rounding error, HTTP schema drift, duplicate payment, and log format mismatch. Score Impact/Likelihood/Detection gap from 1–5 under team assumptions and explain test prioritization.

### Exercise 18 — Evidence Register

Build a table for a module you know with columns: boundary, existing mock, failure mode, complementary test, evidence status, owner, residual risk. Do not mark Covered merely because mocks were verified.

### Exercise 19 — Mutation Testing

Propose five mutations across `TaxBillService` and `HttpTaxRateAdapter`. Pair each mutation with a test at the right layer that detects it. Mark which mutations unit tests cannot catch because the adapter is mocked.

### Exercise 20 — Tiered CI

Propose an execution order across unit, local adapter, DB integration, provider contract/sandbox, and E2E for a time-constrained pipeline. Indicate which tiers run offline and which require credentials/isolated environments.

## 27. Checklist for Evaluating Mock Gaps

- [ ] Can state which real code each mock replaces.
- [ ] Do not interpret `verify(mock)` as proof external I/O succeeded.
- [ ] Keep unit tests for logic and business branches; do not delete them when adding integration tests.
- [ ] Maintain a failure-modes table for critical boundaries.
- [ ] Considered HTTP URL/method/headers/schema/status when mocking external APIs.
- [ ] Considered the real provider contract, not just self-written JSON in a local HTTP server.
- [ ] Know how to test the real adapter with a real HTTP client and loopback server.
- [ ] Understand local adapter test limits regarding provider contract drift.
- [ ] Checked database mapping, queries, constraints, and commits when persistence exists.
- [ ] Do not mistake a fake `HashMap` for a transactional database.
- [ ] Evaluated duplicate requests and durable idempotency if the system requires them.
- [ ] Do not call `verify(times(1))` proof of exactly-once across multiple JVMs.
- [ ] Defined HTTP timeouts/retries, error taxonomy, deadlines, and cancellation per contract.
- [ ] Avoid arbitrary `Thread.sleep` waits for async work.
- [ ] Considered event schemas/outbox/brokers when publishing events.
- [ ] Considered security tenant/auth boundaries.
- [ ] Use literals or tight enough matchers so critical IDs are not masked.
- [ ] Have unit boundary tests for null/invalid/range/rounding.
- [ ] Do not rely solely on line coverage; use mutations/invariants where helpful.
- [ ] Keep test data reproducible; avoid unseeded randomness.
- [ ] Separate unit, adapter, provider contract, DB integration, and E2E by needed evidence.
- [ ] Avoid hitting Internet/prod payments in unit suites; maintain sandboxes and cleanup.
- [ ] Build independent fixtures, use dynamic loopback ports, and stop servers after tests.
- [ ] Do not add `verifyNoMoreInteractions` or mock every helper just to inflate assertions.
- [ ] Maintain a root-cause strategy for managing flaky integration tests.
- [ ] Keep an evidence register with Covered/Partial/Accepted/Open statuses for major risks.
- [ ] Assign owners to unprotected gaps.
- [ ] Can explain accurately: "This test proves X, yet does not prove Y."

## 28. Summary: Mocks Are Intentional Cut Points, Not Complete Evidence

When a test isolates a dependency with Mockito, it **intentionally skips the real implementation** of that dependency. That is a strength for unit tests: fast, stable, able to trigger rare error paths. Yet it raises a question that must be answered: **where is the replaced real part verified?**

In this lesson's example:

- **Eight Mockito unit tests** protect validation, tax math, rounding, and how the service reacts to rates/exceptions.
- **Nine loopback HTTP adapter tests** protect URL, method, headers, status, `Content-Type`, JSON parsing, and service–adapter integration.
- **Provider contract/sandbox verification** adds evidence that the team's assumed JSON, status, and route match the real provider contract.
- For expanded systems with DB/brokers/payments, add **integration/concurrency/idempotency/security tests** at boundaries mocks cannot prove.

You do not need to choose between "mock everything" and "E2E everything." Use each test layer to **prove what it can actually observe**, prioritize by risk, and remain honest about what remains unproven.

**Key takeaway:** Test suite quality lies not in the count of `when` and `verify` calls, but in **verifying critical system assumptions with appropriate evidence**. Mocks isolate logic; adapter/contract/integration tests close boundary gaps; E2E and production observability add signals where integration and operational risks live.
