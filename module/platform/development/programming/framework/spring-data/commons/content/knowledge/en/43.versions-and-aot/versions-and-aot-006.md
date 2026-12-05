# Jackson Changes, PagedModel, and Web Formats

## 1. The Problem: Upgrading a Library Yet Accidentally Changing the API

In Spring Data Commons, `Page`, `Pageable`, `Sort`, and repository abstractions unify how data is queried. When a controller returns results over HTTP, there is another contract to keep stable: the JSON that clients receive.

These two contracts are related but not identical. `Page<ProductView>` is a Java type describing a page of data; the JSON structure of the response depends on the response model, web configuration, and Jackson version in use. An application may still compile, query correctly, and return HTTP 200 after an upgrade, yet break clients because field names or the location of pagination metadata changed.

This lesson belongs to the **Versions and AOT** section of **SPRING_DATA_COMMONS**. Its focus is how Jackson changes affect the web layer, the role of `org.springframework.data.web.PagedModel`, and how to build controllable paginated responses when upgrading versions or running a native image. The examples use shared Spring Data abstractions; they do not depend on a specific storage mechanism such as JPA or MongoDB.

After this lesson, you should be able to distinguish:

- A data page in Java vs. the public JSON format.
- Serializing `PageImpl` directly vs. converting the page to a DTO.
- Spring Data's `PagedModel` vs. Spring HATEOAS's `PagedModel`.
- A Jackson library change vs. a decision to change the API contract.
- JSON testing on the JVM vs. verifying execution paths in a native image.

## 2. Three Layers That Determine the Final Response

Suppose a repository returns a page of products. The data flow can be described as follows:

```text
Repository or service
    |
    | Page<Product> or Page<ProductView>
    v
Controller and response model
    |
    | Page, PagedModel, or custom DTO
    v
HTTP message converter with Jackson
    |
    | JSON, field names, number types, date-time formats
    v
Web client, mobile app, API consumer
```

Spring Data Commons provides abstractions such as `Page`, `PageImpl`, `PageRequest`, and `Sort`. Jackson maps objects to JSON through the HTTP message conversion mechanism. Spring HATEOAS, if used, adds link and resource representation models.

Therefore, you cannot infer that "if the repository does not change, the JSON does not change." You must examine the response type, registered Jackson modules, mapper configuration, and media type.

| Layer | Examples | What Must Stay Explicit |
| --- | --- | --- |
| Query | `findAll(Pageable)` | Data, ordering, criteria, and total element count |
| Java result model | `Page<ProductView>` | Content and pagination info |
| Response model | `PagedModel<ProductView>` | Public structure that clients will consume |
| Serialization | Jackson and HTTP converters | How fields, numbers, date-times, and `null` are represented |
| Protocol | `application/json`, HAL if any | Actual representation and content negotiation mechanism |

## 3. How Does Jackson Change Across Versions?

### 3.1. Distinguishing Spring Data, Spring Boot, and Jackson

Spring Data Commons belongs to a Spring Data version line. Spring Boot usually manages compatible version combinations of Spring Framework, Spring Data, Jackson, and related libraries through dependency management.

Do not handle a major upgrade by replacing `jackson-databind` alone and assuming the entire web layer has been upgraded correspondingly. Compiled code might reference one Jackson line while HTTP converters or extension modules still belong to another.

Several milestones help guide reading your project's code and documentation:

| Version Line | Points to Note |
| --- | --- |
| Spring Data Commons before 3.3 | Lacks the `PagedModel` and `VIA_DTO` mechanism introduced in 3.3; application-defined DTOs or Spring HATEOAS can be used |
| Spring Data Commons from 3.3 | Provides `org.springframework.data.web.PagedModel` and `PageSerializationMode.VIA_DTO` to represent pages via DTO |
| Spring Data 3.x with Jackson 2 | Requires APIs and modules compatible with Jackson 2 |
| Spring Data 4.x / Spring Framework 7 | Transitions toward the Jackson 3 line; check converters, modules, and customizations for the exact version in use |

