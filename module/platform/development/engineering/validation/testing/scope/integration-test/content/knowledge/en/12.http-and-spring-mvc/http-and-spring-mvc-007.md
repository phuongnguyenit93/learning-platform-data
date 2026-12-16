# Query Parameters, Path Variables, and Optional Values

> **Chapter:** HTTP and Spring MVC  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of **path variables** and **query parameters** in HTTP contracts and Spring MVC routing/binding.
2. Use **@PathVariable**, **@RequestParam**, **required**, **defaultValue**, **Optional<T>**, **@DateTimeFormat**, and appropriate data types to model required or optional parameters.
3. Design scenarios for parameters that are **absent**, **present but empty**, **invalid**, **repeated**, **on boundaries**, or **unmatched by routes**.
4. Verify status, JSON, pagination, filtering, and real query results using **JUnit**, **MockMvc**, **Spring TestContext**, and **PostgreSQL Testcontainers**.
5. Recognize the limits of MockMvc and choose full HTTP integration tests when network behavior, reverse proxies, URL encoding, or multiple services must be verified.

## 1. Problem: one URL carries multiple kinds of inputs, each with distinct semantics

Suppose a reservation system offers two operations:

~~~http
GET /v1/reservations/4a00619e-3ec1-40bc-9a4f-8ba06cf0f9b2

GET /v1/reservations?status=CONFIRMED&page=0&size=20
~~~

In the first URL, the UUID segment after **/reservations/** identifies **a specific reservation**; this is a **path variable**. In the second URL, **status**, **page**, and **size** adjust **how the list is searched/filtered**; these are **query parameters**.

If tests only check that the controller was called without verifying framework binding, the API can suffer bugs such as:

- **/reservations/abc** being treated as a valid ID despite the contract requiring a UUID.
- **?status=CONFIRMED** being ignored, returning CANCELLED reservations as well.
- Missing **size** causing a 500 error instead of applying the published default.
- **?page=-1** producing a bad SQL OFFSET or SQL exception.
- **?status=** being treated as a valid filter even though empty inputs should be rejected.
- **?status=CONFIRMED&status=CANCELLED** behaving inconsistently across test environments and proxies.

These bugs do not belong solely to service unit tests. They appear along the boundary **HTTP → Spring MVC routing → conversion/validation → controller → service → database**. Integration tests must verify both the data passed over HTTP and the resulting business effect.

## 2. Understanding where query and path sit in HTTP

~~~mermaid
flowchart LR
    U["GET /v1/reservations/{id}?includeHistory=true"] --> R[Spring MVC DispatcherServlet]
    R --> M[HandlerMapping: select route]
    M --> B[Argument resolvers: bind and convert]
    B --> V[Controller: validate contract]
    V --> S[Application Service]
    S --> D[(Real PostgreSQL)]
    V --> H[HTTP response]
    D --> H
~~~

| Component | Example | Contract role | How to test |
|---|---|---|---|
| **Path variable** | **/reservations/{reservationId}** | Identifies the target resource | Valid ID, nonexistent ID, wrong type, missing segment |
| **Query parameter** | **?status=CONFIRMED** | Filters or modifies representation/request handling | Absent, valid, empty, invalid enum, multiple values |
| **Pagination** | **?page=0&size=20** | Selects one page from the result set | Defaults, boundary page/size, deterministic ordering |
| **Request header** | **Accept**, **Authorization** | Content negotiation, authentication | 200/401/403/406 and response content type |
| **Request body** | JSON creating a reservation | New data for executing a command | Binding, Bean Validation, post-command DB state |

**Path variables** sit inside the path structure and can participate in route selection. **Query parameters** follow the question mark; normally Spring MVC routes to one handler and uses **@RequestParam** to bind them, though **params** conditions in mappings can select handlers based on query parameter presence or value.

For example, **GET /v1/reservations/UUID?expand=events** still targets the same resource by ID; **expand** merely controls whether extra details are returned. Still, that is an **API design convention**, not a rigid rule for every application.

### 2.1. Comparing outcomes when parts are missing

~~~text
GET /v1/reservations/0b...        → route GET /{reservationId} selected
GET /v1/reservations             → route GET / selected if defined
GET /v1/reservations/            → may differ from /v1/reservations depending on config
GET /v1/reservations?page=1      → list route selected; page bound
GET /v1/reservations?page=       → list route selected; page has empty string
~~~

Do not assume paths with and without a trailing slash are always treated identically. That depends on framework version and URL-matching configuration. Tests should target the exact paths published by the API.

## 3. `@PathVariable`: identifiers in the URL

### 3.1. Mapping and type conversion

~~~java
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationQueryService service;

    ReservationController(ReservationQueryService service) {
        this.service = service;
    }

    @GetMapping("/{reservationId}")
    ReservationView findOne(
            @PathVariable("reservationId") UUID reservationId) {
        return service.findOne(reservationId);
    }
}
~~~

Meaning:

1. **@GetMapping("/{reservationId}")** defines a route with one path segment.
2. **@PathVariable("reservationId")** extracts the value from that segment.
3. Spring MVC uses the conversion service to convert **String → UUID** before calling the method.
4. The service locates the matching reservation in the real datastore.

Three distinct failure classes:

| Request | Processing stage | Reasonable outcome per example contract |
|---|---|---|
| **/v1/reservations/{existing UUID}** | Route + conversion + service query | **200** and reservation JSON |
| **/v1/reservations/{nonexistent UUID}** | Route + conversion pass, DB has no row | **404**, not a conversion error |
| **/v1/reservations/not-a-uuid** | Route matches, conversion fails | **400**, service not called |
| **/v1/reservations/** without ID | Does not match ID route; may hit another route per config | Usually **404** if no matching mapping exists |

**404 for resource not found** and **400 for malformed ID** are two separate branches requiring separate test cases. Clearly document the contract's chosen status and configured exception handling; do not assume every application produces the same error JSON structure automatically.

### 3.2. Is a path variable ever truly optional?

A common design trap:

~~~java
@GetMapping("/{id}")
ReservationView get(
        @PathVariable(name = "id", required = false) String id) {
    // ...
}
~~~

**required=false** does not make **/v1/reservations** automatically match **/v1/reservations/{id}**. Before Spring binds arguments, **HandlerMapping** must select a matching path. A route with **/{id}** normally requires a segment.

