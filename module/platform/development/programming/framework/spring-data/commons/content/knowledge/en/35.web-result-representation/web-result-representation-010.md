# Testing Serialization with Compatible Jackson Versions

## 1. Version Compatibility Must Go Hand in Hand with JSON Compatibility

In the **Web Result Representation** chapter of the **SPRING_DATA_COMMONS** module, serialization is the step that turns query results into the data clients actually receive.

A repository may return the right `Page`, projection, or DTO, yet the response can still be wrong if the mapper, modules, or HTTP message converter do not match.

Three levels of verification should be distinguished:

| Level | Question |
| --- | --- |
| Library compatibility | Do dependencies run together without linkage or startup errors? |
| Configuration compatibility | Does the mapper used at the endpoint have all required modules, mixins, and serializers? |
| Contract compatibility | Does the JSON preserve the exact fields, data types, metadata, and media types clients need? |

An application starting up cleanly provides only partial evidence. A test calling `writeValueAsString` successfully also does not prove the HTTP response upholds the right contract.

Flow to observe:

~~~text
Query/repository
  → Page, projection, or DTO
  → representation returned by controller
  → selected HTTP message converter
  → corresponding mapper, modules, and serializers
  → JSON bytes and Content-Type
  → how the client interprets the data
~~~

The main example in this lesson chooses **Spring Boot 3.5, Spring Data Commons 3.5, and Jackson 2**, with Java 17 or later. This is an illustrative baseline, not a statement about a specific project's existing dependencies.

## 2. Do Not Mix Jackson 2 and Jackson 3 Code

