# Testing Serialization, Deserialization, and DTO Mapping

## 1. Why Is a Data Contract a Critical Integration Boundary?

An enrollment request sent from a web application to Spring Boot can have syntactically valid JSON and still violate the contract: the `courseId` field is renamed to `course_id`, the start date is misinterpreted across time zones, a `null` value is treated as "not sent", or a mapper accidentally assigns `learnerId` to `courseId`. The service layer may work properly when given Java objects constructed manually by unit tests, yet the real application still fails when data crosses HTTP, the database, or a message broker.

In integration testing, **data must pass through the exact transformation steps that production performs**:

1. **Serialization**: converting an object/event into a transport or storage representation, such as Java object → JSON.
2. **Deserialization**: reading that representation back into an object, such as JSON body → Java request DTO.
3. **DTO mapping**: converting between models at boundaries, for example `CreateEnrollmentRequest` → `EnrollmentCommand` → domain entity → `EnrollmentResponse`.
4. **Validation and contract enforcement**: checking constraints on required fields, data types, valid values, schema versions, and business invariants.

A test that only calls `service.enroll(new EnrollmentCommand(...))` directly can prove business logic, yet **bypasses the JSON decoder, controller binding, and DTO mapper**. Conversely, a standalone test using an `ObjectMapper` can prove JSON conversion, yet **does not prove that mapping to the service and PostgreSQL is correct**. They are complementary pieces of evidence, not substitutes for each other.

This lesson belongs to the **Data and Contracts** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module's objective is to design integration tests that verify real interactions across **APIs, services, databases, messaging, and external dependencies**, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep test suites stable on CI.

### Learning Outcomes

After this lesson, you will be able to:

- Build a test matrix for JSON serialization, deserialization, validation, and DTO mapping.
- Distinguish `400 Bad Request` errors caused by JSON parsing, validation errors, and business errors after mapping.
- Write `@JsonTest`, `@WebMvcTest`, and `@SpringBootTest` according to their appropriate scope.
- Verify DTO–command–domain–response mapping using data capable of catching swapped fields, dropped fields, and wrong enums.
- Use PostgreSQL Testcontainers to verify that values from JSON are actually persisted accurately through the API and service.
- Verify Kafka/outbox event contracts along with version compatibility, time, and decimal rules.
- Design independent fixtures, transactions, oracles, and CI tests that do not produce "false greens" due to round-trips or mocks.

## 2. Four Data Models Typically Appearing in a Request

Consider the learner enrollment flow:

```mermaid
flowchart LR
    A["HTTP JSON<br/>wire format"] -->|Deserialization| B["CreateEnrollmentRequest<br/>transport DTO"]
    B -->|Validation| C["Valid DTO"]
    C -->|DTO mapping| D["EnrollmentCommand<br/>application input"]
    D -->|Business rules| E["Enrollment / Entity<br/>domain + persistence"]
    E -->|Database mapping| F[("PostgreSQL")]
    E -->|Response mapping| G["EnrollmentResponse<br/>transport DTO"]
    G -->|Serialization| H["HTTP JSON response"]
    E -->|Event mapping| I["EnrollmentCreatedEvent"]
    I -->|Serialization| J["Outbox JSON / Kafka record"]
```

| Model Type | Who Owns It? | Example Data | What Must Be Protected |
| --- | --- | --- | --- |
| **Wire format** | Contract with API consumer/producer | JSON keys `learnerId`, `startsOn` | Field names, types, date formatting, nullability |
| **Request/response DTO** | HTTP adapter | `CreateEnrollmentRequest`, `EnrollmentResponse` | No internal fields exposed, no public fields omitted |
| **Command/domain model** | Application and domain | `EnrollmentCommand`, `EnrollmentStatus` | Business invariants, accepted IDs, ownership |
| **Persistence model** | Repository and DB schema | Entity `EnrollmentEntity`, column `course_id` | Foreign keys, constraints, precision, DB mapping |
| **Event contract** | Producer/consumer message | `EnrollmentCreatedEvent` | Event name, version, key, payload, backward compatibility |

**Do not merge these types just because they all contain `learnerId`.** An entity may hold `internalAuditState` or `version` that a public response must not emit. A request should not allow the client to set `id`, `createdAt`, or `status=APPROVED` when business rules only allow the service to decide those values.

### Where Failures Are Detected

| Failure Point | Symptom | Appropriate Test |
| --- | --- | --- |
| Incorrect JSON key/format | Client cannot read body; field is ignored | `@JsonTest` and HTTP contract test |
| Request JSON fails to bind to DTO | `400`; missing/null/type mismatch | `MockMvc` with real JSON |
| DTO maps to command incorrectly | Service receives wrong learner/course | Mapper test + API-to-DB test |
| Entity saves to wrong column | DB holds another user's course ID | PostgreSQL Testcontainers + independent query |
| Entity maps response incorrectly | `201` but body returns different ID/status from DB | HTTP response + JDBC oracle |
| Incompatible event JSON | Consumer fails to deserialize or misinterprets payload | Event contract test + Kafka integration |

## 3. Defining a Testable JSON Contract

Suppose the `POST /api/enrollments` API accepts:

```json
{
  "learnerId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "startsOn": "2027-03-01"
}
```

Upon successful creation, the API returns `201 Created` with the illustrative body:

```json
{
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "status": "ACTIVE",
  "createdAt": "2027-02-28T09:15:30Z"
}
```

Contract explanation:

- `learnerId` and `courseId`: UUID, required; values must reference existing entities.
- `startsOn`: **calendar date** in ISO `yyyy-MM-dd` format, not a timestamp; rules on valid dates relative to the present belong to business validation.
- `enrollmentId`: server-generated ID, not accepted from the request.
- `status`: a value from the public enum set, e.g., `ACTIVE`; does not directly expose all internal states.
- `createdAt`: an instant with a defined offset, e.g., UTC `Z`; not a local time string lacking a time zone.

The example information is anchored to a future date purely to illustrate formatting; production tests should use a controllable `Clock` instead of assuming a fixed "today".

### 3.1. Java DTOs Using Records and Bean Validation