If the API wants both forms, there are two clear approaches:

~~~java
@GetMapping
ReservationPage list() {
    return service.findAll();
}

@GetMapping("/{id}")
ReservationView get(@PathVariable("id") UUID id) {
    return service.findOne(id);
}
~~~

The snippet above illustrates separating mappings; types and variables are assumed defined in the application. If forced to use **one method with multiple routes**, map both the ID route and no-ID route, then bind **Optional** or **required=false**, while verifying behavior on each route and avoiding muddying business semantics.

**Practical recommendation:** if fetching one resource and listing resources have distinct semantics, use **two explicit handlers**.

### 3.3. Encoding, slashes, and URL mishandling risks

A path segment is not an arbitrary string. Characters like **/**, **?**, and **#** have special roles in URIs and must be properly encoded when part of data.

- **%2F** represents a percent-encoded slash, though servlet containers and proxies differ in how they handle encoded slashes and impose security restrictions.
- **%20** represents a percent-encoded space in paths; do not substitute `+` in paths for spaces.
- Multi-byte Unicode characters must be UTF-8/percent-encoded by clients.
- If a business key contains slashes, consider using a UUID or surrogate identifier in the path; never relax URL-decoding security arbitrarily just to pass tests.

**MockMvc** is helpful for verifying Spring MVC binding, yet if the requirement is verifying real behavior through reverse proxies, firewalls, URI normalization, or servlet containers, add tests sending **HTTP over a real port** through the same infrastructure.

## 4. `@RequestParam`: filtering, pagination, and options

### 4.1. Required parameters

~~~java
@GetMapping("/by-customer")
List<ReservationView> byCustomer(
        @RequestParam("customerId") UUID customerId) {
    return service.findByCustomer(customerId);
}
~~~

By default, **@RequestParam** for a single value is normally **required=true**, unless configured otherwise. If **customerId** is absent, Spring MVC typically returns **400** before reaching the controller. If the value cannot convert to UUID, conversion also typically returns **400**.

**Present but empty** is not necessarily equivalent to **absent** for all types. For UUID and matching converters, an empty string may convert to `null` and be treated as missing after conversion. For `String`, an empty string may remain a valid string depending on binding config. Test these cases against your actual version and configuration instead of guessing.

### 4.2. Optional parameters with `required=false`

~~~java
@GetMapping("/search")
List<ReservationView> search(
        @RequestParam(name = "status", required = false)
        String status) {
    // status may be null when the query omits status.
    return service.search(status);
}
~~~

This pattern works when the framework or internal API uses **null** to mean "no filter." However, an empty String **""** is a different state; if business rules disallow an empty status, explicitly validate it or define a clear contract.

### 4.3. Optional parameters using `Optional<T>`

~~~java
@GetMapping("/search")
List<ReservationView> search(
        @RequestParam("status") Optional<ReservationStatus> status) {
    return service.search(status);
}
~~~

Spring MVC supports **Optional** for request parameters. When absent, the controller receives **Optional.empty()** instead of a fake default value. With a valid string like **CONFIRMED**, conversion yields **Optional.of(ReservationStatus.CONFIRMED)**.

With an invalid enum like **?status=UNKNOWN**, expect a type conversion error (usually **400**) before calling the service. The case **?status=** must be defined explicitly: depending on converters/binding, empty may become empty/null. Do not assume **Optional** always distinguishes **absent** from **present-but-empty**; if the contract requires distinguishing them, inspect the raw request parameters.

**Important detail:** **Optional<T>** only expresses presence of a value, not validation that the value is valid. Domain range checks, business rules, and validation remain necessary.

### 4.4. Parameters with `defaultValue`

~~~java
@GetMapping
ReservationPage list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size) {
    return service.search(page, size);
}
~~~

When using **defaultValue**, Spring MVC applies the default if the parameter is omitted **or** sent as an empty string in standard handling; this declaration also implicitly makes the parameter non-required. Thus:

| Request | page | size |
|---|---:|---:|
| **GET /v1/reservations** | 0 | 20 |
| **?page=2** | 2 | 20 |
| **?size=5** | 0 | 5 |
| **?page=&size=** | 0 | 20 |
| **?page=abc** | Conversion fails → usually 400 | Service should not run |

Defaults are not validation. **?size=-1** can bind to `int -1`; the service or controller must block it because it violates the pagination contract. Also enforce an upper bound, such as **size <= 100**, to prevent oversized queries.

### 4.5. Date, enum, and UUID parameters

~~~java
@GetMapping("/history")
List<ReservationView> history(
        @RequestParam("customerId") UUID customerId,
        @RequestParam(name = "from", required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate from,
        @RequestParam(name = "status", required = false)
        ReservationStatus status) {
    return service.history(customerId, from, status);
}
~~~

This is a **syntax pattern**; **java.time.LocalDate**, **org.springframework.format.annotation.DateTimeFormat**, and the service/enum types must exist in the project. If requiring ISO **yyyy-MM-dd**, test that **?from=2026-01-31** passes and **?from=31-01-2026** fails per the defined format.

Timestamps with timezones are another concern: if the API accepts instants in time, specify **Instant** vs. **OffsetDateTime**, precision, and timezone explicitly. Do not assume **LocalDate** carries a timezone or that every 00:00-to-23:59 span lasts 24 hours (due to daylight saving in some timezones).

### 4.6. Repeated or multi-valued parameters

~~~http
GET /v1/reservations?status=CONFIRMED&status=CANCELLED
GET /v1/reservations?tag=priority&tag=manual
~~~

If the API supports multiple statuses/tags, bind a collection type:

~~~java
@GetMapping("/by-tags")
List<ReservationView> findByTags(
        @RequestParam("tag") List<String> tags) {
    return service.findByTags(tags);
}
~~~

For **List<String>**, Spring MVC can handle repeated keys and certain comma-separated forms depending on converters; decide and test **one contractual list format** rather than relying on variants that happen to work by chance.

If the API allows only **one status** yet a client sends two, binding to a scalar may pick one value or apply conversion unexpectedly. Do not assume Spring automatically returns 400 when a query key appears twice. When duplicate keys must be rejected, inspect raw parameter counts before binding or use **MultiValueMap**/request parameter APIs intentionally.

