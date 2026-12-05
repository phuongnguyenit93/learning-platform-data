# pageSerializationMode = VIA_DTO by Supported Version

## 1. The Problem with Returning Page Directly Over HTTP

In the **Web Result Representation** chapter of the **SPRING_DATA_COMMONS** module, it is important to distinguish paginated results at the Java layer from the JSON contract consumed by clients.

`Page<T>` describes a page's content along with information such as page number, page size, and total number of elements. `PageImpl<T>` is a common implementation of that contract. When a controller returns a `PageImpl` object, the serializer can inspect internal properties of the implementation and include them in the JSON.

For example, an older response might have a condensed form like:

```json
{
  "content": [
    { "id": 101, "name": "Keyboard" },
    { "id": 102, "name": "Mouse" }
  ],
  "number": 0,
  "size": 2,
  "totalElements": 5,
  "totalPages": 3,
  "first": true,
  "last": false
}
```

This merely illustrates one possible shape, not a schema guaranteed across all versions. If clients depend on properties originating from the implementation, upgrading the library can alter the JSON even when the query logic remains identical.

`pageSerializationMode = VIA_DTO` enables using a dedicated representation model when writing JSON. The goal is to decouple the web contract from `PageImpl`'s internal API, as explained in [Commons' Page representation documentation](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/core-extensions-web.html).

After this lesson, you will be able to:

- Identify versions supporting `VIA_DTO` and distinguish them from versions supporting the Spring Boot property.
- Enable the mode via the appropriate annotation or Boot configuration.
- Correctly interpret the `content` and `page` structure of the response.
- Choose explicit `PagedModel` wrapping or a custom DTO when needed.
- Plan migrations for an API contract currently used by clients.

## 2. DIRECT and VIA_DTO

The configuration enum resides inside `EnableSpringDataWebSupport`:

```java
org.springframework.data.web.config.EnableSpringDataWebSupport.PageSerializationMode
```

The two options have distinct meanings:

| Mode | How representation is handled | Consequence for the web contract |
| --- | --- | --- |
| `DIRECT` | Writes `PageImpl` directly | JSON depends on implementation properties visible to the serializer |
| `VIA_DTO` | Converts `PageImpl` representation via Commons' `PagedModel` | Response has a dedicated pagination model layer for JSON |