```java
import java.time.LocalDate;
import java.util.UUID;
import jakarta.validation.constraints.NotNull;

public record CreateEnrollmentRequest(
    @NotNull UUID learnerId,
    @NotNull UUID courseId,
    @NotNull LocalDate startsOn
) {}

public record EnrollmentResponse(
    UUID enrollmentId,
    EnrollmentStatus status,
    java.time.Instant createdAt
) {}
```

The example assumes Java and Spring Boot versions that support records, Bean Validation, and appropriate Jackson/JSON configuration. `@NotNull` checks **values after binding**; it does not automatically verify whether the learner actually exists or is already enrolled.

In the controller, Bean Validation must be enabled, for example:

```java
@RestController
@RequestMapping("/api/enrollments")
class EnrollmentController {
    private final EnrollmentUseCase useCase;
    private final EnrollmentDtoMapper mapper;

    EnrollmentController(EnrollmentUseCase useCase,
                         EnrollmentDtoMapper mapper) {
        this.useCase = useCase;
        this.mapper = mapper;
    }

    @PostMapping
    ResponseEntity<EnrollmentResponse> create(
            @Valid @RequestBody CreateEnrollmentRequest request) {
        EnrollmentCommand command = mapper.toCommand(request);
        EnrollmentEntity saved = useCase.enroll(command);
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(mapper.toResponse(saved));
    }
}
```

The types `EnrollmentUseCase`, `EnrollmentDtoMapper`, `EnrollmentEntity`, and exception mapping are components of the hypothetical application. Security and controller advice must be configured according to the contract. The code snippet clarifies the `JSON → DTO → command → entity → response DTO → JSON` chain.

## 4. Serialization: Java Objects to Contract-Compliant JSON

**Serialization** is not merely "Jackson writing a string". It determines the data consumers will see: field names, brackets, enums, precision, time zones, `null` representation, date formatting, and exposed fields.

Example with the response DTO:

```java
EnrollmentResponse response = new EnrollmentResponse(
    UUID.fromString("33333333-3333-4333-8333-333333333333"),
    EnrollmentStatus.ACTIVE,
    Instant.parse("2027-02-28T09:15:30Z")
);

String body = objectMapper.writeValueAsString(response);
```

**Important note on ObjectMapper:** use the `ObjectMapper` bean configured by Spring Boot in the application if the goal is the actual contract. `new ObjectMapper()` may lack `java.time` support or have different enum/null/property naming policies; a test using a standalone mapper can easily pass while the real HTTP response is wrong.

### Properties to Assert

| Property | Expected Example | Typical Bug |
| --- | --- | --- |
| Field name | `enrollmentId` | Code changed to `id` without updating contract |
| UUID | UUID string with exact value | Mapper generates new ID or pulls wrong ID |
| Enum | `"ACTIVE"` | Serializes ordinal `1` or enum renamed accidentally |
| Instant | `"2027-02-28T09:15:30Z"` | Numeric timestamp, inconsistent local time zone |
| Numeric precision | `"price": 120000.50` per JSON number contract | Using `double` causes precision loss |
| Null/absence | Per contract policy | Required field dropped due to `NON_NULL` |
| Field privacy | No `internalNote`, `passwordHash` | Returning raw entity leaks internal state |
| Field compatibility | New version preserves old field names/types or provides migration | Old consumer cannot parse payload |

### Testing with Spring Boot's JSON Configuration

A focused slice test for JSON:

```java
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.json.JsonTest;
import org.springframework.boot.test.json.JacksonTester;

import static org.assertj.core.api.Assertions.assertThat;

@JsonTest
class EnrollmentResponseJsonTest {
    @Autowired
    private JacksonTester<EnrollmentResponse> json;

    @Test
    void writesPublicFieldsWithIsoInstant() throws Exception {
        EnrollmentResponse response = new EnrollmentResponse(
            UUID.fromString("33333333-3333-4333-8333-333333333333"),
            EnrollmentStatus.ACTIVE,
            Instant.parse("2027-02-28T09:15:30Z")
        );

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.enrollmentId")
            .isEqualTo("33333333-3333-4333-8333-333333333333");

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.status")
            .isEqualTo("ACTIVE");

        assertThat(json.write(response))
            .extractingJsonPathStringValue("$.createdAt")
            .isEqualTo("2027-02-28T09:15:30Z");
    }
}
```

This is a pattern for the Spring Boot ecosystem using the corresponding Jackson tester API; different major Spring Boot versions may change the supported classes/JSON mappers. What matters is using the **JSON configuration actually loaded by the test slice**, and having an HTTP integration test running the real controller to ensure the full context configuration does not differ unexpectedly.

`@JsonTest` verifies the **JSON layer within its context**. It does not prove that the controller returns the right status, that mapping to the domain is correct, or that data is committed.

## 5. Deserialization: Valid JSON Does Not Mean a Valid DTO

**Deserialization** converts bytes/JSON into `CreateEnrollmentRequest`. There are several failure types:

- Malformed JSON syntax, such as missing braces.
- Wrong or missing field names.
- Wrong types: `learnerId` is an object instead of a UUID string, `startsOn` is a number.
- Unparseable strings: `"not-a-uuid"`.
- Invalid or nonexistent dates: `"2027-02-30"`.
- `null` value in a required field.
- Extra fields disallowed by the contract or current configuration.

### Typical Case Matrix

| Input JSON | Expectation in Illustrative API | Failure/Check Layer |
| --- | --- | --- |
| Valid UUIDs and date | Binds DTO, passes `@Valid`, reaches service | Valid shape |
| `"learnerId":"abc"` | `400` | JSON UUID deserialization |
| Missing `courseId` | `400` if `@NotNull` is enabled | Bean Validation |
| `"courseId":null` | `400` with `@NotNull` | Bean Validation |
| `"startsOn":"2027-02-30"` | `400` | Date parsing |
| `"startsOn":"2027-03-01T00:00:00Z"` | `400` if DTO expects ISO date `LocalDate` | Type/semantic mismatch |
| `"unknownField":"x"` | Depends on unknown-fields policy | Jackson config |
| Valid UUIDs but learner does not exist | Business error per contract, e.g., `404` or `422` | Service/repository |
| Two valid UUID fields swapped | May pass deserializer; mapping/contract is wrong | Mapper + integration oracle |