~~~java
import org.springframework.util.MultiValueMap;

@GetMapping("/strict-search")
ReservationPage strictSearch(
        @RequestParam MultiValueMap<String, String> params) {
    List<String> statuses = params.get("status");
    if (statuses != null && statuses.size() > 1) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST,
            "status must appear at most once"
        );
    }
    // Parse values and call service per contract.
    throw new UnsupportedOperationException("Search logic omitted");
}
~~~

This snippet illustrates **counting query values**, not a complete production endpoint. If used, add imports for **HttpStatus**, **ResponseStatusException**, and implement parsing/search. For APIs requiring canonical URLs, explicitly specify normalization and error behavior for repeated keys, empty strings, whitespace, and lists.

## 5. Clearly defining absent, empty, and invalid states

One of the subtlest sources of bugs is using the single phrase **"no value"** for distinct cases.

| Request form | Observed from HTTP | Recommended contract design |
|---|---|---|
| **/reservations** | Query key `status` absent | Do not filter by status if optional |
| **?status** | Query key `status` present without equals value | May be treated as empty; choose published behavior |
| **?status=** | Query key `status` present with empty string | Reject 400 or treat as unfiltered per API decision |
| **?status=%20** | Whitespace (after URL decoding) | Do not assume valid enum value |
| **?status=CONFIRMED** | Single valid enum value | Filter rows with status CONFIRMED |
| **?status=UNKNOWN** | String not in enum | 400 when conversion fails |
| **?status=CONFIRMED&status=CANCELLED** | Two values for same key | Support list or reject duplicates; define explicitly |
| **?size=** with defaultValue | Query key `size` has empty string | Default value typically applies |
| **?size=0** | Syntactically valid integer, invalid business domain | Reject 400 via range check |
| **?size=abc** | Cannot convert to int | 400 before running query |

**Distinguishing HTTP from JSON:** URL queries have no JSON-style null concept. Sending **?status=null** sends **the four characters "null"**, not a typed null value. A JSON body **{"status": null}** goes through an entirely different binding mechanism.

### 5.1. Do not use defaults to hide a "must not be empty" contract

If the API specifies **?size=** must error because the client actively sent an invalid parameter, declaring **@RequestParam(defaultValue="20")** can mask that distinction. Instead, you can:

1. Bind raw `String` or check query key presence via the request.
2. If the key is present with empty content, return 400 with a clear error code.
3. If the key is absent, apply the default.
4. If the key has content, convert and validate the domain range.

No single choice fits every API. What matters is that tests protect **the choice documented in the contract**.

### 5.2. Missing, null, and blank may behave differently in conversion

For a **String** parameter, **null**, **""**, and **"   "** are three distinct values. For **UUID**, enums, numbers, or dates, an empty string may be converted to `null` by converters, while invalid characters trigger conversion errors.

Do not write an **Optional** test assuming it distinguishes all those states. If exact query key presence must be recorded, use **HttpServletRequest.getParameterMap()**, **getParameterValues()**, or **MultiValueMap**, and test right at the HTTP boundary.

### 5.3. Data-type validation vs. business validation

Two error categories exist:

- **Syntax/conversion errors:** **page=abc**, **reservationId=xyz**, **status=NOT_A_STATUS**, **from=31/01/2026** in the wrong format. Typically detected by MVC during binding and returned as 400 via default handlers or custom policy.
- **Business-domain errors:** **page=-1**, **size=0**, **size=1000000**, date range **from > to**. These are valid Java values that violate the contract. Validate at the API or service and map to 400 with a stable error structure.

In Spring MVC, constraints like **@Min**, **@Max**, **@Positive**, and method validation mechanisms appropriate to your Spring/Spring Boot version can be used. However, do not assume identical exception shapes or error JSON across versions and **@Validated** setups. The practice section below uses explicit domain checks to keep behavior transparent.

## 6. Designing a complete example API for integration testing

Let us design an **Inventory Reservation Query API** with two endpoints:

~~~http
GET /v1/reservations/{reservationId}
GET /v1/reservations?customerId={uuid}&status=CONFIRMED&page=0&size=20
~~~

Concrete contract for the example:

1. **reservationId** in the path is a required UUID. Syntactically valid UUID with no row returns **404**; malformed UUID returns **400**.
2. **customerId** and **status** in the query are optional. Absence means **do not filter by that field**.
3. **status** accepts **CONFIRMED** or **CANCELLED**; values outside the enum are rejected with **400**.
4. **page** defaults to **0** and must be non-negative; **size** defaults to **20**, bounded **1 to 100**.
5. Search returns JSON with **items**, **page**, and **size**. When there are no matches, return **200** with **items=[]**, not 404.
6. Pagination requires **deterministic ordering**: **created_at DESC, reservation_id DESC** to avoid nondeterministic results when multiple rows share timestamps.
7. The test suite assumes single-value query keys; if the product rejects repeated keys, add raw value validation as in section 4.6.

HTTP codes, schemas, and response field names are **illustrative contracts** for this lesson; real applications may adopt other conventions.

### 6.1. Minimal PostgreSQL schema

Assume application migrations create the table:

