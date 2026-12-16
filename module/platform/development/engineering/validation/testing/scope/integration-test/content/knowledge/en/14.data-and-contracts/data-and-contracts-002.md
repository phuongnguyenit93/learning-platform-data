# Nulls, Absent Fields, Default Values, and Unrecognized Fields

## Learning Objectives

In API integration testing, the same data field can **be absent**, **appear with `null`**, **appear with a concrete value**, or **be sent extra by the client even though the server did not declare it**. These states are easily conflated when JSON is deserialized into a Java DTO, passed through a service, written to the database, and then serialized back into an HTTP response or emitted event.

Within the **Data and Contracts** scope of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, this lesson helps you verify real interactions across API, service, database, and dependent systems using JUnit 5, Spring TestContext, Testcontainers, fixtures, and data isolation so tests stay reliable on CI.

After completing this lesson, you will be able to:

- Distinguish **JSON null**, **absent field**, **default value**, **empty value**, and **unrecognized field**.
- Define consistent contracts for create, replace, partial update, response, and message payloads.
- Recognize when Jackson, Bean Validation, mappers, Java primitives, or JPA discard "whether the field was sent" information.
- Write integration tests checking HTTP responses, database state, and emitted events together.
- Design test case matrices for schema changes and version compatibility.

## 1. Five States to Distinguish

Consider the `displayName` property in a JSON object:

~~~json
{}
~~~

~~~json
{"displayName": null}
~~~

~~~json
{"displayName": "Hà"}
~~~

~~~json
{"displayName": ""}
~~~

~~~json
{"displayName": 0}
~~~

| State | Representation | Possible Contract Meaning |
| --- | --- | --- |
| Absent (*missing/absent*) | `{}` | Client did not supply the property; for PATCH, usually **keep unchanged** |
| Present, `null` value | `{"displayName":null}` | Client explicitly sent null; for PATCH, may mean **clear value** |
| Present, valid value | `{"displayName":"Hà"}` | Client requests setting or changing the value |
| Present, empty value | `{"displayName":""}` | Empty string; not synonymous with `null` or absent |
| Present, wrong type | `{"displayName":0}` | Violates string contract; should be rejected by validation or deserialization |

For boolean flags, `false` is a **concrete value**, not an absent state. For numbers, `0` is also a **concrete value**. An empty array `[]` or empty object `{}` may mean "clear all elements" when actively sent by the client.

A "default value" (*default*) is a **rule of a specific layer or API**, not a sixth JSON value type. JSON has no built-in mechanism for automatically applying defaults:

- **Client default:** form or SDK adds a value before sending the request.
- **API/service default:** server chooses a value when the field is not supplied.
- **DTO/mapper default:** constructor, field initializer, deserializer, or mapper assigns a value.
- **Database default:** DB assigns a value when an INSERT omits the column under DB rules.
- **Response default:** server may decide always to return a field with a normalized value.

Do not assume defaults across these layers are equivalent. Identify **which layer owns the rule**, which value is the source of truth, and test at that boundary.

## 2. A Consistent API Contract for Practice

Suppose a profile management system has two write endpoints and one read endpoint:

- `POST /api/profiles` creates a profile.
- `PATCH /api/profiles/{id}` performs a partial update.
- `GET /api/profiles/{id}` retrieves the current state.

A profile has four fields: `id`, `name`, `displayName`, and `notificationsEnabled`. The sample design for this lesson specifies:

### 2.1. Creation Contract

| Field Sent in POST | Absent | Sent as `null` | Sent with Right Type | Wrong Type / Invalid Value |
| --- | --- | --- | --- | --- |
| `name` | `400`, required | `400` | Non-blank string after trim accepted | `400` |
| `displayName` | Stores `null` | Stores `null` | Stores non-blank string | `400` |
| `notificationsEnabled` | **Defaults to `true`** | **`400`** | `true` or `false` kept as sent | `400` |
| Any undeclared field | N/A | N/A | **`400`** | **`400`** |

Example:

~~~http
POST /api/profiles HTTP/1.1
Content-Type: application/json

{"name":"An"}
~~~

Illustrative response:

~~~http
HTTP/1.1 201 Created
Location: /api/profiles/2b14f640-42f2-462a-9444-971b0088ab7f
Content-Type: application/json