Jackson 3 is a major version change, not directly API-compatible with Jackson 2. Crossing major versions requires checking dependencies, imports, modules, and behavior, not merely bumping a version number. [Jackson 3.0: compatibility changes](https://github.com/FasterXML/jackson/wiki/Jackson-Release-3.0)

| Component | Jackson 2 example baseline | When moving to a Jackson 3-supported stack |
| --- | --- | --- |
| Databind API | `com.fasterxml.jackson.databind` | `tools.jackson.databind` |
| Common mapper in Boot | `ObjectMapper` | `JsonMapper` in Boot 4 JSON configuration |
| Custom serializer | Jackson 2 `JsonSerializer` API | Corresponding Jackson 3 serializer API |
| Modules | 2.x modules and artifacts | 3.x modules or built-in capabilities |
| Spring Data integration | Spring Data version supporting 2.x | Spring Data and web integration supporting 3.x |

Spring Boot 3.5 provides auto-configuration for `ObjectMapper` when Jackson is on the classpath. Spring Boot 4.0 favors Jackson 3; Jackson 2 support in that line is for transition purposes and is marked deprecated in the documentation. Do not assume swapping one dependency inside Boot 3.5 gives you all of Boot 4's integration. [JSON in Boot 3.5](https://docs.spring.io/spring-boot/3.5/reference/features/json.html), [JSON in Boot 4.0](https://docs.spring.io/spring-boot/4.0/reference/features/json.html)

An important exception: Jackson 3 continues using the `jackson-annotations` 2.x line for annotations in `com.fasterxml.jackson.annotation`. Therefore, do not mass-replace every `com.fasterxml.jackson` import with `tools.jackson`. Check each API against the target version's migration guide. [Package and annotations rules](https://github.com/FasterXML/jackson/wiki/Jackson-Release-3.0)

Having both major versions present on the classpath simultaneously does not prove the endpoint is using the intended mapper. Inspect the converter actually handling responses and test over HTTP.

## 3. Manage Dependencies as a Compatible Set

In a Spring Boot application, start from the dependency set managed by your Boot version. Do not assume `jackson-core`, `jackson-databind`, and every module share identical version numbers simply because they all carry the Jackson name.

If there is a reason to override, evaluate the entire related set:

- Core, databind, and annotations.
- Modules for Java time, `Optional`, Kotlin, or other data types the application actually uses.
- Spring Data Web and serialization support modules.
- Spring HATEOAS if responses include hypermedia.
- Custom serializers, mixins, and third-party library integrations.

Boot publishes managed dependencies; the Jackson BOM provides a coordinated version set for Jackson artifacts. BOMs help manage versions, though they do not replace testing with Spring and your application. [Boot dependency management](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/index.html), [Jackson BOM](https://github.com/FasterXML/jackson-bom)

Do not resolve a `NoSuchMethodError` by bumping a single artifact and stopping as soon as the application boots. Identify which artifact supplies the loaded class and which version is selected at runtime, then re-verify the JSON contract.

There is no rule saying "Spring Data minor X must match Jackson minor X". The two projects have separate versioning schemes and compatibility matrices.

## 4. Choose an Intentional Representation Before Writing Assertions

Do not treat the default JSON of the `PageImpl` implementation as a long-term public contract. The implementation's serialization structure can change when libraries evolve.

Spring Data has provided `org.springframework.data.web.PagedModel` since 3.3 to give `Page` a more stable JSON representation. You can wrap explicitly with `new PagedModel<>(page)` or use `VIA_DTO` configuration for the corresponding serialization path. [Spring Data PagedModel API](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/web/PagedModel.html)

Distinguish clearly:

| Representation | Contract to test |
| --- | --- |
| Application-defined DTO | Fields, types, null policy, dates/times, and numbers |
| `org.springframework.data.web.PagedModel` | Content and `page` metadata |
| `org.springframework.hateoas.PagedModel` | Content, metadata, and hypermedia per media type |
| `Page` converted via `VIA_DTO` | Also verify the conversion configuration actually took effect |
| Direct entity or projection | Which properties actually appear and risk of pulling unintended data |

The examples below use **`org.springframework.data.web.PagedModel`**, not the same-named class from Spring HATEOAS.

A projection restricting data read from the store does not automatically guarantee contract-compliant JSON. Conversely, a DTO with only a few fields does not prove the query only selected a few columns.

## 5. Build Fixtures Capable of Catching Bugs

Test fixtures should include values prone to being altered by serialization:

- IDs larger than the safe integer range of some JavaScript clients.
- `BigDecimal` values with many digits.
- Fixed `Instant` values, never current wall-clock time.
- Vietnamese Unicode strings.
- Null fields and populated fields.
- A page whose metadata differs from the current element count.
- An empty page.

Illustrative API policy:

| Data | Chosen JSON representation |
| --- | --- |
| ID | String so clients preserve the exact identifier representation |
| Total | Number, preserving exact decimal value |
| CreatedAt | ISO-8601 string representing UTC instant |
| Null note | Omit the `note` field |
| Page content | `content` array |
| Metadata | `page` object with `size`, `number`, `totalElements`, `totalPages` |

These are decisions of the example, not mandatory formats for every API.

### 5.1. Illustrative DTO for Jackson 2

~~~java
package com.example.serialization;

import java.math.BigDecimal;
import java.time.Instant;

import com.fasterxml.jackson.annotation.JsonFormat;
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record OrderSummary(
    @JsonFormat(shape = JsonFormat.Shape.STRING) Long id,
    String reference,
    BigDecimal total,
    @JsonFormat(shape = JsonFormat.Shape.STRING) Instant createdAt,
    String note) {
}
~~~

`JsonFormat` expresses the ID and timestamp choices on this DTO. It does not impose a global policy on every `Long` or `Instant` across the application.

With Jackson 2, `java.time` support typically comes from the matching `JavaTimeModule`. Jackson 3 integrates Java time, JDK8 datatypes, and parameter names into databind; do not copy the 2.x module list verbatim to 3.x. [Jackson Java 8 modules](https://github.com/FasterXML/jackson-modules-java8)

### 5.2. Fixture Endpoint for Tests

The controller below returns fixed data to decouple representation tests from the database. It can live in test sources and be imported into the test context; there is no need to expose this endpoint in the deployed application.

~~~java
package com.example.serialization;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.PagedModel;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SerializationProbeController {

  @GetMapping(
      value = "/serialization-probe/orders",
      produces = MediaType.APPLICATION_JSON_VALUE)
  public PagedModel<OrderSummary> orders() {
    var first = new OrderSummary(
        9007199254740993L,
        "Đơn hàng thử nghiệm",
        new BigDecimal("12345678901234567890.12"),
        Instant.parse("2026-01-02T03:04:05Z"),
        null);

    var second = new OrderSummary(
        9007199254740994L,
        "Đơn hàng tiếp theo",
        BigDecimal.ZERO,
        Instant.parse("2026-01-03T00:00:00Z"),
        "Đã xác nhận");

    Page<OrderSummary> page = new PageImpl<>(
        List.of(first, second),
        PageRequest.of(0, 2),
        3);

    return new PagedModel<>(page);
  }

  @GetMapping(
      value = "/serialization-probe/orders/empty",
      produces = MediaType.APPLICATION_JSON_VALUE)
  public PagedModel<OrderSummary> empty() {
    return new PagedModel<>(
        Page.<OrderSummary>empty(PageRequest.of(0, 2)));
  }
}
~~~

Each public type is meant as a separate type in the same package. The fixture creates two items while `totalElements` equals 3, enabling tests to catch accidental metadata built solely from page content.

For the chosen JSON, the `total` field of the first item must be a number with value `12345678901234567890.12`; `id` must be the string `"9007199254740993"`. Comparing textual content without checking types can miss when those two fields change representation.

## 6. Mapper Tests to Diagnose DTO Issues

A focused JSON test can use `JsonTest` and the mapper supplied by the test context:

~~~java
package com.example.serialization;

import java.math.BigDecimal;
import java.time.Instant;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.json.JsonTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@JsonTest
class OrderSummaryJsonTest {

  @Autowired
  ObjectMapper mapper;

  @Test
  void serializesIdentifierTimeAndNullPolicy() throws Exception {
    var value = new OrderSummary(
        9007199254740993L,
        "Đơn hàng thử nghiệm",
        new BigDecimal("12.50"),
        Instant.parse("2026-01-02T03:04:05Z"),
        null);

    String json = mapper.writeValueAsString(value);
    JsonNode root = mapper.readTree(json);

    assertTrue(root.get("id").isTextual());
    assertEquals("9007199254740993",
        root.get("id").textValue());

    assertTrue(root.get("createdAt").isTextual());
    assertEquals("2026-01-02T03:04:05Z",
        root.get("createdAt").textValue());

    assertEquals("Đơn hàng thử nghiệm",
        root.get("reference").textValue());
    assertFalse(root.has("note"));
  }
}
~~~

`JsonTest` configures relevant JSON components within the test slice. If the application has serializer configurations or customizers outside that slice, include the necessary configuration in the test; do not build a fake configuration just to make assertions pass. [Boot 3.5 JSON test slice](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.json-tests)

Avoid creating `new ObjectMapper()` in tests and assuming the output represents the endpoint. A manually created mapper may lack modules, naming strategies, mixins, or customizations used by the application.

This DTO test helps narrow down root causes when errors occur. It does not yet test whether Spring MVC selects the right HTTP message converter.

## 7. Testing HTTP Responses with Application Configuration

HTTP tests exercise Spring MVC's response path, where HTTP message converters choose the mapper and write the body. That part cannot be replaced merely by serializing an object directly in a unit test. [Spring MVC HTTP message conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html)

The example below uses Boot 3.5's `SpringBootTest` and `AutoConfigureMockMvc`. The test context must be able to initialize the application configuration along with required test infrastructure. If the endpoint is secured, provide an authentication context matching the application.

~~~java
package com.example.serialization;

import java.math.BigDecimal;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(SerializationProbeController.class)
class PageSerializationContractTest {

  @Autowired
  MockMvc mvc;

  @Autowired
  ObjectMapper mapper;

  @Test
  void serializesPageContractThroughHttp() throws Exception {
    byte[] body = mvc.perform(
            get("/serialization-probe/orders")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
        .andReturn()
        .getResponse()
        .getContentAsByteArray();

    JsonNode root = readResponse(body);

    assertTrue(root.isObject());
    assertEquals(Set.of("content", "page"), fields(root));

    JsonNode rows = root.get("content");
    assertTrue(rows.isArray());
    assertEquals(2, rows.size());

    JsonNode first = rows.get(0);
    assertEquals(
        Set.of("id", "reference", "total", "createdAt"),
        fields(first));

    assertTrue(first.get("id").isTextual());
    assertEquals("9007199254740993",
        first.get("id").textValue());

    assertTrue(first.get("total").isNumber());
    assertEquals(0,
        new BigDecimal("12345678901234567890.12")
            .compareTo(first.get("total").decimalValue()));

    assertTrue(first.get("createdAt").isTextual());
    assertEquals("2026-01-02T03:04:05Z",
        first.get("createdAt").textValue());

    assertEquals("Đơn hàng thử nghiệm",
        first.get("reference").textValue());
    assertFalse(first.has("note"));
    assertEquals("Đã xác nhận",
        rows.get(1).get("note").textValue());

    JsonNode page = root.get("page");
    assertTrue(page.isObject());
    assertEquals(
        Set.of("size", "number", "totalElements", "totalPages"),
        fields(page));

    for (String name : List.of(
        "size", "number", "totalElements", "totalPages")) {
      assertTrue(page.get(name).isIntegralNumber());
    }

    assertEquals(2, page.get("size").intValue());
    assertEquals(0, page.get("number").intValue());
    assertEquals(3L, page.get("totalElements").longValue());
    assertEquals(2, page.get("totalPages").intValue());
  }

  @Test
  void emptyPageKeepsArrayAndMetadata() throws Exception {
    byte[] body = mvc.perform(
            get("/serialization-probe/orders/empty")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
        .andReturn()
        .getResponse()
        .getContentAsByteArray();

    JsonNode root = readResponse(body);

    assertTrue(root.get("content").isArray());
    assertEquals(0, root.get("content").size());
    assertEquals(2, root.get("page").get("size").intValue());
    assertEquals(0L,
        root.get("page").get("totalElements").longValue());
    assertEquals(0, root.get("page").get("totalPages").intValue());
  }

  private JsonNode readResponse(byte[] body) throws Exception {
    return mapper.reader()
        .with(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
        .readTree(body);
  }

  private static Set<String> fields(JsonNode node) {
    Set<String> result = new HashSet<>();
    node.fieldNames().forEachRemaining(result::add);
    return result;
  }
}
~~~

Key points in the test:

- The response is captured after MVC finishes serialization.
- Parsing bytes directly avoids Unicode decoding errors caused by choosing the wrong charset when reading responses.
- The reader uses `BigDecimal` for floating-point numbers so `double` precision loss does not taint assertions.
- Reader configuration applies only to response parsing; the test does not mutate the global mapper.
- Metadata distinguishes the current page's item count from total results.
- Exact field-set checks enforce the strictness chosen for this illustrative contract.

`SpringBootTest` combined with `AutoConfigureMockMvc` tests inside the web context without necessarily starting a real HTTP server. If you need to verify packaging, reverse proxies, or live network behavior, add an appropriate test layer. [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)

Code snippets in this lesson illustrate test design; they do not attest that tests were executed successfully in a specific environment.

## 8. Do Not Generate Expected JSON with the Same Bug as Actual

A weak assertion looks like:

~~~java
String expected = mapper.writeValueAsString(expectedObject);
String actual = mapper.writeValueAsString(actualObject);

assertEquals(expected, actual);
~~~

If the mapper renames a field or formats `Instant` into an unintended form on both sides, the comparison can still pass.

Expected assertions must express an independent contract:

- Field names are written explicitly.
- JSON types are checked before values.
- Expected fixtures or schemas are managed as a contract.
- Significant values are chosen to distinguish valid representations from broken ones.

Do not use `asText` to compare an ID and ignore whether actual is a number or a string. A conversion inside the assertion can mask the exact regression the test was meant to catch.

### 8.1. Compare Structure Rather Than Field Order

Key order inside a JSON object is typically not part of the business contract. Comparing raw full strings can fail merely because indentation or key order changed.

Compare structure, types, and values. However, element order inside result arrays may be part of the sorting contract, so do not arbitrarily turn every array into an unordered set when comparing.

For `BigDecimal`, clarify whether you are testing numeric value or character formatting. For instance, `12.5` and `12.50` have the same numeric value but different textual representations. If the API requires an exact two-decimal-place string, design that contract and test it explicitly rather than relying on incidental scale formatting of a JSON number.

### 8.2. Snapshots Must Have a Change Policy

Snapshots are useful when responses have many fields, but avoid:

- Automatically updating snapshots after every dependency upgrade.
- Stripping all differing fields before comparing.
- Normalizing numbers to strings in a way that ignores type changes.
- Ignoring all metadata just because one unexpected change occurred.
- Keeping dynamic data like current timestamps that make tests flaky.

A snapshot change must be evaluated by its impact on clients. For responses that allow optional fields to be added, you can assert required fields and forbidden fields rather than demanding complete key-set equality. Choose the strictness level before upgrading versions.

## 9. Testing VIA_DTO and HAL Mechanisms Separately

### 9.1. Explicit Wrapper Differs from Automatic Page Conversion

The fixture endpoint in this lesson returns `new PagedModel<>(page)`. Its test proves the wrapper's HTTP representation, but does not prove that configuration automatically converting every `PageImpl` to a DTO is active.

If the application relies on `VIA_DTO`, write a test for an endpoint actually returning `Page` using the configuration:

~~~java
@Configuration
@EnableSpringDataWebSupport(
    pageSerializationMode =
        EnableSpringDataWebSupport.PageSerializationMode.VIA_DTO)
class DataWebSerializationConfiguration {
}
~~~

`Configuration` belongs to `org.springframework.context.annotation`; `EnableSpringDataWebSupport` belongs to `org.springframework.data.web.config`.

The test must verify that the response from that exact `Page` path matches the contract structure. Having an `ObjectMapper` bean alone is insufficient proof that the page-converting module or setting took effect.

The wrapper's `content`/`page` metadata is defined by Spring Data's public representation and should not be replaced by a snapshot of all internal `PageImpl` getters. [PagedModel and VIA_DTO mode](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PagedModel.java)

### 9.2. HAL Requires the Right Converter and Media Type

If an endpoint uses `PagedResourcesAssembler` and `org.springframework.hateoas.PagedModel`:

- Send the appropriate `Accept` header, such as `application/hal+json`.
- Verify the actual `Content-Type`.
- Verify `_embedded` with the chosen collection relation.
- Verify page `_links` and, if included in the contract, item links.
- Test empty collections explicitly.
- Parse URIs to verify filters and pagination parameters in links.

A test using a plain JSON mapper might serialize the object yet lack the hypermedia structure clients expect. When multiple mappers or specialized converters exist, the mapper bean injected into a DTO test is not necessarily the mapper writing every response.

## 10. Data Matrix to Catch Changes After Upgrades

| Data axis | Examples | What to detect |
| --- | --- | --- |
| Identifier types | Large `Long`, `UUID` | Number/string flip or representation loss |
| Decimals | Large values, `0`, valid negatives | Rounding, type change, formatting rule shift |
| Date/time | UTC `Instant`, fractional seconds | Switch to numeric epoch, precision loss |
| Nulls | Null field, populated field | Null turned into omitted field or vice versa |
| Collections | Empty, single-element, multi-element | Array turned into null/object or order lost |
| Unicode | Vietnamese and other valid characters | Decoding errors or content alteration |
| Page | First, middle, last, and empty pages | Inconsistent metadata |
| HAL | Populated and empty items | Missing relations or links |
| Projection/DTO | Published fields only | Out-of-contract getters or properties appearing |
| Store-specific types | Real types used by the API | Missing module or semantically wrong representation |

Include only types that actually appear in your API in the test suite you maintain. There is no need to turn application tests into a re-test of the entire Jackson library.

For `LocalDateTime`, do not assume it carries a timezone or has the same meaning as `Instant`. Fixtures and assertions must reflect the DTO's actual data domain.

For auditing, test `createdAt`/`modifiedAt` formatting in the DTO separately from whether store auditing populated the timestamps accurately. Correct serialization does not prove auditing works.

## 11. When Migrating from Jackson 2 to Jackson 3

A verifiable process:

1. Identify the Spring/Boot/Spring Data platform supporting the target major version.
2. Record resolved dependencies and the JSON contract of the current version.
3. Prepare a separate test environment with the target dependency set.
4. Migrate APIs, custom serializers, modules, and configuration per the target major's migration guide.
5. Run the same contract fixtures on both environments.
6. Compare differences in fields, types, metadata, media types, and errors.
7. Decide which differences must remain backward-compatible and which constitute intentional contract changes.

Do not force two incompatible API sets into the same test and use a test-built mapper as a stand-in for both applications' HTTP paths.

In Jackson 3, many APIs and defaults changed. Do not merely swap the `ObjectMapper` import and assume custom serializers, module configurations, or test helpers will compile and behave identically. Boot 4 documentation uses `JsonMapper` and Jackson 3 serializer APIs for corresponding JSON configurations. [Boot Jackson 3 integration](https://docs.spring.io/spring-boot/4.0/reference/features/json.html)

Newer Spring Data lines have dedicated Jackson 3 infrastructure. When changing versions, consult the exact documentation for the selected Spring Data line; do not grab a module name from a Jackson 2 example and force it onto the new major version. [Spring Data Jackson modules](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)

The goal is verifying the same contract across the respective runtimes. It does not require every internal implementation detail of the mappers to be identical.

## 12. Diagnosing Errors by Layer

| Symptom | Possible cause to investigate | Useful verification step |
| --- | --- | --- |
| `NoSuchMethodError` or `NoClassDefFoundError` | Incompatible dependencies or modules | Identify exact runtime class/artifact |
| DTO test fails on `Instant` | Missing type support or date/time config | Inspect modules and fixture with context mapper |
| DTO test passes yet HTTP test fails | Different converter, media type, or mapper | Observe endpoint through real MVC context |
| Fields disappear after upgrade | Naming, visibility, or annotation changes | Compare exact property set and DTO types |
| Total wrong in assertions | Precision loss while parsing or mapper format shift | Read with appropriate reader and check types |
| Unicode wrong only in tests | Reading bytes with wrong charset | Parse JSON bytes or explicitly decode UTF-8 |
| `Page` returns extra internal fields | Using implementation as contract | Use stable representation and test the right path |
| HAL lacks `_embedded` or `_links` | Hypermedia serializer/converter mismatch | Check media type config and HTTP response |
| Entity triggers queries while writing JSON | Lazy getters or relationships accessed | Use appropriate DTOs and monitor full-response I/O |

You can log mapper classes and versions in test diagnostics. However, asserting a list of module IDs or version strings is no substitute for behavioral assertions.

Do not handle failures by disabling checks wholesale, letting serializers emit empty objects, or catching all errors to return empty lists. Such changes can mask contract regressions.

## 13. Limits of Each Layer of Evidence

| Evidence | What it proves | What it does not prove |
| --- | --- | --- |
| DTO unit test | Annotations/serializers with the test's mapper | The live endpoint's mapper |
| `JsonTest` | JSON config within the test slice | All application-wide configs and converters |
| `MockMvc` in application context | Response through initialized MVC path | Proxy/network behavior or packaging differences |
| HTTP test on packaged artifact | Deployed runtime response under test | Correctness of all business queries |
| Consumer test with fixtures | How clients interpret the contract | Whether the server loaded the right source data |

Serialization tests do not confirm derived queries have the right predicates, database pagination works correctly, or access control is enforced. Those behaviors require evidence at their respective layers.

Conversely, a repository integration test returning the right DTO does not prove null policies, timestamp formatting, and HTTP metadata survived a dependency upgrade intact.

## 14. Self-Check

1. Why is an application starting cleanly insufficient to conclude Jackson is compatible with the API contract?
2. Which application configurations might `new ObjectMapper()` in a test miss?
3. Why check that `id` is a string before asserting its value?
4. How can a test reader lose `BigDecimal` precision?
5. How does testing explicit `PagedModel` differ from testing `VIA_DTO`?
6. Why does HAL require separate media type and converter testing?
7. When upgrading Jackson major versions, why not rewrite every import with global search-and-replace?
8. By what criteria should snapshot changes after a dependency upgrade be evaluated?
9. Which tests help distinguish mapper bugs, MVC bugs, and query bugs?

A useful serialization test suite pairs a supported version set with real published data and representations. Mapper tests pinpoint causes, while HTTP tests ensure fields, types, metadata, and media types continue serving clients properly after configurations or libraries change.