This table outlines design milestones, not a dependency list to copy. A project's specific versions must follow the chosen BOM and dependency management. Configuring Jackson 2 support in a newer stack must also be treated as an intentional choice, not inferred merely from classes still existing on the classpath.

### 3.2. Changing Packages Is Not Just Changing Imports

An obvious change when moving from Jackson 2 to Jackson 3 is that many core and databind APIs change namespaces:

```java
// Example mapper type in Jackson 2
com.fasterxml.jackson.databind.ObjectMapper

// Example mapper type in Jackson 3
tools.jackson.databind.ObjectMapper
```

Do not apply a global find-and-replace from `com.fasterxml.jackson` to `tools.jackson`. Annotations are a key exception: Jackson 3 continues using annotations in the `com.fasterxml.jackson.annotation` namespace. Evaluate each actual dependency and API.

Two mapper classes may share the same short name yet are two different Java types. Likewise, a module or serializer written for Jackson 2 does not become a Jackson 3 module merely by changing a few imports. During migration, review:

- Which mapper is actually used by the HTTP converter.
- Which modules are registered on that mapper.
- Whether extension points, builders, or customizers still match the new version.
- Whether custom serializers/deserializers have been migrated to compatible APIs.
- Whether date-time, enum, naming strategy, and `null` handling configurations retain their semantics.

A custom mapper bean you create is not necessarily the mapper handling controller responses. Verify the real HTTP path instead of calling only a standalone mapper built inside a unit test.

### 3.3. Changing Jackson Does Not Require Changing Public JSON

Upgrading Jackson is an infrastructure change. Choosing a new response structure is an API contract change. Both can happen in the same rollout, yet they must be evaluated separately.

For example, clients may rely on:

```text
content[*].id
content[*].name
page.number
page.size
page.totalElements
page.totalPages
```

If these paths, data types, and meanings are preserved, swapping the underlying mapper does not necessarily force clients to change code. Conversely, even moving `totalElements` from top level into `page.totalElements` is a change clients must know about, even though the queried data is identical.

## 4. Why Should PageImpl's JSON Not Be Treated as a Long-Term Contract?

`Page` is an interface describing a page. `PageImpl` is a commonly used implementation holding the content and metadata of that page.

An easy controller to write looks like:

```java
@GetMapping("/products")
public Page<ProductView> products(Pageable pageable) {
    return productService.search(pageable);
}
```

Depending on configuration, Jackson can serialize the `PageImpl` object directly. The resulting JSON may expose Java properties such as `pageable`, `sort`, `first`, `last`, `numberOfElements`, and other fields.

The issue is not whether the JSON is readable. The issue is that the shape of an implementation class is not a stable web contract guaranteed to clients. Changes to implementations, accessors, or serialization support across versions can affect that representation.

In versions that log a warning when serializing `PageImpl` directly, treat the warning as a signal to take control of the response model. Silencing the log only removes the signal; it does not produce a stable JSON contract.

A common reasoning error is assuming that declaring the return type `Page<ProductView>` hides the implementation from Jackson. Declaring an interface does not turn the runtime object into a public DTO. The serialization path still needs explicit design.

## 5. Spring Data's PagedModel: A JSON Wrapper for Page

### 5.1. Using the Right Class

The class to use in this section is:

```java
import org.springframework.data.web.PagedModel;
```

This is Spring Data's DTO for paginated representation, introduced in Spring Data Commons 3.3. It wraps a `Page` to output content alongside pagination metadata in a simple structure.

The example below assumes `ProductService.search(Pageable)` already exists and returns `Page<ProductView>`. The service is responsible for querying and mapping data; Spring Data Commons does not provide an implementation for this service itself.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record ProductView(Long id, String name) {}

@RestController
@RequestMapping("/products")
class ProductController {