~~~sql
CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_reservations_customer_status_created
    ON reservations(customer_id, status, created_at DESC);
~~~

This schema intentionally includes only columns needed for the **query/path/optional** lesson. Real reservation systems may have **orderId, sku, quantity, ledger, outbox**, unique constraints, and FKs. When applying this, fixtures, cleanup, and assertions must match the real schema—never alter production migrations just to match an example.

### 6.2. DTOs, enum, and controller

~~~java
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

enum ReservationStatus {
    CONFIRMED,
    CANCELLED
}

record ReservationView(
        UUID reservationId,
        UUID customerId,
        ReservationStatus status,
        OffsetDateTime createdAt
) {}

record ReservationPage(
        List<ReservationView> items,
        int page,
        int size
) {}

@RestController
@RequestMapping("/v1/reservations")
class ReservationQueryController {

    private final ReservationQueryService queries;

    ReservationQueryController(ReservationQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{reservationId}")
    ReservationView findOne(
            @PathVariable("reservationId") UUID reservationId) {
        return queries.findOne(reservationId);
    }

    @GetMapping
    ReservationPage search(
            @RequestParam("customerId") Optional<UUID> customerId,
            @RequestParam("status") Optional<ReservationStatus> status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return queries.search(customerId, status, page, size);
    }
}
~~~

**An important choice:** with **Optional<UUID> customerId** and **Optional<ReservationStatus> status**, when a filter is absent, the service receives **Optional.empty()**. Do not write an "empty UUID string" into SQL or coerce to a fake sentinel value to represent an unfiltered condition.

### 6.3. Service with real SQL queries and boundary checks

To illustrate how `Optional` actually shapes the query, we use **NamedParameterJdbcTemplate** without mocking repositories. SQL is built dynamically based on present filters:

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class ReservationQueryService {

    private final NamedParameterJdbcTemplate jdbc;

    ReservationQueryService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private final RowMapper<ReservationView> mapper =
            (ResultSet rs, int rowNum) ->
                new ReservationView(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getObject("customer_id", UUID.class),
                    ReservationStatus.valueOf(rs.getString("status")),
                    rs.getObject(
                        "created_at",
                        java.time.OffsetDateTime.class
                    )
                );

    ReservationView findOne(UUID id) {
        List<ReservationView> rows = jdbc.query(
            """
            SELECT reservation_id, customer_id, status, created_at
            FROM reservations
            WHERE reservation_id = :id
            """,
            Map.of("id", id),
            mapper
        );

        return rows.stream().findFirst().orElseThrow(
            () -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Reservation not found"
            )
        );
    }

    ReservationPage search(
            Optional<UUID> customerId,
            Optional<ReservationStatus> status,
            int page,
            int size
    ) {
        if (page < 0 || size < 1 || size > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "page must be >= 0 and size must be between 1 and 100"
            );
        }

        StringBuilder sql = new StringBuilder("""
            SELECT reservation_id, customer_id, status, created_at
            FROM reservations
            WHERE 1 = 1
            """);
        MapSqlParameterSource parameters = new MapSqlParameterSource();

        customerId.ifPresent(id -> {
            sql.append(" AND customer_id = :customerId");
            parameters.addValue("customerId", id);
        });
        status.ifPresent(value -> {
            sql.append(" AND status = :status");
            parameters.addValue("status", value.name());
        });

        sql.append(
            " ORDER BY created_at DESC, reservation_id DESC"
            + " LIMIT :limit OFFSET :offset"
        );
        parameters.addValue("limit", size);
        parameters.addValue("offset", (long) page * size);

        List<ReservationView> rows =
            jdbc.query(sql.toString(), parameters, mapper);

        return new ReservationPage(rows, page, size);
    }
}
~~~

Notes:

- Avoid **(:customerId IS NULL OR customer_id = :customerId)** with an untyped null parameter, as some drivers/engines cannot infer the SQL type of a null expression. Dynamic query building cleanly separates **no filter** from **valid filter value**.
- SQL parameters are bound via **NamedParameterJdbcTemplate**, never concatenating user input into SQL strings, preventing SQL injection.
- The **created_at** column uses **TIMESTAMPTZ**; reading **OffsetDateTime** depends on driver support, assuming a compatible PostgreSQL JDBC driver here.
- Offset is computed as **(long) page * size** to prevent premature `int` overflow. If the product caps max page/offset, add an appropriate business limit.
- **ResponseStatusException** intentionally drives the status code; error JSON shape depends on Spring Boot error handling, so the test below checks status rather than assuming an undefined error JSON.

### 6.4. Why does pagination require deterministic ordering?

In databases, queries without **ORDER BY** guarantee no row order. Tests asserting "the first record must be r1" may pass locally and fail in CI or after index/migration changes.

Even with **ORDER BY created_at DESC**, rows sharing the same timestamp can swap positions. Adding the unique tie-breaker **reservation_id DESC** provides a consistent rule for testing pagination.

When data is concurrently modified while users page through results, **offset pagination** can duplicate or skip rows as the dataset shifts. If that matters for the business case, consider **cursor/keyset pagination** and write dedicated integration tests; this test only verifies the chosen offset pagination contract.

## 7. Integration test with JUnit, Spring TestContext, and Testcontainers

Goal: verify not only that **Spring MVC binds query/path parameters properly**, but also that **real PostgreSQL is queried** and returns the seeded data accurately. The example assumes an existing Spring Boot application with the controller/service from section 6, Spring JDBC, PostgreSQL driver, table-creating migrations, and JUnit/Testcontainers dependencies.

**This is an integration test template for an existing application**, not a standalone Java project runnable without an app, build script, and migrations.

### 7.1. Test configuration and fixtures