{
  "id": "2b14f640-42f2-462a-9444-971b0088ab7f",
  "name": "An",
  "displayName": null,
  "notificationsEnabled": true
}
~~~

The example above **defines a policy**: sending `{"notificationsEnabled":null}` is an error, whereas omitting it receives the default `true`. Another API may choose differently; integration tests must verify the published contract rather than imposing personal assumptions.

### 2.2. Partial Update Contract

This example uses `PATCH` with `Content-Type: application/json` and **application-defined partial update semantics**. Do not automatically assume this is standard JSON Merge Patch.

| Field in PATCH | Absent | Sent as `null` | Sent with Right Type |
| --- | --- | --- | --- |
| `displayName` | Keep old value | Clear, store `null` | Replace with new string |
| `notificationsEnabled` | Keep old value | `400` because flag is non-nullable | Replace with `true` or `false` |
| `name` | Keep unchanged | `400` | `400`: field cannot be modified via this endpoint |
| Other field, e.g., `notifyEnabled` | No effect | `400` | `400`, including typos |

An empty PATCH `{}` is defined as a no-op returning `200 OK` with the current state.

~~~mermaid
flowchart TD
    A["PATCH /profiles/{id}"] --> B{"Property present in JSON?"}
    B -->|No| C["Keep unchanged in DB"]
    B -->|Yes| D{"Is value null?"}
    D -->|Yes| E{"Field allowed to be cleared?"}
    E -->|Yes| F["Write NULL per contract"]
    E -->|No| G["Return 400, do not write"]
    D -->|No| H{"Right type and valid?"}
    H -->|Yes| I["Update concrete value"]
    H -->|No| G
~~~

**HTTP note:** `PUT` typically expresses full replacement of a resource representation per contract, whereas `PATCH` applies partial modifications. Omitting a field in `PUT` can be interpreted completely differently from omitting a field in `PATCH`. Do not reuse PATCH tests to infer correct PUT behavior.

### 2.3. JSON Merge Patch and JSON Patch Have Different Contracts

If an endpoint uses `application/merge-patch+json` per **RFC 7396**, `null` inside a patch object usually instructs **removing the member** from the target document:

~~~json
{"displayName": null}
~~~

Therefore, JSON Merge Patch alone cannot arbitrarily distinguish "set property to JSON null" from "remove property". With **JSON Patch (RFC 6902)**, operations are expressed explicitly, for example:

~~~json
[
  {"op": "replace", "path": "/displayName", "value": null},
  {"op": "remove", "path": "/displayName"}
]
~~~

These are two distinct operations. Declare the exact media type, semantics, and validation in the API contract before writing tests.

## 3. Information That Can Be Lost Through Jackson and DTOs

### 3.1. Why a `String` Field Is Often Not Enough

Example:

~~~java
public record ProfilePatchDto(
        String displayName,
        Boolean notificationsEnabled
) {}
~~~

With ordinary mapping, both `{}` and `{"displayName":null}` can turn into `displayName == null` in this DTO. The controller/service **cannot tell** whether the client omitted the field or actively sent null.

Similarly, using `boolean notificationsEnabled` instead of `Boolean` gives a Java default value of `false` when unassigned. Depending on Jackson configuration, an explicit JSON null may be rejected or mapped to the primitive default; do not rely on such implicit behavior as a contract.

| Receiving Data Type | Issue to Check |
| --- | --- |
| `String` / `Boolean` / `Integer` | Nullable, but does not record "field was present" |
| Primitive `boolean` / `int` | Can conflate absent with `false` / `0` |
| `Optional<T>` | Does not inherently express all three states (absent, explicit null, value) across all mappers |
| `Map<String,Object>` | `map.get("x") == null` happens for both absent keys and null values; must use `containsKey` |
| `JsonNode` | Can cleanly distinguish missing from explicit null if used with proper APIs |
| Three-state wrapper / nullable-field library | Can preserve *undefined*, null, and value; requires serializer/deserializer config and real tests |

### 3.2. Distinguishing via `JsonNode`

~~~java
JsonNode body = objectMapper.readTree(
        "{\"displayName\":null}");

boolean hasField = body.has("displayName");      // true
boolean hasValue = body.hasNonNull("displayName"); // false
boolean isNull = body.get("displayName").isNull(); // true