    private final ProductService productService;

    ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping
    PagedModel<ProductView> products(
            @PageableDefault(
                    size = 2,
                    sort = "name",
                    direction = Sort.Direction.ASC)
            Pageable pageable) {

        Page<ProductView> page = productService.search(pageable);
        return new PagedModel<>(page);
    }
}
```

Example request:

```http
GET /products?page=0&size=2&sort=name,asc
Accept: application/json
```

If there are 5 products in total and the first page contains 2 products, the response under this model looks like:

```json
{
  "content": [
    { "id": 101, "name": "Keyboard" },
    { "id": 102, "name": "Mouse" }
  ],
  "page": {
    "size": 2,
    "number": 0,
    "totalElements": 5,
    "totalPages": 3
  }
}
```

The order of properties in JSON is not part of the contract's semantics. What must be preserved are field names, value types, structure, and meaning.

### 5.2. Reading Metadata Accurately

| Field | Meaning |
| --- | --- |
| `content` | List of elements on the current page |
| `page.size` | Page size reported by the pagination model; not always equal to the number of elements in `content` |
| `page.number` | Page index in the `Page` model, normally zero-based |
| `page.totalElements` | Total number of elements in the result set according to `Page` |
| `page.totalPages` | Total number of pages according to `Page` metadata |

The last page in the example may have `content` with only 1 element while `page.size` remains 2. Clients must not treat `page.size` as the actual count of elements displayed on the current page.

If the application enables 1-based page parameter input in the web resolver, that does not automatically turn `Page.getNumber()` into a 1-based value. Distinguish the HTTP input convention from the `Page` object's convention and document the response convention explicitly.

### 5.3. What Does PagedModel Not Do on Behalf of the Repository?

`new PagedModel<>(page)` switches the representation model; this operation does not execute queries, count records, or optimize database statements.

If the query producing `Page` must run a count query to determine the total element count, that cost belongs to the repository or service layer. Changing the response from `Page` to `PagedModel` does not eliminate count cost.

This model also does not automatically:

- Add HTTP navigation links.
- Output the full `Sort` configuration in the response.
- Validate which properties are allowed for sorting.
- Convert entities into DTOs or hide sensitive fields.
- Standardize date-time and decimal formatting for individual items.

The pagination envelope is better controlled, while the contract of each item remains the application's design responsibility. If an API needs to echo sort criteria, navigation links, or a request trace ID, choose a response model that includes those fields.

## 6. VIA_DTO: Centralized Conversion at the Web Layer

Starting with Spring Data Commons 3.3, you can enable page-to-DTO conversion via web support configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

import static org.springframework.data.web.config.EnableSpringDataWebSupport
        .PageSerializationMode.VIA_DTO;

@Configuration
@EnableSpringDataWebSupport(pageSerializationMode = VIA_DTO)
class SpringDataWebConfiguration {
}
```

With the appropriate support configuration, `PageImpl` instances are handled through the DTO representation instead of exposing the implementation shape directly. Controllers can continue declaring `Page<ProductView>` while responses use the `content` and `page` structure.

Distinguish the two options:

| Option | Decision Scope | Code Readability |
| --- | --- | --- |
| Returning `new PagedModel<>(page)` | Per endpoint or response mapping layer | Return type clearly shows the public model |
| Enabling `PageSerializationMode.VIA_DTO` | Centralized in web configuration | Endpoints returning `Page` can have their representation converted at serialization |

There is no need to wrap manually just to duplicate an already applied conversion setting. Conversely, wrapping directly is explicit when you want per-endpoint control and want the response type readable right in the controller.

In a Spring Boot application, inspect existing auto-configuration and web configuration before adding `@EnableSpringDataWebSupport`. Manually enabling it can affect how Boot applies resolver configuration and related properties. Do not stack overlapping configurations assuming all `Pageable` settings will still combine as before.

The `DIRECT` mode corresponds to direct page serialization. It is not a solution for keeping `PageImpl`'s JSON shape stable across versions.

One point to evaluate when upgrading legacy systems: enabling `VIA_DTO` can move metadata previously at the top level into the `page` object. This is a response change that must be tested and coordinated with clients. "Recommended configuration" does not mean every active consumer is automatically compatible.

## 7. Distinguishing the Two Classes Named PagedModel

Spring Data and Spring HATEOAS both have classes with the same short name. IDE auto-import picking the wrong one is a frequent source of errors.