**Crucial distinction:** deserialization errors usually occur **before** the controller receives the DTO, whereas Bean Validation runs after binding succeeds and `@Valid` is enabled. Business validation errors occur after the DTO has entered the application use case. Tests may only require `400`, but when behavior needs to be distinguished, error messages should be checked and no side effects should be verified.

### Unknown Fields and Duplicate JSON Keys

Do not assume Spring Boot/Jackson will reject or ignore unknown fields by default across all versions/configurations. For instance, `FAIL_ON_UNKNOWN_PROPERTIES` may be altered by auto-configuration or customization. If the contract requires a **strict** schema, configure it explicitly and write a test.

Similarly, JSON with two identical keys may be handled by the parser according to its own rules; if the contract requires rejecting duplicate keys to avoid ambiguity (especially for sensitive data), the corresponding duplicate check must be enabled and verified by a test. **Never assume the parser defaults to strict.**

## 6. DTO Mapping: Translating Data Meaning, Not Just Copying Field Names

A correctly deserialized DTO can still be mapped wrongly:

```java
// Intentionally wrong anti-pattern:
EnrollmentCommand command = new EnrollmentCommand(
    request.courseId(),     // Wrong position for learnerId
    request.learnerId(),    // Wrong position for courseId
    request.startsOn()
);
```

If unit tests always use the same UUID for both learner and course, this bug will go undetected. **Fixtures must have clearly distinguishable values** across fields that could be swapped.

### 6.1. Command Model and Manual Mapper

```java
public record EnrollmentCommand(
    UUID learnerId,
    UUID courseId,
    LocalDate startsOn
) {}

@Component
class EnrollmentDtoMapper {
    EnrollmentCommand toCommand(CreateEnrollmentRequest request) {
        return new EnrollmentCommand(
            request.learnerId(),
            request.courseId(),
            request.startsOn()
        );
    }

    EnrollmentResponse toResponse(EnrollmentEntity saved) {
        return new EnrollmentResponse(
            saved.getId(),
            saved.getStatus(),
            saved.getCreatedAt()
        );
    }
}
```

This pattern illustrates the mapper bean as a real component of the application context. The entity exposes getters per the assumed contract. When the business model changes, the mapper is where changes must be reviewed to keep the API contract stable.

**Do not** map internal fields like `isAdmin`, `approvedBy`, or `status` from the request if they must be determined by the service. A mass assignment issue can turn untrusted input into privileged state if a request is mapped directly onto an entity.

### 6.2. Code-Generated Mapper Using MapStruct

With MapStruct, you can declare:

```java
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;
import org.mapstruct.ReportingPolicy;

@Mapper(
    componentModel = "spring",
    unmappedTargetPolicy = ReportingPolicy.ERROR
)
interface EnrollmentDtoMapper {
    EnrollmentCommand toCommand(CreateEnrollmentRequest request);

    @Mapping(target = "enrollmentId", source = "id")
    EnrollmentResponse toResponse(EnrollmentEntity saved);
}
```

This example is **an alternative to the manual mapper**; do not put two identically named implementations into the same codebase. For the `id → enrollmentId` mapping, mismatched names must be specified explicitly. `ReportingPolicy.ERROR` helps fail compilation when a **target property** is unmapped, yet does not automatically catch every semantic error, dropped source data, or field-assignment privilege violation.

MapStruct requires the annotation processor dependency, entity types with valid accessors, and a version compatible with the compiler/build tool. Do not rely on auto-mapping if two fields share the same type but carry different meanings.

### 6.3. Mapper Unit Tests Are Still Necessary

```java
@Test
void mapsDistinctIdentifiersAndDateWithoutSwapping() {
    UUID learnerId = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");
    UUID courseId = UUID.fromString(
        "22222222-2222-4222-8222-222222222222");
    LocalDate startsOn = LocalDate.of(2027, 3, 1);

    CreateEnrollmentRequest request =
        new CreateEnrollmentRequest(learnerId, courseId, startsOn);

    EnrollmentCommand command = mapper.toCommand(request);

    assertThat(command.learnerId()).isEqualTo(learnerId);
    assertThat(command.courseId()).isEqualTo(courseId);
    assertThat(command.startsOn()).isEqualTo(startsOn);
}
```

This test assumes `mapper` is the implementation under test. It verifies mapping logic, but does not yet prove that MVC deserialization invokes that mapper or that PostgreSQL stores the right values. An additional integration test covering the entire path is needed.

## 7. Data Constraints: Where and Why Should Validation Live?

Distinguish at least three layers of rules:

| Rule Layer | Examples | Where It Should Be Checked |
| --- | --- | --- |
| **Syntax/type** | Parseable JSON, UUID string, ISO date | Jackson/deserializer |
| **Input shape** | Non-null, string length, pattern, numeric bounds | Bean Validation with `@Valid` |
| **Business rules** | Course is open, learner exists, not yet enrolled, authorized | Service/domain, repository/constraint where needed |

Putting all business rules into DTO annotations bloats controllers and makes them hard to reuse from Kafka/CLI. Conversely, skipping validation at the API boundary forces the service to handle malformed, unmappable input types.

### Missing and Null Are Not Always the Same

With a record DTO having `@NotNull` fields, both a missing JSON field and a field with `null` may result in a null property rejected by `@Valid`. However, for partial update APIs (`PATCH`), **absence** may mean "keep unchanged", whereas `null` means "clear value". If the contract needs to distinguish those two cases, design the DTO/JSON node or wrapper to express presence explicitly; do not use an ordinary nullable field and assume they can be told apart.

### Default Values Must Not Mask Missing Inputs

A mapper that assigns `startsOn = LocalDate.now()` when the request omits a required field can cause tests to pass even though the client violated the schema. Only apply defaults when permitted by the contract, and ensure time comes from a controllable `Clock`, especially in tests running across time zones or midnight.

## 8. Writing Deserialization Tests at the HTTP Boundary with MockMvc