JsonNode other = objectMapper.readTree("{}");
boolean missing = !other.has("displayName");      // true
boolean missingNode =
        other.path("displayName").isMissingNode(); // true
~~~

- `has("x")` identifies a present member even when its value is JSON null.
- `hasNonNull("x")` returns false for **both missing and explicit null**.
- `get("x")` returns Java `null` if the member is absent; do not call `.isNull()` on the result without checking first.
- `path("x")` returns a `MissingNode` when absent; a real JSON null is represented by `NullNode`.

In integration tests, also distinguish a **response missing the field altogether** from a **response containing the field set to null**. Inspect the JSON tree:

~~~java
JsonNode response = objectMapper.readTree(
        mvcResult.getResponse().getContentAsByteArray());

assertThat(response.has("displayName")).isTrue();
assertThat(response.get("displayName").isNull()).isTrue();
~~~

Do not rely solely on a matcher that returns null when a JSONPath property is missing; depending on the matcher, an absent field may be conflated with a present field whose value is null.

### 3.3. Annotations Do Not Replace a Contract

With Spring MVC and Jackson:

- `@NotNull` or `@NotBlank` combined with `@Valid` validates already-bound data. On a DTO with ordinary nullable fields, `@NotNull` typically fails on both absent and explicit null; it does not preserve presence tracking.
- `@JsonProperty(required = true)` behaves depending on binding style (especially creator properties), Jackson version, and configuration. Do not assume this annotation enforces every property on every DTO.
- `@JsonSetter(nulls = Nulls.SKIP)` can skip assignment upon encountering explicit null. If business rules require "null means clear", this setting violates the contract.
- `@JsonInclude(JsonInclude.Include.NON_NULL)` can strip null fields from **responses or events**, altering the public representation. If GET must include `"displayName":null`, test serialization accordingly.
- `@JsonIgnoreProperties(ignoreUnknown = true)` allows ignoring unknown fields where declared; global `ObjectMapper` configuration can also alter this mode.

Therefore, tests must run through Spring's real HTTP deserialization/serialization, not just invoke service methods directly with hand-built DTOs.

## 4. A PATCH Parsing Pattern That Preserves Three States

An intermediate type can be used to represent **whether a field was supplied**. The example below deliberately uses `JsonNode` at the HTTP boundary and explicit service types; domain entity fields remain handled inside the service.

~~~java
import java.util.Iterator;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

record FieldChange<T>(boolean supplied, T value) {
    static <T> FieldChange<T> absent() {
        return new FieldChange<>(false, null);
    }
}

record ProfilePatch(
        FieldChange<String> displayName,
        FieldChange<Boolean> notificationsEnabled
) {}

final class ProfilePatchParser {
    private static final Set<String> ALLOWED =
            Set.of("displayName", "notificationsEnabled");

    static ProfilePatch parse(JsonNode json) {
        if (!json.isObject()) {
            throw badRequest("PATCH body must be an object");
        }

        Iterator<String> names = json.fieldNames();
        while (names.hasNext()) {
            String field = names.next();
            if (!ALLOWED.contains(field)) {
                throw badRequest("Unknown field: " + field);
            }
        }

        FieldChange<String> name = FieldChange.absent();
        if (json.has("displayName")) {
            JsonNode node = json.get("displayName");
            if (node.isNull()) {
                name = new FieldChange<>(true, null);
            } else if (node.isTextual()
                    && !node.textValue().isBlank()) {
                name = new FieldChange<>(true, node.textValue());
            } else {
                throw badRequest("Invalid displayName");
            }
        }

        FieldChange<Boolean> notifications = FieldChange.absent();
        if (json.has("notificationsEnabled")) {
            JsonNode node = json.get("notificationsEnabled");
            if (!node.isBoolean()) {
                throw badRequest(
                        "notificationsEnabled must be boolean");
            }
            notifications =
                    new FieldChange<>(true, node.booleanValue());
        }

        return new ProfilePatch(name, notifications);
    }

    private static ResponseStatusException badRequest(String detail) {
        return new ResponseStatusException(
                HttpStatus.BAD_REQUEST, detail);
    }
}
~~~

The controller only deals with the transport contract:

~~~java
@RestController
@RequestMapping("/api/profiles")
class ProfileController {
    private final ProfileService service;

    ProfileController(ProfileService service) {
        this.service = service;
    }