The annotation API keeps `DIRECT` as the default for backward compatibility. Having a supporting library does not mean the application has actively opted into `VIA_DTO`. The introduction milestone and default are documented in [EnableSpringDataWebSupport API](https://docs.spring.io/spring-data/relational/reference/data-commons/3.5/api/java/org/springframework/data/web/config/EnableSpringDataWebSupport.html); the meaning of both modes is in [PageSerializationMode API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/web/config/EnableSpringDataWebSupport.PageSerializationMode.html).

The processing flow can be visualized as:

```text
Repository or service creates Page<T>
                 |
                 v
Application chooses the data type of each element
                 |
                 v
Controller returns Page<DTO>, which in practice may be PageImpl<DTO>
                 |
                 v
HTTP message converter uses mapper integrated with Spring Data
                 |
                 v
VIA_DTO converts representation to PagedModel<DTO>
                 |
                 v
JSON: content + page
```

This is a representation step during serialization. The object returned by the repository still follows its Java contract; the configuration does not change the repository's return type to `PagedModel`.

The "DTO" in `VIA_DTO` primarily refers to the pagination wrapper model. Elements `T` inside `content` still need to be chosen or mapped appropriately by the application.

## 3. Two Version Milestones to Check Separately

### 3.1. Spring Data Commons Milestone

`EnableSpringDataWebSupport.pageSerializationMode` and `org.springframework.data.web.PagedModel` were introduced in **Spring Data Commons 3.3**. The `Since: 3.3` note is recorded in the annotation API and [PagedModel source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/web/PagedModel.java).

| Commons version | Approach |
| --- | --- |
| Before 3.3 | The annotation attribute is unavailable or Commons' `PagedModel` does not exist yet; choose a custom pagination DTO or a solution supported by that version |
| From 3.3 onward, with the API above | Can choose `VIA_DTO` or explicitly wrap with `org.springframework.data.web.PagedModel` |
| When moving to another major line | Cross-check the API and serializer integration of that line, especially when changing Jackson stacks |

The examples below focus on Spring MVC, Java 17, and the Jackson mechanism in Commons 3.3–3.5. Do not take internal integration code from one version line and apply it verbatim to a line using a different serializer.

Check the actual resolved dependency version. Version numbers declared in a project can be affected by BOMs or dependency management. Do not arbitrarily bump Commons alone inside a synchronized ecosystem just to add one configuration attribute.

### 3.2. Spring Boot Property Milestone

The property:

```properties
spring.data.web.pageable.serialization-mode=via-dto
```

has a different support milestone than the Commons API.

| Boot case | What to know |
| --- | --- |
| Boot 3.3.x | Corresponding Commons already has the new representation API, but do not assume Boot provides the property above |
| Boot 3.4.x and 3.5.x | Has property `spring.data.web.pageable.serialization-mode`; requires corresponding auto-configuration to be active |
| Other Boot lines or overridden dependencies | Cross-check property docs and serializer integration for the exact running version |

Checking official source code: `SpringDataWebProperties` in [Boot 3.3.0](https://raw.githubusercontent.com/spring-projects/spring-boot/v3.3.0/spring-boot-project/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/data/web/SpringDataWebProperties.java) and [Boot 3.3.13](https://raw.githubusercontent.com/spring-projects/spring-boot/v3.3.13/spring-boot-project/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/data/web/SpringDataWebProperties.java) does not yet have `serializationMode`; [Boot 3.4.0](https://raw.githubusercontent.com/spring-projects/spring-boot/v3.4.0/spring-boot-project/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/data/web/SpringDataWebProperties.java) includes this property.

Therefore, the issue "property configured yet JSON keeps the old shape" can stem from the Boot integration layer, even when Commons is new enough to compile the `pageSerializationMode` annotation.

## 4. Enabling via Annotation

When the application explicitly manages Spring Data web support configuration, you can use:

```java
package example.catalog;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;
import org.springframework.data.web.config.EnableSpringDataWebSupport.PageSerializationMode;

@Configuration
@EnableSpringDataWebSupport(
        pageSerializationMode = PageSerializationMode.VIA_DTO)
public class DataWebRepresentationConfiguration {
}
```

Or use a static import to write it more concisely:

```java
import static org.springframework.data.web.config.EnableSpringDataWebSupport
        .PageSerializationMode.VIA_DTO;

@Configuration
@EnableSpringDataWebSupport(pageSerializationMode = VIA_DTO)
class DataWebRepresentationConfiguration {
}
```

These are two alternative ways to write the same configuration; do not declare two classes with the same name simultaneously. The second snippet reuses the `Configuration` and `EnableSpringDataWebSupport` imports from the first.

The configuration class must be loaded into the application's web context. With manual MVC setup, MVC infrastructure and JSON message converters must still be configured properly. This annotation does not create repositories, controllers, or data store connections.

In Boot, adding the annotation is a decision to explicitly manage Spring Data web configuration. Consider its impact on auto-configuration rather than adding it to every application as a mandatory step.

## 5. Enabling via Boot Property When Supported by Version

With Boot 3.4/3.5 using appropriate auto-configuration, an illustrative configuration is:

```yaml
spring:
  data:
    web:
      pageable:
        serialization-mode: via-dto
```

The property is listed in the [Boot 3.4 configuration reference](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/index.html). The default remains `direct`.

In [SpringDataWebAutoConfiguration 3.4.0](https://raw.githubusercontent.com/spring-projects/spring-boot/v3.4.0/spring-boot-project/spring-boot-autoconfigure/src/main/java/org/springframework/boot/autoconfigure/data/web/SpringDataWebAutoConfiguration.java), Boot creates `SpringDataWebSettings` from the property value. Auto-configuration is conditional on MVC and the presence of `PageableHandlerMethodArgumentResolver`.

If the application already creates its own resolvers, custom web configuration, or custom settings, the auto-configuration path may back off. In that case, merely adding the property is insufficient to conclude the actual mapper chose `VIA_DTO`.

Choose one clear configuration source:

- Boot auto-configuration is active and provides the property: use the property.
- Spring Data web configuration is explicitly managed by the application: use the appropriate annotation.
- Only certain endpoints need response changes: consider explicit DTO wrapping on those endpoints.

With Boot 3.3.x, you can use the annotation when appropriate for the application configuration, or choose `new PagedModel<>(page)` at the endpoint. Do not rely on a property not yet provided by that Boot version.

## 6. Example Observing the JSON

### 6.1. Controller Returns Page Where the Implementation Is PageImpl

The following controller creates fixed data to focus on observing the serializer without querying a data store:

```java
package example.catalog;

import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductPageDemoController {

    @GetMapping("/products/demo-page")
    public Page<ProductView> demo() {
        List<ProductView> content = List.of(
                new ProductView(101L, "Keyboard"),
                new ProductView(102L, "Mouse"));

        return new PageImpl<>(
                content,
                PageRequest.of(0, 2),
                5);
    }

    public record ProductView(Long id, String name) {
    }
}
```

To observe over HTTP, the controller must be loaded alongside one of the configuration approaches from earlier sections. The total `5` is illustrative data supplied by code; `PageImpl` in this example does not execute a count query.

The Java signature remains `Page<ProductView>`. Serialization configuration determines how the runtime object is written as JSON.

### 6.2. Response When VIA_DTO Is Active

Request:

```http
GET /products/demo-page
Accept: application/json
```

Expected response in a typical Jackson setup:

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

JSON field order is not something clients should depend on. What matters for the contract are field names, structure, data types, and semantics.

| Field | Meaning |
| --- | --- |
| `content` | List of elements present on the current page |
| `page.size` | Page size from the `Page` object |
| `page.number` | Page index from `Page.getNumber()`, typically starting from 0 |
| `page.totalElements` | Total number of elements provided by the `Page` result |
| `page.totalPages` | Total number of pages provided by the `Page` result |

`content.length` can be smaller than `page.size`, such as on the last page. Do not use the current array length as a substitute for total elements.

The metadata above is pulled by the `PagedModel` model from the source `Page`; see [PagedModel source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/web/PagedModel.java).

## 7. Wrapping PagedModel Explicitly at the Endpoint

When you only want to change a single endpoint or want the response type visible directly in Java, you can return the wrapper model directly:

```java
import org.springframework.data.web.PagedModel;
```

Replacement method for `demo()` from the previous section:

```java
@GetMapping("/products/demo-page")
public PagedModel<ProductView> demo() {
    Page<ProductView> page = new PageImpl<>(
            List.of(
                    new ProductView(101L, "Keyboard"),
                    new ProductView(102L, "Mouse")),
            PageRequest.of(0, 2),
            5);

    return new PagedModel<>(page);
}
```

This snippet reuses the types and imports from the sample controller; do not register two methods with the same mapping simultaneously. With explicit wrapping, the endpoint selects the representation model without needing to enable global `PageImpl` conversion solely for that endpoint.

The `org.springframework.data.web.PagedModel` API still requires Commons 3.3 or newer. This is not an option that compiles on an older version lacking this class.

Distinguish packages accurately:

| Type | Role |
| --- | --- |
| `org.springframework.data.web.PagedModel` | Commons' simple pagination model with `content` and `page` metadata |
| `org.springframework.hateoas.PagedModel` | Spring HATEOAS hypermedia model capable of carrying links and related content types |

`VIA_DTO` uses the Commons type. It does not add `_links`, generate next-page URLs, or require the application to adopt a HAL contract. If an API needs navigation links, choose the appropriate HATEOAS model and assembler; do not just swap imports following an IDE auto-suggestion.

The [Commons web support documentation](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/core-extensions-web.html) presents the simple model and hypermedia support separately.

## 8. Custom DTO Option When Versions or Contracts Require It

If Commons does not yet include the needed API, or the API wants to add `hasNext`, custom field names, or additional metadata, you can define an application response DTO.

The example below uses Java 17 and does not depend on `org.springframework.data.web.PagedModel`:

```java
package example.catalog;

import java.util.List;

import org.springframework.data.domain.Page;

public record PageResponse<T>(
        List<T> content,
        PageMetadata page) {

    public static <T> PageResponse<T> from(Page<T> source) {
        PageMetadata metadata = new PageMetadata(
                source.getSize(),
                source.getNumber(),
                source.getTotalElements(),
                source.getTotalPages());

        return new PageResponse<>(source.getContent(), metadata);
    }

    public record PageMetadata(
            int size,
            int number,
            long totalElements,
            int totalPages) {
    }
}
```

A controller method can return:

```java
PageResponse<ProductView> response = PageResponse.from(page);
return response;
```

Here `page` is a `Page<ProductView>` provided by the service. The method containing this snippet must declare the corresponding return type. If the project uses an older Java version without records, implement the DTO with classes and getters.

A custom DTO gives the application schema control, while the application takes responsibility for maintaining and testing that schema. You do not need to upgrade the entire ecosystem just to preserve a response shape clearly represented by a custom DTO.

Comparing the three options:

| Option | Scope of change | Considerations |
| --- | --- | --- |
| `VIA_DTO` via configuration | `PageImpl` instances serialized through the corresponding integrated mapper | Must assess impact across multiple endpoints |
| `new PagedModel<>(page)` | Endpoint explicitly wraps the model | Requires Commons version with this class; clear response type at controller |
| Application pagination DTO | Endpoint or API group controlled by the application | Self-designed fields, metadata, and compatibility conventions |

There is no need to combine all three approaches for the same response. Pick the approach that expresses the contract the API intends to publish.

## 9. Practical Scope of Impact

### 9.1. Converting PageImpl Representation in Compatible Serializer Infrastructure

In the Jackson 2 implementation of Commons 3.5, `PageModule` applies the wrapping mechanism for `PageImpl` when settings select `VIA_DTO`. See [SpringDataJacksonConfiguration](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/web/config/SpringDataJacksonConfiguration.java).

Therefore, check the actual runtime type and mapper:

| Case | How to reason |
| --- | --- |
| Controller declares `Page<T>`, runtime object is `PageImpl<T>` | Mode can apply via the registered module |
| Returning `ResponseEntity<Page<T>>` | The body still goes through the corresponding JSON writer mechanism |
| Using a custom application `Page` implementation | Do not assume a mechanism targeting `PageImpl` handles every implementation |
| Returning `Slice<T>` or `List<T>` | Do not treat it as `PageImpl` to magically get total metadata |
| Using a different serializer or custom-configured HTTP converter | Must verify integration and actual output of that response-writing path |

Simply instantiating `new ObjectMapper()` elsewhere and serializing a `PageImpl` does not prove the web configuration is broken: the new mapper may lack the modules and settings used by the web application.

Conversely, tests that only assert `Page.getTotalElements()` do not verify the JSON over HTTP. Observe the exact mapper or response path serving the endpoint.

### 9.2. Does Not Automatically Convert Entities into Element DTOs

If a repository returns `Page<Product>`, switching the wrapper to `PagedModel<Product>` still keeps `Product` elements. Which fields get serialized per element still depends on the domain type, Jackson configuration, and application mapping.

A typical application flow looks like:

```java
Page<Product> products = repository.findAll(pageable);

Page<ProductView> result = products.map(
        product -> new ProductView(
                product.getId(),
                product.getName()));

return result;
```

This illustrates a method returning `Page<ProductView>`, assuming `repository`, domain `Product`, and `pageable` are appropriately declared. When `VIA_DTO` is active, the wrapper is converted when writing JSON; content has already been mapped beforehand by the application.

`Page.map(...)` converts each element and preserves pagination info. Do not filter out elements after querying and assume total metadata still accurately describes the new dataset.

Repository projections are also an option when supported by the storage module and query. Serialization mode does not automatically choose projections, build Query by Example, or alter derived queries.

### 9.3. Does Not Change Input Page Numbering Convention

The `one-indexed-parameters` setting controls how the resolver parses HTTP parameters. Wrapper model metadata takes the index from `Page`.

For example, when 1-based input is enabled:

```text
Request page=1
    -> Internal Pageable has pageNumber=0
    -> Source Page has number=0
    -> JSON page.number=0
```

`VIA_DTO` does not add 1 to the response. If the API contract requires both input and output to start at 1, explicitly design a DTO or representation model satisfying that convention.

### 9.4. Does Not Change Data Store Query Capabilities

The serializer receives existing results. It does not execute count queries, create indexes, or add pagination methods to repositories.

`totalElements` and `totalPages` come from the `Page` supplied by the application. If an exact total must be returned, the data access layer must be capable of providing totals according to the chosen contract. When counting is expensive or ill-suited for the data store, consider a `Slice` contract, cursor, or another model rather than fabricating total metadata to mimic a `Page` response.

Commons' Repository, CRUD, pagination, and sorting abstractions must still be used within each module's actual capabilities. Auditing and persistence metadata are likewise not reconfigured by the JSON writing mode.

## 10. Migrating an API from DIRECT to VIA_DTO

### 10.1. This Can Be a Contract Change for Clients

If a client currently reads `response.totalElements`, after the switch it may need to read `response.page.totalElements`.

| How clients may read the old response | How to handle with the new model |
| --- | --- |
| `content` | Still read content at `content` |
| `totalElements` at root level | Read `page.totalElements` |
| `totalPages` at root level | Read `page.totalPages` |
| `number` or `size` at root level | Read inside the `page` object |
| `first`, `last`, `numberOfElements` | Do not assume availability; design usage or additional DTO |
| Implementation `sort` or `pageable` metadata | Do not treat as a default part of the simple model |

The columns for the old response describe common shapes, not a claim that `DIRECT` has a fixed schema.

Global configuration can affect multiple places sharing the same mapper. Identify affected endpoints and consumers before enabling it on an active API.

### 10.2. Applicable Migration Process

1. Verify the exact Commons, Boot, and serializer versions running.
2. Document the response schemas currently consumed by clients.
3. Choose whether to migrate the entire API or apply explicitly to new endpoints/API versions.
4. Update schema documentation and client code to match the new contract.
5. Test HTTP responses, including populated pages, empty pages, and metadata.
6. Roll out according to the compatibility strategy agreed upon with consumers.

If old endpoints must be preserved, explicit wrapping on new endpoints often helps control the migration scope. Setting `VIA_DTO` globally while expecting old endpoints to retain implementation fields must be reconsidered.

### 10.3. API Documentation and JSON Consumers

When a controller still declares `Page<ProductView>`, schema generation tools may rely on the Java type rather than the full runtime serializer transformation. Verify whether OpenAPI documentation accurately describes the `content` and `page` actually returned over HTTP.

Returning `PagedModel<ProductView>` or an explicit custom DTO often makes web-layer intent clearer. Even so, auto-generated schemas should still be cross-checked against actual responses.

`VIA_DTO` is an output representation setting. It does not automatically provide a symmetric mechanism for clients to deserialize JSON back into the `Page<T>` interface or instantiate `PageImpl<T>`. Clients should have corresponding receiving DTOs or a dedicated deserialization mechanism.

## 11. Practicing Response Contract Verification

### 11.1. Verifying the Fixed Example

With the demo controller, call `GET /products/demo-page` and observe:

| JSON Path | Expected value |
| --- | --- |
| `$.content.length` using your tool's array length syntax | `2` |
| `$.content[0].id` | `101` |
| `$.page.size` | `2` |
| `$.page.number` | `0` |
| `$.page.totalElements` | `5` |
| `$.page.totalPages` | `3` |

Array length syntax varies by JSONPath tool or HTTP client. What to verify is that `content` has two elements and metadata sits inside the `page` object.

Also verify clients no longer rely on total elements at the root level. Compare structure and values rather than comparing JSON strings by field order.

### 11.2. Empty Pages and Out-of-Range Pages

For a paginated result with `page=0`, `size=2`, and `0` total elements, the wrapper pulls metadata from the source `Page`. With a paginated `PageImpl` in this situation, expect empty `content`, `totalElements=0`, and `totalPages=0`.

Distinguish the case above from `unpaged` data: metadata is taken from the source object, so do not assume every empty page in every mode is identical.

If the application permits requesting an out-of-range page, the serializer does not automatically redirect the request to the last page. Policies for returning an empty page, an error, or another handling strategy belong to the application and query layers.

### 11.3. Testing in the Right Context

A useful contract test must use web and serializer configurations matching the real application. A minimal context missing modules may produce a different shape despite identical controller code.

While learning, you can observe in sequence:

- `DIRECT` with the current response.
- `VIA_DTO` via one clear configuration source.
- Explicit `PagedModel` at a single endpoint.
- Custom DTO when extra field control is required.

These observations clarify the representation layer. The repository's ability to execute pagination, sorting, or count queries still needs separate verification within the data flow.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Cannot compile `pageSerializationMode` | Actual Commons version is older than the support milestone | Check resolved dependencies; choose a custom DTO or upgrade the platform consistently |
| Cannot find `org.springframework.data.web.PagedModel` | Using a version lacking the class or wrong import | Check the 3.3 milestone and package |
| Property set yet JSON unchanged | Boot does not support property yet, auto-configuration backed off, or mapper lacks integration | Check version, configuration source, and HTTP converter in order |
| New wrapper DTO appears yet entity still leaks unwanted fields | Only changed the wrapper, did not pick an element DTO | Use projections or `Page.map(...)` mapping |
| Client cannot read total elements | Client still reads root-level fields from old response | Update contract to the `page` object |
| Response lacks `_links` | Using Commons' simple model | Choose HATEOAS when the contract requires hypermedia |
| Request starts at page 1 yet response is 0 | Input config and output metadata have distinct roles | Design a DTO if the API requires 1-based output page numbers |
| `Slice` lacks Page-like total metadata | Chose a contract that does not provide totals | Keep an appropriate representation instead of fabricating totals |
| Serialization test differs from live HTTP | Using a different mapper or context missing modules | Inspect the message conversion path serving the endpoint |

Before choosing `VIA_DTO`, identify three points: which version provides the API, which configuration class passes the option to the serializer, and which schema clients will read. From there, you can apply a stable pagination representation while preserving each data store's query contract.