~~~java
import java.time.OffsetDateTime;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationQueryHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // By default JUnit Jupiter creates a new test class instance per method.
    // Each scenario owns unique IDs without sharing mutable DB fixtures.
    private final UUID customerA = UUID.randomUUID();
    private final UUID customerB = UUID.randomUUID();
    private final UUID r1 = UUID.randomUUID();
    private final UUID r2 = UUID.randomUUID();
    private final UUID r3 = UUID.randomUUID();

    private void insert(
            UUID id,
            UUID customerId,
            String status,
            String createdAt
    ) {
        jdbc.update("""
            INSERT INTO reservations(
                reservation_id, customer_id, status, created_at
            ) VALUES (?, ?, ?, ?)
            """,
            id,
            customerId,
            status,
            OffsetDateTime.parse(createdAt)
        );
    }

    @BeforeEach
    void seed() {
        insert(r1, customerA, "CONFIRMED", "2026-01-01T00:00:00Z");
        insert(r2, customerA, "CANCELLED", "2026-01-02T00:00:00Z");
        insert(r3, customerB, "CONFIRMED", "2026-01-03T00:00:00Z");
    }

    @AfterEach
    void clean() {
        // Delete only the rows created by this scenario.
        jdbc.update(
            "DELETE FROM reservations WHERE reservation_id IN (?, ?, ?)",
            r1, r2, r3
        );
    }

    @Test
    void validPathUuidFindsOneRealRow() throws Exception {
        mvc.perform(get("/v1/reservations/{reservationId}", r1))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reservationId")
                .value(r1.toString()))
            .andExpect(jsonPath("$.customerId")
                .value(customerA.toString()))
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }

    @Test
    void unknownButValidUuidIsNotFound() throws Exception {
        UUID unknown = UUID.randomUUID();

        mvc.perform(get("/v1/reservations/{reservationId}", unknown))
            .andExpect(status().isNotFound());
    }

    @Test
    void malformedPathUuidIsBadRequest() throws Exception {
        mvc.perform(get("/v1/reservations/{reservationId}", "bad-uuid"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void absentOptionalFiltersUseDefaultPaging() throws Exception {
        mvc.perform(get("/v1/reservations"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.size").value(20))
            .andExpect(jsonPath("$.items.length()").value(3))
            .andExpect(jsonPath("$.items[0].reservationId")
                .value(r3.toString()));
    }

    @Test
    void statusAndCustomerFilterConstrainRealQuery() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("customerId", customerA.toString())
                .param("status", "CONFIRMED"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items.length()").value(1))
            .andExpect(jsonPath("$.items[0].reservationId")
                .value(r1.toString()));
    }

    @Test
    void paginationUsesStableOrdering() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("page", "1")
                .param("size", "1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page").value(1))
            .andExpect(jsonPath("$.size").value(1))
            .andExpect(jsonPath("$.items.length()").value(1))
            .andExpect(jsonPath("$.items[0].reservationId")
                .value(r2.toString()));
    }

    @Test
    void invalidEnumIsRejectedAtHttpBinding() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("status", "UNKNOWN"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void negativePageIsRejectedBeforeDatabaseQuery() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("page", "-1"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void sizeZeroIsRejected() throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("size", "0"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void filterWithNoMatchesReturnsEmptyListNot404()
            throws Exception {
        mvc.perform(get("/v1/reservations")
                .param("customerId", UUID.randomUUID().toString()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items.length()").value(0));
    }
}
~~~

### 7.2. What do the tests prove?

| Test | Spring MVC boundary tested | Business/DB evidence |
|---|---|---|
| **validPathUuidFindsOneRealRow** | UUID path variable converted and bound | Retrieves the exact seeded reservation |
| **unknownButValidUuidIsNotFound** | Valid path → service query | Missing row → returns 404 |
| **malformedPathUuidIsBadRequest** | String → UUID conversion | Mistyped value rejected with 400 |
| **absentOptionalFiltersUseDefaultPaging** | Optional.empty + defaultValue | Result includes three rows; default page/size |
| **statusAndCustomerFilterConstrainRealQuery** | UUID/enum query binding | SQL returns the single row matching both filters |
| **paginationUsesStableOrdering** | page/size binding | LIMIT/OFFSET follows deterministic ORDER BY |
| **invalidEnumIsRejectedAtHttpBinding** | String → enum fails | Rejected without needing service query |
| **negativePageIsRejectedBeforeDatabaseQuery** | `int` bound; domain validation | Rejects negative OFFSET |
| **sizeZeroIsRejected** | Valid `int` out of range | Does not execute query with size=0 |
| **filterWithNoMatchesReturnsEmptyListNot404** | Valid query filter | No matching data → 200 and `items=[]` |

**Scope of evidence:** the test uses **MockMvc**, executing Spring MVC inside the test JVM. It does not open an HTTP/HTTPS socket, nor does it test proxies, TLS, or network topology. Still, exercising requests through the controller, service, and **real PostgreSQL Testcontainers** is an integration test across those components.

### 7.3. Why not use only `@WebMvcTest`?

With **@WebMvcTest(ReservationQueryController.class)** and a mock service, you can verify:

- Routing and **@PathVariable/@RequestParam** binding.
- Conversion to **UUID, enum, int**.
- HTTP status and error mapping at the web layer.
- Controller passing `Optional`/default values to the service.

Because the real service/repository does not run, the slice **cannot verify** dynamic SQL optional filtering, paging, database constraints, or real results. Since the goal of the integration test above is checking **the interaction between HTTP binding and SQL querying**, we choose a full Spring context + Testcontainers.

A well-structured suite uses both: many fast web slice tests for edge cases, plus a set of full integration tests for critical data paths. You do not need to spin up PostgreSQL for every conversion case already proven in a slice.

## 8. Designing thorough tests for optional parameters and unusual URLs

### 8.1. Decision table: `page` and `size` parameters

Suppose the contract defines `page` starting at 0, `size` within 1–100, and defaults when omitted:

| Request | Expectation | Reason |
|---|---|---|
| **/reservations** | 200, page=0, size=20 | Both query keys omitted |
| **?page=3&size=10** | 200, page=3, size=10 | Valid |
| **?page=0&size=1** | 200, at most one item | Valid lower bound |
| **?page=0&size=100** | 200, at most 100 items | Valid upper bound |
| **?page=0&size=101** | 400 | Exceeds size limit |
| **?page=-1** | 400 | Negative page |
| **?page=abc** | 400 | Cannot convert to int |
| **?page=2147483648** | 400 if exceeding int range | Conversion/range invalid |
| **?page=&size=** | 200, defaults to 0 and 20 under current setup | `defaultValue` applies to empty string |
| **?size=0** | 400 | Syntactically valid int, invalid domain |
| **?page=999999999&size=100** | 200 or controlled error per contract | Needs page/offset cap or DB handling large offsets |

**Note:** when `page` and `size` are `int`, Java can overflow on **page * size**. In the example service, offset uses **long**; this is a separate technical requirement alongside business bounds.

If the API defines excessively large page/size as a 400 error, add explicit validation rather than relying on a database SQL error. If the API allows very deep pages returning empty arrays, test that no timeouts or unhandled exceptions occur.

### 8.2. Unmatched path variable vs. missing query field

Suppose you have:

~~~java
@GetMapping
ReservationPage search(/* query params */) { /* ... */ }

@GetMapping("/{reservationId}")
ReservationView findOne(
        @PathVariable UUID reservationId) { /* ... */ }
~~~

Two requests:

~~~http
GET /v1/reservations
GET /v1/reservations/
~~~

may behave differently if the application distinguishes trailing slashes. When **no ID is provided**, the request will not "enter `findOne` with a null UUID" simply by declaring **required=false**. Route matching occurs before argument binding.

Another case:

~~~http
GET /v1/reservations/not-a-uuid
~~~

The path **has** a segment so it matches the route, yet UUID conversion fails. Thus the status is typically 400 rather than 404. This lets the API distinguish malformed input from a valid-looking ID that does not exist.

### 8.3. Duplicate query keys: decide in the contract, do not guess framework behavior

For an API permitting only **one status**, tests must decide whether the following request is rejected:

~~~http
GET /v1/reservations?status=CONFIRMED&status=CANCELLED
~~~

MockMvc can send repeated keys by passing multiple values:

~~~java
mvc.perform(get("/v1/reservations")
        .param("status", "CONFIRMED", "CANCELLED"));
~~~

This is only **request-building syntax**, not an assertion. If the contract chooses **400 on repetition**, add raw value-count checking as in section 4.6 and assert 400. If the contract chooses **multi-value support**, change the controller parameter to a collection with clear rules for ordering, deduplication, and SQL filtering.

With scalars like **Optional<ReservationStatus>**, do not assume Spring MVC automatically errors when two values share a key; converters and binders may not treat that as a duplicate error.

### 8.4. Case sensitivity and whitespace

Spring String-to-enum conversion typically relies on enum constant names and does not automatically guarantee accepting arbitrary casing:

~~~http
GET /v1/reservations?status=CONFIRMED
GET /v1/reservations?status=confirmed
GET /v1/reservations?status=%20CONFIRMED%20
~~~

In a strict contract, only exact **CONFIRMED** is accepted. If case-insensitivity or trimming whitespace is desired, define an explicit converter/normalization or parsing rule and test all three forms. Never rely on a converter in one version happening to trim or ignore case.

Similarly, if a path ID is a UUID, uppercase/lowercase hex digits are usually supported by parsers, yet verify if the contract mandates a canonical representation rather than using string formatting to infer resource validity.

## 9. Binding, validation, and exception handling at the web boundary

### 9.1. Which layers does an error pass through?

~~~mermaid
flowchart TD
    A[HTTP request] --> B{Route matches?}
    B -->|No| E404[404 per routing policy]
    B -->|Yes| C{Bind and convert?}
    C -->|No| E400[400 input/conversion]
    C -->|Yes| D{Value meets contract?}
    D -->|No| E422[400 or 422 per contract]
    D -->|Yes| S[Service and database]
    S --> F{Data found?}
    F -->|No| N[200 [] for list / 404 for detail]
    F -->|Yes| OK[200 and JSON]
~~~

Code **422** in the diagram is merely a **design option for semantic errors**, not the default of the example controller. The lesson's example uses **400** for range validation.

Spring MVC commonly raises exceptions such as:

- **MissingServletRequestParameterException** when a required parameter is missing.
- **MethodArgumentTypeMismatchException** or corresponding conversion error when a String cannot convert to UUID/enum/int.
- **MissingPathVariableException** if a required path variable is not supplied in the mapping setup.
- Method parameter, request body, or binding validation errors depending on annotations and framework version.
- **ResponseStatusException** when the controller/service explicitly chooses an HTTP status.

You do not need a test asserting exact internal exception class names in every case. For public APIs, prioritize asserting **status**, **error code**, **safe message**, and **no side effects** per contract. For deep diagnosis, you can inspect the resolved exception in MockMvc, but avoid coupling tests too tightly to internal implementation details unless required by the contract.

### 9.2. Exception handlers and consistent error format

In real systems, **@RestControllerAdvice** can standardize error bodies:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.server.ResponseStatusException;

record ApiError(String code, String message) {}

@RestControllerAdvice
class ApiErrorAdvice {
    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<ApiError> statusError(
            ResponseStatusException exception) {
        int status = exception.getStatusCode().value();
        String code = status == 404 ? "NOT_FOUND" : "INVALID_REQUEST";
        return ResponseEntity.status(exception.getStatusCode())
                .body(new ApiError(code, "Request could not be completed"));
    }
}
~~~

This is **a minimal example** handling only **ResponseStatusException** and omitting conversion, validation, and authorization errors. In production, design the remaining handlers for the same error contract, consider Spring **ProblemDetail** where appropriate, add logging and correlation IDs, and avoid leaking stack traces or database details in HTTP responses.

If you import this advice into the illustrative app, tests can assert **code=NOT_FOUND** when the service throws a 404 `ResponseStatusException`. However, do not assert an undefined error code for conversion errors.

### 9.3. Security can alter test outcomes

An API using Spring Security may reject a request in the filter chain **before** Spring MVC binds **@RequestParam** or **@PathVariable**. If a test for **?page=abc** receives **401/403**, do not conclude integer conversion is broken.

Prepare authentication/authorization and CSRF per the **actual API policy**; only then test binding. Read-only GET endpoints typically do not need CSRF tokens, yet authentication/authorization may still be mandatory.

A web slice test (**@WebMvcTest**) can mock users and run the loaded security configuration. Full integration tests over a real server must send valid credentials/test tokens matching the desired evidence level. Never disable all security just to force status 200 without stating the excluded scope.

## 10. When is real HTTP needed instead of only MockMvc?

**MockMvc** invokes the web stack inside the test process—great for verifying controller/service/repository when properly configured. Yet it opens no real network port and cannot verify full servlet container, gateway, or proxy behavior.

Scenarios calling for **@SpringBootTest(webEnvironment = RANDOM_PORT)** or an application container + real HTTP client:

- Forwarding query parameters through an API gateway/reverse proxy that rewrites URLs.
- Percent-encoding of paths containing special characters, encoded slashes, or proxy normalization.
- **Forwarded / X-Forwarded-*** headers affecting paths or absolute URLs.
- TLS, redirects, hostnames, ports, and out-of-JVM middleware.
- Real HTTP interaction between two services plus service discovery/DNS.
- Request size limits, network timeouts, connection pooling, or client retries.

### 10.1. Skeleton test with a real server

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ReservationRealHttpIT {
    @Autowired TestRestTemplate http;

    @Test
    void malformedPathIsRejectedThroughHttpSocket() {
        ResponseEntity<String> response =
            http.getForEntity(
                "/v1/reservations/not-a-uuid",
                String.class
            );
        assertEquals(400, response.getStatusCode().value());
    }
}
~~~

This is a **skeleton illustrating the real HTTP path**; when the project enables security, pass matching credentials, and when real PostgreSQL is needed, configure the database container and fixtures. Testing the HTTP socket of **one Spring Boot application** does not equate to testing a separate gateway or service if that gateway/service is absent from the test topology.

### 10.2. Why matching status codes alone do not prove networking

Two tests may both return **400** on an invalid path UUID:

- MockMvc test: proves `HandlerMapping` and Spring conversion/exception handling inside the app.
- Real HTTP test: adds proof that the real server accepted the request and dispatched it to Spring MVC.

To prove gateway routing or URI encoding across a proxy, place a real proxy in the test path; calling the app's random port directly is not enough.

## 11. Fixtures, transactions, and isolation for query tests

GET endpoints are mostly read-only by contract, yet fixtures must still guarantee deterministic initial state. With real PostgreSQL:

1. Generate unique **reservationId/customerId** per test.
2. Seed rows with deliberate statuses and timestamps.
3. Call GET through the integration path under test.
4. Assert response JSON and reconcile filter/pagination data.
5. Clean up only rows created by the test, even if assertions fail.

In section 7's example, each test seeds three rows and deletes them by its own IDs. **@AfterEach** handles routine fixture cleanup, though it is not absolute if a process aborts abruptly; dedicated test environments/container resets still require clear lifecycle policies.

### 11.1. Dedicated test DB still requires state management

**Testcontainers** provisions real PostgreSQL in a container for the test scope. If the container is shared across methods or test classes, data **does not vanish automatically after each method**. Options include:

- Unique IDs and explicit cleanup.
- Separate schemas/databases per run or test group when stronger isolation is needed.
- Transaction rollback when appropriate for the real scope; never use rollback to dodge commit verification when commits are the goal.
- Container lifecycles aligned with Spring TestContext caching; prevent cached datasource contexts from pointing to a prior class's stopped container.

**@DirtiesContext** only tells Spring to evict the `ApplicationContext`; it **does not** delete PostgreSQL rows or Kafka messages. When a test fails due to leftover DB rows, clean the **DB**, do not evict the context unnecessarily.

### 11.2. Data isolation is not concurrency testing

For **independent** tests, each gets its own `customerId`/`reservationId`. For scenarios testing **two clients querying concurrently**, they may intentionally share fixtures, provided contention conditions are genuinely exercised and other tests do not interfere.

For search APIs, paginating over **actively mutated** data reflects isolation-level semantics; if that matters to the business, write dedicated tests with two transactions/connections and clear assertions. Do not take a sequential GET over three static rows as proof of isolation under concurrent writes.

### 11.3. When queries depend on Kafka or external APIs

A GET endpoint may read projections materialized by a Kafka consumer. In that case, tests must:

- Seed initial source and target projection states per business rules.
- Publish events to a real broker and wait until the consumer reaches an observable state.
- Then call GET with optional filters/paths to verify the projection updated.
- Confirm the event was processed rather than seeing an immediate empty result and falsely concluding 404.

If a test only needs to verify binding/query parameters, you can seed the projection DB directly **without** starting Kafka. Remember to describe it as **component integration** of HTTP + database, not a Kafka end-to-end test.

## 12. Common bug checklist when implementing query/path endpoints

| Symptom | Likely cause | Fix |
|---|---|---|
| **404 on /reservations/** while /reservations works | Differing trailing-slash matching config | Use published routes or explicitly configure/test both |
| **400 on unexpected uppercase/lowercase path ID** | Converter/format differs from contract | Check UUID parsing and encoding |
| **404 instead of 400 on missing segment** | Handler not routed, so conversion never runs | Separate route-matching tests from type-conversion tests |
| **400 when optional query is absent** | `@RequestParam` defaults to required | Use `Optional` or `required=false` when truly optional |
| **status=UNKNOWN breaks test** | Enum converter rejects value | Assert 400; do not assume service logic runs |
| **?status= treated as no filter** | Optional/converter blurs empty vs. absent | Define contract, inspect raw values if needed |
| **?size= does not error** | `defaultValue` accepts empty string | Bind/check raw value when contract demands rejection |
| **page=-1 causes SQL/500 error** | Missing range validation before query | Guard page/size, return controlled 400 |
| **Query returns right count in wrong order** | Missing `ORDER BY` or tie-breaker | Specify deterministic sort and test paging |
| **Sending status twice raises no error** | Scalar binding does not guarantee duplicate detection | Inspect raw query values or use `List` intentionally |
| **Request returns 403 before validation** | Security/CSRF blocks before controller | Supply proper authentication and policy |
| **MockMvc green, fails through proxy** | Different network/encoding environment | Add real HTTP tests through a real proxy |
| **Test reads stale DB or hits key collision** | Unisolated fixtures / missing cleanup | Unique UUIDs and accurate cleanup |
| **Second test class gets connection refused** | Context cache points to stopped container | Align context/container lifecycles or refresh context appropriately |

## 13. Practical exercises

### Exercise A — Product lookup API

Design an API:

~~~http
GET /v1/products/{productId}
GET /v1/products?category=BOOK&minPrice=100&page=0&size=20
~~~

Requirements:

1. **productId** is a required UUID.
2. **category** is an optional enum; if absent, do not filter.
3. **minPrice** is optional and must be non-negative when present.
4. **page** defaults to 0; **size** defaults to 20 and is bounded 1–100.
5. GET detail with invalid UUID returns 400; valid UUID with no data returns 404.
6. GET list with no matches returns **200** with an empty list.

Write the controller signatures using **@PathVariable**, **@RequestParam**, **Optional<T>**, and range checking. Design at least **eight** MockMvc cases covering: valid, absent, blank, invalid enum, malformed UUID, out-of-range price, default size, and empty result.

### Exercise B — Distinguishing absent vs. empty query parameters

Product specification:

- **Omitting status** returns all items.
- **?status=** must return **400 EMPTY_STATUS**.
- **?status=CONFIRMED** filters properly.
- **status appearing twice** must return **400 DUPLICATE_STATUS**.

Explain why accepting **Optional<ReservationStatus>** alone is insufficient to prove this contract. Propose a method using raw query parameter values to detect occurrence count and empty strings before parsing enums and calling the service.

**Checkpoint:** separate absent (key missing) from present-but-empty (key with empty string), and ensure enum parser errors do not mask duplicate-key errors prioritized by the contract.

### Exercise C — Spot the flaws in an integration test

A test relies on existing staging data:

~~~java
mvc.perform(get("/v1/reservations")
        .param("status", "CONFIRMED"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.items[0].status")
        .value("CONFIRMED"));
~~~

Identify at least four flaws: uncontrolled fixtures, unknown number of filtered rows, relying on index 0 without knowing sort order, not verifying other statuses are excluded, and no isolation from previous runs. Rewrite it using **PostgreSQL Testcontainers**, seeding three rows with unique UUIDs, checking filter output, and cleaning up.

### Exercise D — When is real HTTP needed?

An API uses a business key containing **/** and sits behind a gateway. A MockMvc test with an encoded path appears to pass, yet staging returns 404. Build a three-layer test plan covering:

1. **Spring MVC routing/binding** with MockMvc.
2. **HTTP server/servlet container** on `RANDOM_PORT`.
3. **Real gateway/reverse proxy** and URL normalization, percent-encoding, and security rules.

Explain why you should not hastily enable encoded slashes in production without evaluating security risks and proxy compatibility.

## 14. Checklist before adding tests to CI

- [ ] Clearly distinguishes **path variables** (route identity) from **query parameters** (filtering/tuning).
- [ ] For required path IDs, separately tests **valid UUID with row**, **valid UUID without row**, **malformed UUID**, and **missing segment**.
- [ ] Does not expect **@PathVariable(required=false)** to make a `/{id}` route match paths without an ID.
- [ ] For optional parameters, makes an explicit choice between **Optional<T>**, **required=false**, and **defaultValue**.
- [ ] Has a contract for query keys that are **absent**, **empty**, **blank**, **invalid**, **repeated**, and multi-valued.
- [ ] Does not confuse the literal string **"null"** in queries with JSON `null`.
- [ ] Enums/UUIDs/dates/numbers convert per published rules; invalid types return controlled errors.
- [ ] `page`/`size` have defaults, range bounds, and overflow/offset checks where appropriate.
- [ ] Deterministic sorting before asserting pagination; never depends on arbitrary database ordering.
- [ ] SQL uses parameter binding; query inputs are never concatenated into SQL.
- [ ] Controller/service returns **200 []** vs. **404** honoring the list/detail contract distinction.
- [ ] With security enabled, tests pass required authentication/authorization before drawing conclusions about validation.
- [ ] Web slice tests check routing/binding; full integration tests use real PostgreSQL for key filters/queries/transactions.
- [ ] Testcontainers datasource and Spring TestContext lifecycles are aligned; ports are never hardcoded.
- [ ] Fixtures use unique business keys, intentional seeding, FK-safe cleanup, and async awareness.
- [ ] Never claims gateway/network verification from a MockMvc-only test.
- [ ] Real HTTP tests exist when encoding, reverse proxies, TLS, or cross-service interactions are in scope.
- [ ] CI runs the JUnit/Gradle suite accurately, collects reports/logs, and fails on unmet assertions.

**Key takeaway:** **@PathVariable** identifies resources via URL structure; **@RequestParam** expresses query options; and **Optional**, **required**, and **defaultValue** govern behavior when input is omitted. Solid integration tests do not stop at verifying the controller received parameters: they prove **HTTP contracts, conversion, validation, and real data queries** work together accurately, while respecting the limits of MockMvc, transactions, fixtures, and CI environments.