    @PatchMapping(path = "/{id}",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    ProfileResponse patch(
            @PathVariable UUID id,
            @RequestBody JsonNode request) {
        return service.patch(
                id, ProfilePatchParser.parse(request));
    }
}
~~~

The service applies changes if and only if `supplied() == true`:

~~~java
@Service
class ProfileService {
    private final ProfileRepository repository;

    ProfileService(ProfileRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ProfileResponse patch(UUID id, ProfilePatch patch) {
        ProfileEntity entity = repository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND));

        if (patch.displayName().supplied()) {
            // Java null here means the client sent JSON null.
            entity.setDisplayName(patch.displayName().value());
        }

        if (patch.notificationsEnabled().supplied()) {
            // Parser already rejected null for the boolean field.
            entity.setNotificationsEnabled(
                    patch.notificationsEnabled().value());
        }

        // Entity is managed by JPA within the transaction.
        // ProfileResponse.from normalizes the response shape.
        return ProfileResponse.from(entity);
    }
}
~~~

These controller/service snippets are **application integration patterns**, assuming the project has already defined `ProfileEntity`, `ProfileRepository`, and `ProfileResponse`, along with common Spring/JPA imports. For entities with auditing, outbox, or events, those operations must also participate in the corresponding transaction/service.

The key point of this pattern is that `FieldChange(false, null)` and `FieldChange(true, null)` **are distinct**, even though both carry a null value. The parser checks unknown fields **before** mutating the entity, ensuring typos are neither ignored nor cause side effects.

### 4.1. Applying Defaults on Creation

On creation, the service/parser should apply defaults explicitly only when the key is **absent**:

~~~java
static boolean parseCreateNotifications(JsonNode json) {
    if (!json.has("notificationsEnabled")) {
        return true; // default defined by the API
    }

    JsonNode node = json.get("notificationsEnabled");
    if (!node.isBoolean()) {
        // Includes explicit null, string "false", number 0.
        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "notificationsEnabled must be boolean");
    }
    return node.booleanValue();
}
~~~

Always declare defaults in the creation contract, then verify both the HTTP response **and** the database. Avoid helpers like `node.asBoolean(true)` if the goal is rejecting wrong types, as convenience conversions can blur the difference between "not sent", "null", and "wrong value".

### 4.2. Isolating Validation Between Syntax and Business Logic

Separating responsibilities helps tests pinpoint causes:

| Layer | Responsibility |
| --- | --- |
| HTTP message conversion | JSON parses cleanly, media type is supported |
| Contract/parser | Allowed fields, field presence, data types, null policy |
| Bean Validation | Format/length constraints after binding |
| Service/domain | Business rules, authorization, idempotency, required existing state |
| Repository/database | Constraints, nullability, DB defaults, transactions, and concurrency |
| Event serializer | Payloads/schemas consistent with committed state |

A `400` response can originate from different layers. Good tests assert **no mutation** for failed requests, not just the status code.

## 5. Integration Testing with JUnit 5, Spring TestContext, and MockMvc

Choose `@SpringBootTest + @AutoConfigureMockMvc` when you want to run the real controller, binding, service, and repository in one ApplicationContext without opening an HTTP socket. Using only `@WebMvcTest` with a mocked service proves the MVC contract, not that values are persisted to the database.