A `@JsonTest` checks Jackson configuration in the JSON slice, but to verify that **Spring MVC reads real requests and applies validation**, use `MockMvc`.

Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(EnrollmentController.class)
class CreateEnrollmentRequestWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean EnrollmentUseCase useCase;
    @MockitoBean EnrollmentDtoMapper mapper;

    @Test
    void invalidUuidNeverReachesUseCase() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId": "not-a-uuid",
                      "courseId": "22222222-2222-4222-8222-222222222222",
                      "startsOn": "2027-03-01"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase, mapper);
    }

    @Test
    void missingCourseIdFailsBeanValidation() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId": "11111111-1111-4111-8111-111111111111",
                      "startsOn": "2027-03-01"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase, mapper);
    }
}
```

This assumes Spring Framework 6.2+ with `@MockitoBean`; older Spring Boot projects may use `@MockBean` depending on version. If the application enables Spring Security/CSRF, appropriate authentication/CSRF must be configured, otherwise the request may be blocked before the deserializer runs. For APIs with different controller validation or custom exception handlers, status/error bodies must follow the actual contract.

In a web slice, the mapper and service can be mocked **because the goal is solely deserialization and validation**. However, **do not** conclude from this test that DTO-to-command mapping is verified. Proving that requires a mapper test or full-context integration.

### Testing Content Type

Do not test only the body. An endpoint accepting JSON should also be tested with:

- `Content-Type: application/json` and a valid body.
- Missing/unsupported media type per contract (`415` may occur for unsupported content types).
- `Accept` and response media type if API consumers depend on them.
- Unicode character encoding, e.g., Vietnamese course names without garbled diacritics.

The actual status depends on request mappings and converters. Do not hardcode one code and assume every Spring application behaves identically.

## 9. "Round-Trip Tests" Are Useful but Have a Self-Validation Trap

A familiar test pattern:

```java
String json = objectMapper.writeValueAsString(dto);
CreateEnrollmentRequest decoded =
    objectMapper.readValue(json, CreateEnrollmentRequest.class);

assertThat(decoded).isEqualTo(dto);
```

This proves that **the encoder and decoder are compatible with each other under the same test configuration**. However, if both mistakenly use the key `course_id` while the external contract requires `courseId`, the round-trip still passes.

### Three Complementary Oracle Layers

1. **Independent golden JSON**: JSON literal/fixture authored from contract documentation, not generated by the mapper under test.
2. **Field-by-field assertions**: verifying each important field using distinct values, rather than just object equality.
3. **Boundary integration**: sending JSON through MVC and asserting persisted data/response output; for Kafka, producing/consuming through a real broker.

Example:

```java
String consumerContractJson = """
    {
      "learnerId": "11111111-1111-4111-8111-111111111111",
      "courseId": "22222222-2222-4222-8222-222222222222",
      "startsOn": "2027-03-01"
    }
    """;

CreateEnrollmentRequest decoded = objectMapper.readValue(
    consumerContractJson,
    CreateEnrollmentRequest.class
);