| Characteristic | Spring Data Commons | Spring HATEOAS |
| --- | --- | --- |
| Full name | `org.springframework.data.web.PagedModel` | `org.springframework.hateoas.PagedModel` |
| Primary role | Simple DTO wrapping `Page` | Paginated resource model capable of holding links |
| Typical contents | `content` and `page` | Resource content, metadata, links; representation depends on media type config |
| Typical usage | `new PagedModel<>(page)` or `VIA_DTO` | Use an assembler such as `PagedResourcesAssembler` to build the model |
| Automatically becomes HAL? | No | Requires HATEOAS integration and representation configuration |

If the API requires clients to navigate via `self`, `next`, `prev` links, you can use Spring HATEOAS and the corresponding assembler mechanism. With HAL, responses typically include structures such as `_links` and `_embedded`; link relation names and representation details depend on configuration.

Do not switch from Spring Data's DTO to HAL and treat it as an internal change. A client reading `content` will not automatically find data inside `_embedded`. Treat media type, response model, and API documentation as a unified whole.

## 8. When Is an Application-Defined Pagination DTO Needed?

If your organization already has its own API contract—such as `items`, `meta`, and version info—you can preserve that contract with an application-owned DTO.

```java
import java.util.List;

import org.springframework.data.domain.Page;

public record PageResponse<T>(
        List<T> items,
        PageInfo meta) {

    public static <T> PageResponse<T> from(Page<T> page) {
        return new PageResponse<>(
                List.copyOf(page.getContent()),
                new PageInfo(
                        page.getNumber(),
                        page.getSize(),
                        page.getTotalElements(),
                        page.getTotalPages()));
    }

    public record PageInfo(
            int number,
            int size,
            long totalElements,
            int totalPages) {
    }
}
```

This DTO intentionally defines a different contract from Spring Data's `PagedModel`. If consumers currently rely on `items` and `meta`, switching to `content` and `page` is still a contract change, even though the new model is clean.

You can choose based on practical needs:

- Use Spring Data's `PagedModel` DTO when you want a simple page representation aligned with Spring Data's built-in support.
- Use Spring HATEOAS when the API needs a hypermedia resource model and navigation links.
- Use a custom DTO when the API contract is independently standardized or requires domain-specific metadata.

Whichever option you choose, put item DTOs inside the page instead of returning entities directly. Spring Data projections can help select which data to fetch, yet projections do not decide the entire public API policy. In particular, interface projections can use proxies; carefully review exposed fields and native support.

## 9. Web Changes to Watch Beyond the Envelope

### 9.1. Date-Times, Numbers, Enums, and Nulls

Stabilizing `content` and `page` solves only part of the contract. When upgrading Jackson or changing mapper configuration, inspect the data inside `content` as well.

| Data | Example Changes to Detect |
| --- | --- |
| Date-times | Strings with offsets turning into offset-less strings; timestamps turning into strings or vice versa |
| Monetary values | JSON numbers becoming strings; rounding convention changes at the application layer |
| Enums | Java constant names differing from published business codes |
| `null` values | Fields appearing with `null` becoming omitted fields |
| Field names | `totalAmount` becoming `total_amount` due to a naming strategy |
| Identifiers | Clients mishandling large integers due to JavaScript numeric limits |

This table lists scenarios to verify, not claims that every Jackson upgrade automatically causes them. Do not use JSON character counts to conclude whether two responses are compatible.

### 9.2. Request Parameters Remain a Separate Contract

`PagedModel` describes output. It does not directly determine how request `page`, `size`, and `sort` parameters bind into `Pageable`.

Verify separately:

- Parameter names and prefixes/qualifiers if an endpoint has multiple `Pageable` parameters.
- Whether input page index is 0-based or 1-based.
- Default page size and maximum page size.
- How requests with invalid size or page numbers are handled.
- Permitted sort properties and how deterministic ordering is guaranteed.

For example, sorting solely by `name` may not produce deterministic ordering when multiple products share the same name. With continuously changing data, design appropriate ordering, usually appending a tiebreaker key such as `id`. That is a query and pagination concern, not solved merely by changing serializers.

### 9.3. Do Not Force Slice or Cursor Into a Fake Page

`Page` carries total element count and total page count. `Slice` is typically used when you only need to know whether a next slice exists, while `Window` and scroll positions serve other traversal patterns.