Suppose the project already implements `POST /api/profiles`, `GET /api/profiles/{id}`, and `PATCH /api/profiles/{id}` per Section 2's contract. The following test accesses the real `ProfileRepository` to verify persistence state. `ProfileEntity` exposes getters `getDisplayName()`, `isNotificationsEnabled()`; adjust getters to match your project's entity.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class ProfileContractIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper objectMapper;
    @Autowired ProfileRepository repository;

    private final List<UUID> createdIds = new ArrayList<>();

    @AfterEach
    void cleanup() {
        for (UUID id : createdIds) {
            repository.deleteById(id);
        }
    }

    private UUID create(String json) throws Exception {
        MvcResult result = mvc.perform(post("/api/profiles")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json))
                .andExpect(status().isCreated())
                .andExpect(header().exists("Location"))
                .andReturn();

        JsonNode body = objectMapper.readTree(
                result.getResponse().getContentAsByteArray());
        UUID id = UUID.fromString(body.path("id").asText());
        createdIds.add(id);
        return id;
    }

    @Test
    void create_missingUsesDefault_falseIsNotMissing() throws Exception {
        UUID a = create("""
                {"name":"An"}
                """);
        UUID b = create("""
                {"name":"Bình","notificationsEnabled":false}
                """);

        assertThat(repository.findById(a).orElseThrow()
                .isNotificationsEnabled()).isTrue();
        assertThat(repository.findById(b).orElseThrow()
                .isNotificationsEnabled()).isFalse();

        mvc.perform(post("/api/profiles")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"name":"Lỗi","notificationsEnabled":null}
                                """))
                .andExpect(status().isBadRequest());
    }

    @Test
    void patch_distinguishesMissingNullAndConcreteValue()
            throws Exception {
        UUID id = create("""
                {
                  "name": "Hà",
                  "displayName": "Tên ban đầu",
                  "notificationsEnabled": true
                }
                """);

        // Omit displayName => keep unchanged.
        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isOk());
        assertThat(repository.findById(id).orElseThrow()
                .getDisplayName()).isEqualTo("Tên ban đầu");

        // Send JSON null => clear value.
        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"displayName":null}
                                """))
                .andExpect(status().isOk());
        assertThat(repository.findById(id).orElseThrow()
                .getDisplayName()).isNull();

        // Send concrete value => update.
        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "displayName":"Hà Nguyễn",
                                  "notificationsEnabled":false
                                }
                                """))
                .andExpect(status().isOk());
        ProfileEntity current = repository.findById(id).orElseThrow();
        assertThat(current.getDisplayName()).isEqualTo("Hà Nguyễn");
        assertThat(current.isNotificationsEnabled()).isFalse();
    }

    @Test
    void unknownField_returns400AndDoesNotMutateDb() throws Exception {
        UUID id = create("""
                {"name":"Mai","displayName":"Giữ nguyên"}
                """);

        mvc.perform(patch("/api/profiles/{id}", id)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "displayName":"Giá trị mới",
                                  "notificationEnabled":false
                                }
                                """))
                .andExpect(status().isBadRequest());

        ProfileEntity unchanged =
                repository.findById(id).orElseThrow();
        assertThat(unchanged.getDisplayName())
                .isEqualTo("Giữ nguyên");
        assertThat(unchanged.isNotificationsEnabled()).isTrue();
    }

    @Test
    void get_responseContainsExplicitNullField() throws Exception {
        UUID id = create("""
                {"name":"Linh"}
                """);

        MvcResult response = mvc.perform(
                        get("/api/profiles/{id}", id))
                .andExpect(status().isOk())
                .andReturn();

        JsonNode body = objectMapper.readTree(
                response.getResponse().getContentAsByteArray());

        assertThat(body.has("displayName")).isTrue();
        assertThat(body.get("displayName").isNull()).isTrue();
        assertThat(body.path("notificationsEnabled")
                .booleanValue()).isTrue();
    }
}
~~~

**Assumptions for integrating into a project:** Entity, repository, create API, response DTO, and service are compatible with the contract in Section 2. If the API requires authentication or CSRF, add security fixtures per project configuration; never disable filters just to make tests pass easily.

### Why Also Check the Database?

If you only assert `200`/`400`, tests can miss these bugs:

- Controller returns the right response, yet mapper forgot to update the entity.
- Parser treats absent as null, accidentally clearing data in the DB.
- Parser receives `false`, yet mapper assigns default `true`.
- Request with an unknown field returns `400` **after** already writing partial changes or emitting a message.
- Response has a null field, yet serializer uses `NON_NULL` causing the field to vanish.
- A DB constraint is violated on transaction flush/commit after an unexpected code path.

When transactions are involved, tests must observe data **after the request finishes** under an appropriate transaction; avoid letting a persistence context cache mask committed state.

## 6. Unrecognized Fields: Ignore or Reject?

An "unknown field" is a property present in the payload that the schema/contract **does not declare** at that location. For example, the API expects `notificationsEnabled` while the client sends `notificationEnabled`: the missing `s` is easily missed if the mapper is configured to be tolerant.

There are two common policies, each suited to a different context:

| Policy | Benefits | Risks and How to Test |
| --- | --- | --- |
| **Strict**: reject unknown fields | Catches typos, reduces mass assignment risk, keeps command contracts tight | When server adds new fields, old clients/servers need an appropriate versioning strategy; test asserts `400` before mutation |
| **Tolerant**: ignore unknown fields | Supports old consumers reading events/responses with newly added fields | Can hide client bugs; test asserts existing values remain unchanged and unknown data is neither persisted nor wrongly re-emitted |

Do not assume Spring Boot/Jackson is strict or tolerant by default: behavior depends on version, `ObjectMapper` configuration, annotations, and binding style. Verify the actual contract with HTTP tests. In this lesson's example, the **command API uses a strict policy** enforced by `ProfilePatchParser`, regardless of global Jackson configuration.

Important considerations when handling unknown fields:

1. Do not bind requests directly into JPA entities containing sensitive fields like `role`, `isAdmin`, or `ownerId`.
2. Do not check unknown fields only at the root; if accepting nested objects, define policies for every nested level and array item.
3. If an endpoint supports forward compatibility, you may allow unknown fields in **response/event consumers**, while staying strict on command requests.
4. If unknown fields must be preserved for round-tripping, explicitly specify how `extensions` or `additionalProperties` are stored/serialized; ignoring and preserving are two different behaviors.
5. Verify error codes, error message payloads per contract, and DB/message state after failure.

## 7. Service Defaults and Database Defaults Do Not Sync Automatically

Suppose the database has a table:

~~~sql
CREATE TABLE profiles (
    id UUID PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    display_name VARCHAR(200),
    notifications_enabled BOOLEAN NOT NULL DEFAULT TRUE
);
~~~

A DB `DEFAULT TRUE` **does not mean** every request missing `notificationsEnabled` will save true. If JPA generates an INSERT with parameter `notifications_enabled = NULL`, the database may throw a `NOT NULL` violation instead of applying the default. If a Java primitive `boolean` holds false, the mapper may write false, bypassing the DB default altogether.

Therefore:

- Choose a single owner for the default rule, typically the application layer at creation time.
- If using a DB default for direct/legacy writes, keep it consistent with the business default.
- Test both the JPA write path and direct SQL write paths when multiple producers write data.
- Test migrating old data when adding a column with a default; do not assume reads yield the same data across all application versions.
- For PATCH, **absence must preserve the current value**, never re-applying the creation default.

### Nullability Across Layers

Conflicts can emerge across layers:

| Layer | Example | Consequence |
| --- | --- | --- |
| Request JSON | `{"notificationsEnabled":null}` | Contract dictates immediate rejection |
| Java DTO | `Boolean notificationsEnabled` | Permits Java null; does not prove valid data |
| Service | Defaults to `true` on null | May silently replace explicit null with default, violating contract |
| JPA entity | `@Column(nullable = false)` | Mapping hint; does not replace contract validation |
| Database | `BOOLEAN NOT NULL DEFAULT TRUE` | Blocks NULL at DB, but exceptions may become HTTP 500 if unhandled |
| Response JSON | `@JsonInclude(NON_NULL)` | May strip null fields that clients expect to see |

Write tests at the **HTTP boundary** to verify proper error codes, and at the **DB boundary** to verify real constraints/values. Do not rely on database exceptions as the primary validation mechanism of a public API.

## 8. Extending Integration Tests to Messages and Cross-Service Contracts

When profile creation/updates emit events, the event JSON contract may differ from requests and responses. Example event:

~~~json
{
  "eventType": "ProfileUpdated",
  "profileId": "2b14f640-42f2-462a-9444-971b0088ab7f",
  "changes": {
    "displayName": null
  }
}
~~~

Under this system's hypothetical convention:

- `changes` **does not contain** `displayName`: display name was not changed.
- `changes.displayName == null`: display name was cleared.
- `changes.displayName == "Hà"`: display name was set to "Hà".

If the serializer strips null fields from the event, the "cleared" meaning is lost; the consumer might keep the old name forever. Thus, you must test through **producer serializer → test broker → consumer deserializer → state/side effects**, not just call the service directly.

With Kafka, RabbitMQ, or other dependencies, use Testcontainers or isolated test services. Use fixtures with correlation IDs/event IDs and verify events are emitted after commit when required by architecture; if using a transactional outbox, verify the outbox record and publishing step. Asynchronous operations require waiting via polling with a clear deadline, not fixed `Thread.sleep`.