assertThat(decoded.learnerId()).isNotEqualTo(decoded.courseId());
assertThat(decoded.startsOn()).isEqualTo(LocalDate.of(2027, 3, 1));
```

Golden JSON still requires version control/ownership as a contract artifact; if a developer alters the JSON literal to match buggy code without reviewing the contract, the test also loses its ability to detect regressions.

## 10. Schema Compatibility When Renaming or Adding Fields

An integrated system often has multiple consumers that are not deployed simultaneously. For example, the initial version uses:

```json
{
  "schemaVersion": 1,
  "eventId": "event-001",
  "enrollmentId": "33333333-3333-4333-8333-333333333333"
}
```

A new version wants to add `courseId`:

```json
{
  "schemaVersion": 2,
  "eventId": "event-001",
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "courseId": "22222222-2222-4222-8222-222222222222"
}
```

**Adding a field** is not inherently compatible: old consumers might reject unknown fields, or adding a required field to a new consumer might cause old events to fail deserialization. Policies must be determined:

- Does the new producer still emit payloads that old consumers can read?
- Can the new consumer read events stored from older versions in the broker/outbox?
- Does the new field have sensible optionality/defaults, or is a schema migration needed?
- Does renaming, changing the type, or changing the meaning of a field require a new version or conversion adapter?
- Is there a schema registry/contract test between producer and consumer if using Avro, Protobuf, or JSON Schema?

### Compatibility Matrix

| Change | Risk | Required Test |
| --- | --- | --- |
| Add optional field | Strict consumer may reject | Old consumer reading new payload |
| Add required field | Old event/JSON lacks value | New consumer reading old payload per policy |
| Rename `courseId` → `course_id` | Desynchronized mapping | Old and new golden JSON, migration/alias if needed |
| Add `WAITLISTED` to enum | Old consumer does not recognize value | Unknown enum/compatibility test |
| `LocalDate` → `Instant` | Changes calendar date meaning to instant | Time zone, round-trip, and contract tests |
| `int` → `String` | Type change causes parser failure | Cross-version deserialization |
| Remove field | Old consumer may depend on it | Consumer-driven contract test |
| Change field meaning while keeping name | Data-type tests still pass | Business scenario/semantic assertion |

With Jackson JSON, you can configure aliases/unknown-property policies, but **do not globally enable ignoring unknown properties on every DTO** just to make all tests pass; relaxation strategies must be based on contracts and data safety requirements.

## 11. Data Types Prone to Incorrect Transformation

### 11.1. UUIDs and Same-Type Identifiers

`learnerId` and `courseId` are both UUIDs; the compiler cannot catch swapped fields. Tests should use **distinct IDs**, asserting each field in the command, database, and event.

If the domain requires strong distinction, dedicated value objects (`LearnerId`, `CourseId`) can be used at the domain layer. The DTO can still accept UUID strings and map explicitly to value objects.

### 11.2. Decimals and Monetary Values

For tuition fees, use `BigDecimal` instead of `double` when decimal precision is needed. Specify clearly:

- Are JSON numbers or strings accepted?
- Are negative numbers allowed, and what precision/scale is expected?
- Use `BigDecimal.compareTo()` or check exact scale?
- Does the PostgreSQL column have sufficient precision/scale?

Example assertion:

```java
BigDecimal expected = new BigDecimal("120000.50");
BigDecimal decoded = new BigDecimal("120000.50");
assertThat(decoded.compareTo(expected)).isZero();
```

This only illustrates value comparison; real integration tests need JSON input, DTO/mapper, PostgreSQL `NUMERIC`, and response assertions to catch truncation or lost digits across the system.

### 11.3. Calendar Dates, Instants, and Time Zones

| Type | Meaning | JSON Example |
| --- | --- | --- |
| `LocalDate` | A calendar date, no time zone | `"2027-03-01"` |
| `Instant` | A point on the UTC timeline | `"2027-02-28T09:15:30Z"` |
| `OffsetDateTime` | Date-time with an offset | `"2027-02-28T16:15:30+07:00"` |
| `LocalDateTime` | Date-time without offset | Ambiguous across multi-time-zone systems |

Do not convert `LocalDate` into `Instant` by implicitly taking midnight in the CI machine's local time zone. If business logic genuinely requires a "course start date", store it as a calendar date or specify the conversion time zone explicitly. If it represents "when the event occurred", use `Instant` and test UTC/offset serialization.

### 11.4. Enums

A domain enum may have internal states that must not be exposed over the API. If the API only supports `ACTIVE` and `CANCELLED`, a mapper returning `EnrollmentStatus.INTERNAL_RETRY` directly can break consumers. Map explicitly from internal enums to public representations and test disallowed values.

Avoid serializing enums by ordinal unless the contract truly defines stable numeric codes; inserting an enum member shifts ordinals.

### 11.5. Unicode Text and Nulls

Course titles like `"Kiểm thử tích hợp – nâng cao"` must preserve Unicode through JSON, DTO, database, and response. Simple ASCII assertions fail to catch encoding bugs. Include at least one fixture with Vietnamese diacritics or domain-relevant special characters.

For `null`, distinguish between: nullable fields, absent optional fields, and non-null fields. A JSON serializer may be configured to omit nulls; tests must assert according to the actual consumer contract rather than enforcing local defaults.

## 12. API-to-PostgreSQL Integration Test: Proving the Mapper Loses No Data

A `@JsonTest` or mapper unit test is valuable, but to prove the entire **HTTP JSON → DTO → command → domain → database → response JSON** path, use:

- JUnit Jupiter.
- `@SpringBootTest` and `@AutoConfigureMockMvc` to run real Spring MVC and beans.
- PostgreSQL Testcontainers, wired via `@DynamicPropertySource`.
- Real application migrations (e.g., Flyway/Liquibase).
- Learner/course fixtures with distinct IDs.
- A JDBC query after the request to compare stored values **independently of the response mapper**.

### 12.1. Hypothetical Contract

The application has:

1. Endpoint `POST /api/enrollments` accepting the DTO from Section 3.
2. Service verifying that learner/course exist and course is `OPEN`.
3. Creating `EnrollmentEntity` with `starts_on` and `status=ACTIVE`.
4. Writing an `EnrollmentCreated` outbox event in the same transaction, with payload containing the right learner/course IDs.
5. Returning HTTP `201`, JSON containing `enrollmentId`, `status`, and `createdAt`.

PostgreSQL migrations created the illustrative tables:

```sql
-- Hypothetical schema shape owned by real migrations.
CREATE TABLE learners (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    learner_id UUID NOT NULL REFERENCES learners(id),
    course_id UUID NOT NULL REFERENCES courses(id),
    starts_on DATE NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_enrollment_pair
        UNIQUE (learner_id, course_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL
);
```

**Do not copy this DDL into a test `withInitScript` if production already uses migrations to manage the schema.** Tests should let the same Flyway/Liquibase migrations run during Spring context startup and seed only precondition data afterward.

### 12.2. JUnit + Spring TestContext + Testcontainers Code Pattern

```java
import java.time.LocalDate;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentDataContractIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dataSourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper objectMapper;

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void seedDistinctFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId,
            "student-" + learnerId + "@example.test"
        );

        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId,
            "COURSE-" + courseId,
            "OPEN"
        );
    }

    @Test
    void httpJsonMapsToCorrectStoredValuesAndPublicResponse()
            throws Exception {
        LocalDate startsOn = LocalDate.of(2027, 3, 1);

        // Golden JSON defined by consumer contract; DO NOT
        // use production ObjectMapper to build the test request.
        String requestJson = """
            {
              "learnerId": "%s",
              "courseId": "%s",
              "startsOn": "2027-03-01"
            }
            """.formatted(learnerId, courseId);

        MvcResult result = mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content(requestJson))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.enrollmentId").exists())
            .andExpect(jsonPath("$.status").value("ACTIVE"))
            .andReturn();

        JsonNode response = objectMapper.readTree(
            result.getResponse().getContentAsString()
        );

        UUID enrollmentId = UUID.fromString(
            response.path("enrollmentId").asText()
        );

        // Separate HTTP oracle from SQL. Do not read results
        // solely through the same mapper that produced the response.
        var stored = jdbc.queryForMap(
            """
            SELECT learner_id, course_id, starts_on, status
            FROM enrollments
            WHERE id = ?
            """,
            enrollmentId
        );

        assertThat(stored.get("learner_id")).isEqualTo(learnerId);
        assertThat(stored.get("course_id")).isEqualTo(courseId);
        assertThat(((java.sql.Date) stored.get("starts_on"))
                .toLocalDate())
            .isEqualTo(startsOn);
        assertThat(stored.get("status")).isEqualTo("ACTIVE");

        // Verify event payload stored in PostgreSQL JSONB.
        String eventJson = jdbc.queryForObject(
            """
            SELECT payload::text
            FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            String.class, enrollmentId
        );

        JsonNode event = objectMapper.readTree(eventJson);
        assertThat(event.path("learnerId").asText())
            .isEqualTo(learnerId.toString());
        assertThat(event.path("courseId").asText())
            .isEqualTo(courseId.toString());
        assertThat(event.path("enrollmentId").asText())
            .isEqualTo(enrollmentId.toString());
    }
}
```

### 12.3. Conditions for Applying the Pattern

- The test assumes Spring MVC, Jackson, JUnit, Testcontainers, JDBC driver, and PostgreSQL migrations are configured appropriately. Endpoints/controllers/services/mappers are **application code that must exist**, not generated by this snippet.
- If the application secures endpoints, include valid authentication/CSRF/test principals so requests reach the controller. If the goal is to test real JWT handling, do not replace it with mock security and claim the JWT path was verified.
- With the PostgreSQL JDBC driver and `DATE` columns, `JdbcTemplate.queryForMap` commonly returns `java.sql.Date`; however, the returned type may differ under custom driver/mapping configurations. For portability, use `ResultSet.getObject("starts_on", LocalDate.class)` or `getDate().toLocalDate()` according to your driver.
- The code assumes **one** event per enrollment. If a background outbox publisher deletes/moves the event before the assertion, control the publisher within test scope or switch the oracle to an appropriate event history/broker.
- If Spring TestContext caches across multiple classes with per-class containers, ensure container lifecycle and context caching remain consistent so a datasource does not point to a stopped container.
- Do not annotate this test class with `@Transactional` when the goal is to observe **business transaction commits**. With `MockMvc` running on the same thread, a test transaction can cause assertions to read uncommitted changes.

### 12.4. Bugs This Test Can Catch

| Hypothetical Bug | Assertion That Turns the Test Red |
| --- | --- |
| DTO mapper swaps `learnerId` and `courseId` | SQL comparing each UUID |
| Mapper drops `startsOn` or substitutes current date | SQL comparing `starts_on` |
| Response maps `enrollmentId` wrongly | SQL query cannot find matching record / ID mismatch |
| Event mapper uses wrong `courseId` | JSONB payload field assertion |
| JSON serializer turns `status` into ordinal | JSON path `ACTIVE` fails |
| Database fails to commit enrollment | SQL query from observing connection finds no row |
| Application context missing mapper bean | Context startup fails |

**Limitation:** this test proves outbox data was stored with the right payload; it **does not yet prove Kafka received the event**. Verifying the broker, serializer, and consumer requires an additional integration test running through real Kafka.

## 13. Testing Input Errors: Ensuring No Side Effects

When deserialization fails, the API must reject the request before the service writes data. A good test needs **negative assertions**, not just `400`.

```java
@Test
void invalidLearnerIdDoesNotCreateEnrollmentOrOutbox() throws Exception {
    String malformed = """
        {
          "learnerId": "invalid-uuid",
          "courseId": "%s",
          "startsOn": "2027-03-01"
        }
        """.formatted(courseId);

    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(malformed))
        .andExpect(status().isBadRequest());

    Integer rows = jdbc.queryForObject(
        "SELECT COUNT(*) FROM enrollments WHERE course_id = ?",
        Integer.class,
        courseId
    );
    assertThat(rows).isZero();
}
```

This snippet is a test method inside the class having `mvc`, `jdbc`, and the `courseId` fixture from Section 12. To prove **no outbox event exists**, you can include `requestId`/`correlationId` on the request, save it in the event, and query by that ID. Querying the outbox solely via a join to existing enrollments may miss an orphaned event caused by an aggregate ID assignment bug.

A negative assertion checking `COUNT(*)=0` is only meaningful when that condition covers **all side effects under test**. If the endpoint returns `202 Accepted` and processes on a background thread, reading 0 immediately can pass simply because the worker has not run yet; wait for the final processing signal before concluding.

## 14. Error Contracts: Status, Body, and Exception Paths

When Jackson fails to parse a UUID, Spring MVC typically raises a request body reading error before the controller, usually mapped to `400`. When Bean Validation rejects `@NotNull`, the error handler may choose a different format. When business rules disallow enrollment, the service may return an error mapped to `409` or `422` per contract.

Do not collapse all errors into an unstructured response. Example of a public error body:

```json
{
  "type": "https://example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "courseId must be a valid UUID"
}
```

If the API uses the RFC 9457 Problem Details format or an internal variant, test the fields that consumers rely on to handle errors. `detail` may be localized or adjusted; if the text is not part of the stable contract, avoid brittle full-text assertions. Never let stack traces, SQL errors, credentials, or sensitive data appear in public error bodies.

### Exception/Side-Effect Matrix

| Error | Where It Occurs | Expected HTTP per Example Contract | Side Effects |
| --- | --- | --- | --- |
| Malformed JSON syntax | HTTP converter | `400` | Service not called |
| Unparseable UUID | Deserializer | `400` | No new enrollment/event |
| Null field violating `@NotNull` | Bean Validation | `400` | No changes |
| Course does not exist | Service/repository | `404` or `422` | No enrollment saved |
| Course already closed | Domain rule | `409` or `422` | No enrollment saved |
| Unique conflict from PostgreSQL | Constraint/transaction | `409` if handler defines that contract | No duplicate/contract-violating event |
| Response serialization failure | HTTP converter after logic | Typically server error | Must consider DB may **have already committed** before serialization error |

That last point is critical: **response serialization runs after business logic**, so a serialization failure can occur **after the transaction has committed**. Never assume HTTP `500` guarantees the database rolled back. This is why error tests must inspect **actual state** along with idempotency/retry policies.

## 15. Outbox and Kafka Data: Not Just "Parseable JSON"

An `EnrollmentCreated` event can be stored as JSONB and then published to Kafka. From a consumer's perspective, the contract also includes:

- Target topic and partition key (e.g., `enrollmentId` or `learnerId` depending on ordering rules).
- Event name/type and schema version.
- JSON field names, identifiers, and `occurredAt` format.
- Serialization strategy, encoding, type headers, or schema ID if present.
- Compatibility between old/new events, nullability, and duplicate delivery rules.

### 15.1. Illustrative Event DTO

```java
public record EnrollmentCreatedEvent(
    String eventId,
    int schemaVersion,
    UUID enrollmentId,
    UUID learnerId,
    UUID courseId,
    Instant occurredAt
) {}
```

JSON contract example:

```json
{
  "eventId": "evt-7c8d",
  "schemaVersion": 2,
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "learnerId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222",
  "occurredAt": "2027-02-28T09:15:30Z"
}
```

### 15.2. Two Verification Levels

**Pure JSON contract level:** uses the application mapper and golden payloads to assert every field, type, and version. This level is fast and easy to diagnose, though it does not run Kafka.

**Kafka integration level:** runs Kafka Testcontainers; the real publisher reads the outbox and publishes the record; a test consumer probe reads from the broker, verifying key, value, topic, and deserialization using the matching consumer configuration. When testing consumer ingress, send old-version payloads through the broker and observe the real listener persisting into PostgreSQL.

```text
Given:
  PostgreSQL and Kafka containers are ready;
  topic is created; outbox holds event E with dedicated ID/correlation.

When:
  Real publisher sends the Kafka record for E.

Then:
  Consumer probe reads the matching record from the broker;
  record key and JSON fields match the contract;
  consumer deserializer reads into EnrollmentCreatedEvent;
  eventId and version are unaltered.
```

**Do not** use `verify(mockKafkaTemplate).send(...)` to conclude a message was published successfully. That only proves a call to a mock. Likewise, querying the outbox payload alone does not prove the serializer, partition key, or Kafka topic.

### 15.3. Idempotency and Replay

Kafka can redeliver a record depending on configuration/conditions. Consumers must implement an idempotency strategy when required by the domain. Tests should intentionally send the **same `eventId` twice** and assert the DB incurs no duplicate effect; across other independent tests, use distinct `eventId` values to avoid unintended shared state.

If the same consumer group or topic is reused across parallel tests, messages from test A can leak into test B. Use separate topic/group namespaces or correlation IDs, along with timeout-bounded waiting mechanisms.

## 16. Outbound HTTP Contracts: Partner DTOs Are Another Boundary

When a service calls an API to grant learning material access, the outbound JSON we send must conform to the partner's contract. The `EnrollmentCreatedEvent` mapper must not be arbitrarily reused as the partner request DTO because the two contracts have different lifecycles and fields.

Example partner request:

```json
{
  "user_id": "11111111-1111-4111-8111-111111111111",
  "course_id": "22222222-2222-4222-8222-222222222222",
  "access_mode": "FULL"
}
```

This is a **snake_case** contract differing from inbound camelCase. With Jackson, you can annotate `@JsonProperty("user_id")` on partner DTO components or configure a naming strategy specifically for that client:

```java
public record GrantCourseAccessRequest(
    @JsonProperty("user_id") UUID userId,
    @JsonProperty("course_id") UUID courseId,
    @JsonProperty("access_mode") String accessMode
) {}
```

In HTTP client integration tests, keep the real adapter and JSON serializer, pointing the base URL to WireMock/MockWebServer. Assert that the HTTP stub received the **exact method, path, headers, JSON body, and values**, not merely that `partnerClient.grantAccess(...)` was called.

If the partner returns `429` or `503`, verify deserialization/error mapping and the adapter's retry policy. Do not call production in CI to test those error branches. Use a stub with a request journal and contract-compliant mock responses; remember to reset scenario state between tests.

## 17. Distinguishing Data Contracts from Database Schemas

A JSON field named `courseId` is often stored in column `course_id`, yet **differing names are not a bug** when the mapper is clearly defined. Conversely, valid JSON can still write to the wrong column due to entity mapping:

```java
@Column(name = "course_id", nullable = false)
private UUID courseId;
```

Depending on whether the project uses JPA, Spring Data JDBC, or raw JDBC, the database mapping layer differs. Verify:

- Correct columns, types, nullability, and foreign keys.
- `LocalDate` values saved to `DATE` instead of silently converted to timestamps.
- `BigDecimal` values not truncated in `NUMERIC`.
- Unique constraints actually exist and catch duplicates.
- Transaction commit/rollback when a mapper or DB constraint fails.

When schemas are managed by Flyway/Liquibase, PostgreSQL Testcontainers lets you run real migrations and catch divergences compared to H2 or Hibernate auto-generated schemas. Tests should use the application's migrations rather than copying test-only DDL and concluding the deployment schema is valid.

## 18. Test Types and Their Corresponding Evidence Levels

| Test Type | Where Data Flows | Primary Verification | Insufficient to Conclude |
| --- | --- | --- | --- |
| Mapper unit test | DTO → command/response | Correct fields, defaults, enums/value objects | Real JSON/HTTP/DB |
| `@JsonTest` | Object ↔ JSON in JSON test context | Field names, format, nulls, dates, golden JSON | Service and persistence |
| `@WebMvcTest` | JSON → MVC → controller (+ mock service) | Deserialization, validation, status/error | Real DTO→domain if mapper mocked; DB commit |
| `@DataJpaTest` + PostgreSQL | Entity → repository → DB | SQL/JPA mapping, constraints | HTTP/JSON |
| `@SpringBootTest` + `MockMvc` + PostgreSQL | JSON → MVC → mapper → service → DB | Coupled contract, committed data | TCP/TLS/gateway, Kafka delivery if not run |
| Kafka Testcontainers | Event object → serializer → broker → deserializer | Topic/key/payload/schema compatibility | Whether HTTP partner granted access |
| HTTP stub integration | Partner DTO → HTTP client → stub server | Wire protocol, error mapping, retries | Real production partner |

A strong suite combines **many small tests with clear responsibilities** plus a few integration tests traversing critical paths. There is no need to spin up PostgreSQL/Kafka for every JSON test, nor should fast slice tests replace end-to-end boundary verification entirely.

## 19. Anti-Patterns That Cause "False-Green" Data Contracts

| Anti-Pattern | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Unit test constructs `new CreateEnrollmentRequest` and calls service | Bypasses HTTP deserialization | Add golden JSON + `MockMvc` |
| Test constructs `new ObjectMapper()` manually | Differs from application configuration | Use Spring-configured mapper/JSON tester |
| Only testing serialize then deserialize with same mapper | Both sides can share the same contract bug | Independent golden JSON and consumer contracts |
| Reusing same UUID for learner and course | Fails to catch swapped fields | Distinct fixture values |
| Mapping request directly onto entity with all fields | Mass assignment, property leakage | Command DTO containing only client-allowed fields |
| Mapper always uses `LocalDate.now()` | Depends on CI time zone/date | Clear contract and test-controlled `Clock` |
| JSON test only asserts "no exception" | Fails to check values or formatting | Field-by-field and schema assertions |
| `400` test does not check side effects | Controller/service may still write data | JDBC/outbox oracle by ID |
| Mapping status to string without testing new enums | Consumer receives out-of-set value | Test enum mapping/schema versions |
| Using `double` for tuition fees | Precision loss on conversion | `BigDecimal` and DB `NUMERIC` |
| Querying repository in same test transaction | May read uncommitted data | Query after business transaction commits |
| Treating outbox row as Kafka delivered | Has not gone through serializer/broker | Kafka Testcontainers + probe |
| Ignoring extra fields without a policy | Can mask client errors or mass assignment | Test unknown/duplicate fields per contract |
| Using H2 instead of PostgreSQL for JSONB/date tests | DB differs from production semantics | PostgreSQL Testcontainers + migrations |
| Brittle full-string error text matching | Fails on non-contract wording tweaks | Assert contract code/type/fields |

## 20. Hands-On Exercise: Catching Three Mapping Bugs in the Enrollment Flow

Suppose an API has three bugs intentionally injected into a test build:

**Bug A – swapped identifiers**

```java
return new EnrollmentCommand(
    request.courseId(),  // Mistakenly passed as learner
    request.learnerId(), // Mistakenly passed as course
    request.startsOn()
);
```

**Bug B – timestamp serialization**

The response DTO has `Instant createdAt`, but `ObjectMapper` is configured to output timestamps as numbers instead of the ISO string expected by consumers.

**Bug C – event mapper drops course ID**

The outbox event is stored with the right enrollment ID and learner ID, but lacks `courseId`, leaving consumers unable to tell which course needs access granted.

### Requirements

Design a minimal test suite to catch all three bugs, not just an encode/decode loop.

| Bug | Fast Test | Confirming Integration Test | Key Assertion |
| --- | --- | --- | --- |
| A | Mapper unit test with two distinct UUIDs | HTTP JSON → PostgreSQL | Columns `learner_id` and `course_id` match their respective IDs |
| B | `@JsonTest` with golden response | Full-context `MockMvc` response | `createdAt` is an ISO string with correct offset, not an epoch number |
| C | Event DTO serialization contract test | API → outbox JSONB; Kafka publisher test if in scope | `courseId` is present, equals the course UUID; `schemaVersion` is right |

### Ways to Extend the Exercise

1. Send a JSON request missing `courseId`; assert `400` and no new enrollment/outbox row.
2. Send `startsOn` as `"2027-02-30"`; assert binding error matches contract.
3. Send valid `learnerId` and `courseId` that do not exist in DB; distinguish business error from parser error.
4. Test serializer outputting `LocalDate` as an ISO string against golden JSON.
5. Add a new optional field to the event; test old and new consumers against payloads of both versions.
6. Send the same `eventId` twice via real Kafka; verify consumer idempotency.
7. Verify no internal properties leak into response JSON.
8. Re-run the entire suite using a Unicode fixture and independent random UUIDs.

### Self-Assessment Questions

1. How do serialization, deserialization, and DTO mapping differ?
2. Does a passing `@JsonTest` prove the HTTP controller receives requests properly?
3. Why are two distinct UUIDs better than two identical UUIDs in mapper tests?
4. Across which boundaries should `@NotNull` and business validation be checked?
5. When does an absent JSON field differ from a JSON field with value `null`?
6. What kinds of bugs can a round-trip using a single `ObjectMapper` miss?
7. What must an HTTP integration test check to prove `startsOn` did not shift dates when saved to PostgreSQL?
8. Why does valid outbox JSON not prove the event passed through the Kafka broker?
9. If enum `WAITLISTED` is added, what issue might old consumers face?
10. Why does an HTTP `500` during response serialization not always mean the transaction rolled back?
11. Where should outbound partner HTTP payloads be verified to avoid calling production APIs?
12. Which kinds of state must be isolated so contract tests run reliably in CI?

## 21. Review Checklist for a Data Contract Test

- [ ] Independent golden JSON exists separate from the serialization code under test.
- [ ] Field names, data types, date/time formats, enums, precision, and nullability are explicitly stated in the contract.
- [ ] Inputs with required fields are tested via deserialization + Bean Validation per API policy.
- [ ] Wrong types, missing fields, nulls, extra fields, and malformed JSON are tested per contract.
- [ ] DTOs do not allow clients to set domain/server-only properties.
- [ ] Mappers use distinct IDs and assert every field at risk of being swapped.
- [ ] If using MapStruct, annotation processing and differently named field mappings are explicitly configured.
- [ ] `@JsonTest` uses the configuration Spring actually applies; critical paths have coupled integration tests.
- [ ] HTTP tests go through real controller, mapper, service, and repository when the goal is API-to-DB.
- [ ] PostgreSQL Testcontainers runs migrations matching the deployment environment instead of substituting an incompatible embedded DB.
- [ ] Post-HTTP oracles query the database by dedicated ID without relying on shared caches/test transactions.
- [ ] Event/outbox checks verify payload, event type/version, and correlation IDs appropriately.
- [ ] Kafka contract tests actually exercise serializer/producer/consumer through the broker when proving delivery.
- [ ] Partner HTTP DTOs are tested using the real client against an HTTP stub on the other end.
- [ ] Compatibility tests cover old/new payloads, unknown enums, and added/removed fields per versioning policy.
- [ ] `Instant`/`LocalDate` are used with proper semantics; test times do not depend on default time zones.
- [ ] Critical numeric data uses appropriate precision without arbitrary `double` conversions.
- [ ] Tests failing at JSON/validation produce no contract-violating side effects.
- [ ] Fixtures and Kafka topics/groups, HTTP stub state, and Spring context/container lifecycles are isolated.
- [ ] CI discovers and runs the designated test groups; retains test counts, reports, and failure logs.

## 22. Summary

**Serialization, deserialization, and DTO mapping are the intersections between data contracts and business behavior.** Readable JSON does not mean the DTO was mapped properly; a passing mapper unit test does not mean HTTP, PostgreSQL, or Kafka received the right data; and a successful serialize–deserialize loop cannot replace an independent golden contract. Test every transformation with distinguishable values, build HTTP → DTO → command → service → database/outbox tests with real PostgreSQL when needed, and add Kafka or HTTP stubs at the corresponding boundaries. Combining JUnit, Spring TestContext, Testcontainers, validation, independent fixtures, and post-commit oracles catches data defects before they become integration failures in CI or production.