Spring Data's `PagedModel` is built around `Page`. Do not fabricate `totalElements` or `totalPages` just to squeeze a `Slice` result into that envelope. APIs using slices or cursors should have response models representing the information actually available, such as `hasNext` or a continuation token.

## 10. Testing the JSON Contract Over HTTP

The following example illustrates testing the controller response from section 5. It assumes the application and test context already have `ProductService`, Spring MVC, Jackson, and test libraries matching the project's dependency management.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ProductPageContractTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ProductService productService;

    @Test
    void returnsProductPageContract() throws Exception {
        var pageable = PageRequest.of(0, 2, Sort.by("name"));
        var page = new PageImpl<>(
                List.of(
                        new ProductView(101L, "Keyboard"),
                        new ProductView(102L, "Mouse")),
                pageable,
                5);

        when(productService.search(any())).thenReturn(page);

        mvc.perform(get("/products")
                        .param("page", "0")
                        .param("size", "2")
                        .param("sort", "name,asc")
                        .accept(MediaType.APPLICATION_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content.length()").value(2))
                .andExpect(jsonPath("$.content[0].id").value(101))
                .andExpect(jsonPath("$.content[0].name").value("Keyboard"))
                .andExpect(jsonPath("$.page.number").value(0))
                .andExpect(jsonPath("$.page.size").value(2))
                .andExpect(jsonPath("$.page.totalElements").value(5))
                .andExpect(jsonPath("$.page.totalPages").value(3))
                .andExpect(jsonPath("$.pageable").doesNotExist());
    }
}
```

This test example uses Spring Boot 3 test package layout along with `@MockitoBean` available in Spring Framework 6.2+; it is not verbatim code for every version line. When moving to Spring Boot 4, update test dependencies and imports according to that line's test module structure. What must be preserved during migration are the JSON contract assertions and testing through the actual web configuration.

This test verifies the envelope and items for a non-empty case. It does not verify database queries because the service is mocked. To verify the full query path, write a separate integration test with controlled data.

Additional cases should be chosen based on API risk:

| Case | What to Confirm |
| --- | --- |
| No results | `content` is an empty array; metadata matches the `Page` returned by the service |
| Partial last page | `content.length` can be smaller than `page.size` |
| Out-of-range page | Response and metadata follow application policy |
| DTO with date-times, enums, `null` | Representation matches the published contract |
| `VIA_DTO` enabled | Endpoints returning `Page` actually go through the expected conversion |
| Client requests another media type | Does not accidentally switch to an unsupported representation |
| Upgrading Jackson or Spring Data | JSON paths used by consumers remain valid |

Do not test only with a standalone `ObjectMapper`: such a test may omit Spring Data modules or differ from the HTTP converter's mapper. Nor should you assert only HTTP 200: success status does not prove clients can parse the payload.

## 11. Relationship to AOT and Native Image

AOT and native image make types discoverable at build time more important. A runtime-registered serializer, a DTO only discovered through reflection, or a dynamically generated projection can work on the JVM yet fail in a native binary without corresponding support.

For paginated responses, watch three type groups:

1. Envelopes such as `PagedModel` or `PageResponse`.
2. Items such as `ProductView`, along with nested types inside them.
3. Jackson extensions such as custom serializers, deserializers, and modules.

Declaring concrete response types like `PagedModel<ProductView>` or `PageResponse<ProductView>` expresses type information more clearly than `Object` or raw types. However, explicit generics do not guarantee every dynamic path and custom module is handled automatically by AOT.

When an application DTO is not discovered by automatic analysis, Spring provides annotations to register binding hints, for example:

```java
import org.springframework.aot.hint.annotation.RegisterReflectionForBinding;
import org.springframework.context.annotation.Configuration;

@Configuration
@RegisterReflectionForBinding(ProductView.class)
class ProductBindingHints {
}
```

This is an example for a case with a specific hint need. You do not need to add hints to every DTO out of habit, and a hint for `ProductView` does not replace registering the right Jackson module or ensuring the envelope is supported. For nested types, proxies, or custom serializers, analyze actual usage paths and the version's hint mechanism.

When switching Jackson versions, re-verify native execution. Hints or registrations targeting a Jackson 2 class do not transfer automatically to a Jackson 3 class with a different fully qualified name. Likewise, a successful native build does not prove the endpoint works: invoke the endpoint and inspect the JSON payload returned by the native binary.

Distinguish two conclusions:

- Passing JVM tests verifies behavior in that JVM runtime and test configuration.
- Testing on the native image verifies behavior of the natively compiled binary along the exercised paths.

One conclusion does not imply the other.

## 12. A Controllable Upgrade Process

### Step 1: Lock Down the Current Contract

Capture representative responses and document which fields consumers read. Include page metadata, item structure, and media types. If OpenAPI specs or generated clients exist, compare schemas against real payloads.

### Step 2: Choose the Target Response Model

Decide between Spring Data's `PagedModel`, HATEOAS, or a custom DTO. Identify which endpoints still return `Page` directly and whether centralized `VIA_DTO` should be applied.

If the target model changes JSON paths, plan consumer updates or API versioning. Do not flip it globally just because an upgrade starts logging warnings.

### Step 3: Upgrade a Compatible Dependency Combination

Use the BOM or dependency management of the chosen stack. Review converters, mappers, modules, and custom extensions as well. If a project includes both Jackson 2 and Jackson 3 for integration reasons, clearly define which stack serves each path.

### Step 4: Verify Requests and Responses

Run HTTP contract tests with first page, last page, empty data, and serialization-sensitive item types. Re-check `Pageable` settings, page size limits, and sorting when web configuration changes.

### Step 5: Verify Native If the Product Uses It

Build and invoke representative endpoints in the native environment. Add hints only once a specific need is identified; also verify custom serializers and projections are properly supported.

### Step 6: Update API Documentation and Consumers

If the JSON stays unchanged, documentation should continue reflecting the exact contract. If the JSON changes, coordinate schema, client, and migration guide updates accordingly. Successfully replacing a mapper does not automatically update frontend code or SDKs reading the old structure.

## 13. Quick Troubleshooting for Common Issues

| Symptom | Possibilities to Check | Resolution |
| --- | --- | --- |
| Clients no longer find `totalElements` at root | Switched from direct representation to DTO | Check new path `page.totalElements` and compatibility plan |
| JSON still has `PageImpl` internal structure | Conversion is not applied on the real HTTP path | Check response type, web support, modules, and converters in use |
| Custom mapper has no effect on response | HTTP converter uses a different mapper | Check converter configuration and version-specific customization points |
| Module fails to compile after upgrade | Jackson 2 and 3 APIs are mixed | Determine the Jackson line and migrate extensions to compatible APIs |
| JSON shows `_embedded` instead of `content` | HATEOAS/HAL representation is being used | Check imports, assemblers, media types, and endpoint contract |
| `page.size` is larger than item count | On the last or partially filled page | Use `content` length for the actual received item count |
| UI is off by one page | Input convention, `Page`, and UI disagree | Check 0/1-based conventions at each boundary |
| Works on JVM but native fails serialization | Missing dynamic type support, hints, or modules | Check DTO types, extensions, and execution path in the native binary |
| Total pages is wrong despite valid JSON shape | Metadata from query or `Page` construction is wrong | Check total element count and repository/service logic |

## 14. Applied Exercise

An API currently returns `Page<ProductView>` directly. The frontend reads `response.content` and `response.totalElements`. The backend team upgrades Spring Data and enables `VIA_DTO`; the new JSON contains `content` alongside `page.totalElements`.

Perform the following analysis steps:

1. Point out the change that breaks the frontend even though the backend still returns HTTP 200.
2. Choose between preserving the old contract with a custom DTO or migrating consumers to the new contract.
3. Write assertions for the total elements path and page numbering convention.
4. Add a date-time or enum field to the item and identify what must be verified when changing Jackson lines.
5. If the API runs natively, identify which serialization paths must be invoked after building.

The core takeaway of this exercise is separating three decisions: upgrading dependencies, choosing a response model, and changing consumers. `PagedModel` helps control paginated representation, while API stability depends on the full JSON contract your application actively maintains.