### Contract Compatibility Across Versions

| Schema Change | Potential Impact | Required Verification |
| --- | --- | --- |
| Producer adds optional field | Strict old consumer may fail reading | Test old consumer with new payload, decide unknown policy |
| Changing optional to required | Old client/producer may omit it | Test old-version payloads and migration path |
| Changing default from `true` to `false` | Old requests unchanged, yet new behavior changes | Test missing field per API version |
| Changing nullable to non-nullable | Old data and old events may contain null | Test migration, consumer replay, and API responses |
| Removing or renaming field | Old clients fail to understand new schema | Producer/consumer contract tests, aliases, or versioning |
| Changing null to omission in event | Consumer may no longer receive clear command | Test serialization and post-event consumer state |

Contract tests should include both current payloads and historical fixtures. If using Schema Registry/Avro/Protobuf, representations of absence/defaults differ from JSON; apply the compatibility rules of that exact serialization format rather than inferring directly from JSON.

## 9. Specifying Contracts with OpenAPI and JSON Schema

Example creation request schema in **OpenAPI 3.0**, purely illustrating the policy in Section 2:

~~~yaml
type: object
required:
  - name
additionalProperties: false
properties:
  name:
    type: string
    minLength: 1
  displayName:
    type: string
    nullable: true
  notificationsEnabled:
    type: boolean
    default: true
~~~

Read the meaning accurately:

- `required` means **the property must be present**, not necessarily non-null in every schema. Interaction with `nullable` determines whether null is valid.
- `nullable: true` in OpenAPI 3.0 permits explicit null for the declared type.
- `default: true` documents the expected default, but **does not guarantee validators, Jackson, or the database automatically assign it**. The server must still implement and test it.
- `additionalProperties: false` prohibits arbitrary properties at the described object level. For nested objects, describe policies at the corresponding level.

In **OpenAPI 3.1/JSON Schema**, nullability is usually expressed via union types, e.g., `type: [string, "null"]`. When designing contracts, do not mix 3.0 and 3.1 syntax and assume tooling interprets them identically.

The schema for PATCH should be separate from the creation schema: `name` may be immutable, `displayName` may be clearable, and `notificationsEnabled` may forbid null. Avoid reusing one DTO/schema across all operations when required/nullable/default semantics differ.

## 10. Test Matrix by Layer and Side Effects

| Scenario | HTTP/API | Service/DB | Messaging/Consumer |
| --- | --- | --- | --- |
| POST omits `notificationsEnabled` | `201`; response true | DB stores true | Event records value per contract |
| POST sends `notificationsEnabled:false` | `201`; response false | DB stores false | Event does not flip to true |
| POST sends `notificationsEnabled:null` | `400` | No profile created | No success event emitted |
| PATCH omits `displayName` | `200`, unchanged | DB unchanged | Does not emit "cleared" |
| PATCH contains `displayName:null` | `200`, returns null | DB stores NULL | Event accurately conveys clear |
| PATCH contains `displayName:"Hà"` | `200` | DB stores "Hà" | Consumer updates to "Hà" |
| PATCH wrong type `displayName:0` | `400` | Unchanged | No success event emitted |
| PATCH has typo `notificationEnabled` | `400` (strict contract) | No fields changed | No success event emitted |
| Response includes null per contract | Body has key and JSON null | Not necessarily changed | Verify serializer at boundary |
| Consumer receives new field from producer | Per tolerant/strict policy | State remains accurate | Critical data not lost |

In real practice, these tests should run at two levels:

1. **Spring Boot + MockMvc + real repository:** verifies deserialization, validation, service, transactions, SQL, serialization, and simulated HTTP responses.
2. **RANDOM_PORT + real HTTP client:** supplements when verifying servlet container behavior, filters/proxies, socket statuses/headers, and HTTP SDKs. Real-port tests are useful, but do not automatically make the database or broker "real"; those dependencies must still be configured appropriately.

## 11. Fixtures, Testcontainers, and Data Isolation in CI

A good fixture must hold initial non-null state to distinguish **unchanged** from **cleared**:

~~~json
{
  "id": "6a730c32-6b7a-4580-b7d4-bacc66a584fa",
  "name": "Hà",
  "displayName": "Tên trước cập nhật",
  "notificationsEnabled": true
}
~~~

Do not seed `displayName = null` and then test an absent PATCH, because both the "keep unchanged" and "accidentally cleared" branches yield null. To catch a mapper that applies defaults, seed `notificationsEnabled = false` and send a PATCH omitting that property; afterward, it **must still be false**.

With PostgreSQL, Testcontainers can be used to exercise real constraints, for example configured on a dedicated test class:

~~~java
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ProfilePostgresIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    // Integration tests with ProfileRepository and MockMvc.
}
~~~

This example uses Spring Boot with `@ServiceConnection` support along with `spring-boot-testcontainers`, Testcontainers JUnit Jupiter, and PostgreSQL dependencies. Imports, migrations, and repository configurations must match your project. When using JDBC/JPA, ensure schemas/migrations run on the container database and read/write through the real repository.

**Isolation between tests:**

- Create data with unique UUIDs/emails per test; clean up only the records you created, including related outbox/event records if needed.
- Do not assume `@Transactional` on a test rolls back requests handled on another thread/transaction, especially with `RANDOM_PORT` or async flows.
- For asynchronous consumers, use isolated topic/queue namespaces, group IDs, or correlation IDs; wait for events with a deadline rather than relying on message ordering from other tests.
- Keep "field absent" and "field null" fixtures as **two distinct payloads**; never serialize from the same Java DTO that has already lost presence information.
- If the same ApplicationContext is cached across test classes, avoid mutating default configurations or the global `ObjectMapper` per test.
- On conflicts or transaction rollbacks, verify both DB state and messages/outbox after error handling.

When error handling relies on DB constraints, HTTP may fail too late (after flush). Use integration tests to detect this, but prioritize validating client errors properly at the API boundary, keeping DB constraints as the final line of defense.

## 12. Practice Exercise with Verification Criteria

**Problem:** Add a strict contract for the profile API in Section 2, create the `profiles` table with `notifications_enabled BOOLEAN NOT NULL`, and write integration tests verifying:

1. POST missing `notificationsEnabled` writes true and returns true; sending false writes false; sending null or the string `"false"` returns `400`.
2. PATCH missing `displayName` preserves the name; sending null clears the name; sending a valid string sets the name; sending an empty string or number returns `400`.
3. PATCH missing `notificationsEnabled` preserves a seeded false; sending false sets false; sending null returns `400`.
4. Requests containing an unknown field return `400` **before** any database or event changes occur; do not check only the status.
5. GET returns the `displayName` key with JSON null per contract; write assertions distinguishing null from a missing key.
6. If a `ProfileUpdated` event exists, the producer conveys the field-clear meaning and the consumer handles it properly after commit.
7. Run tests with PostgreSQL Testcontainers and dedicated fixtures; verify repeatability in CI independent of test order.

**Completion criteria:** For every field, tests clearly prove the difference between **absent**, **explicit null**, **concrete value**, **default**, and **unknown field** at both the HTTP boundary and real persistent state. Rejected requests produce no unexpected mutations or success events.

## 13. Pre-Review Checklist

| Question to Answer | Expected Evidence |
| --- | --- |
| Does the contract specify null/absent/default for each operation? | POST, PATCH, GET tables or separate schemas per API |
| Does the code preserve the "field supplied" signal? | `JsonNode.has`, three-state wrapper, or equivalent mechanism |
| Are primitive false/0 and empty values tested? | Separate tests for false/0/empty vs. missing/null |
| Which layer actually applies defaults? | Response + DB tests consistent with schema/migrations |
| Are unknown fields handled intentionally? | Strict 400 or tolerant per contract; tests for typos and nested fields |
| Are response nulls checked differently from absent? | JSON tree assertion on member presence |
| Are failed requests proven not to mutate state? | Repository/storage/outbox/event assertions post-request |
| Do tests run through real serialization/transactions? | Spring TestContext + real repository/Testcontainers |
| Do event consumers handle nulls and schema evolution properly? | Old/new contract fixtures and broker/consumer integration |
| Does CI have stable fixtures and cleanup? | Unique IDs, order-independent, bounded wait for async |

**Remember:** In data contract testing, **"omitting"**, **"sending null"**, **"sending false/0/empty"**, and **"sending an unknown field"** are all distinct client actions. If a conversion layer loses that distinction, integration tests must catch it by observing **HTTP, persisted data, and cross-service effects**.
