# Overriding Representations in Spring Data REST

Spring Data REST automatically converts domain entities into REST representations. For an entity, the exporter typically copies simple or embedded properties into the payload and generates links for associations managed by repositories. This default approach fits standard CRUD APIs, though sometimes a response needs extra business links, a different field set, a custom data structure, or a handler that can process results before returning them to the client.

Spring Data REST and Spring HATEOAS offer multiple levels of customization. You can keep the payload intact and add links with `RepresentationModelProcessor`, select a subset of fields with projections, change how entities map to representations using `ConversionService` and `Converter`, or write custom handlers with `@RepositoryRestController`. If you only need to format a single data type, a custom Jackson serializer may be a better fit. Choose the extension point based on the exact part that needs to change so links and hypermedia semantics remain stable.

## 1. Spring Data REST Default Representations

Spring Data REST publishes repositories as collection resources, item resources, and association resources. When serializing an entity, the exporter produces an `EntityModel` containing the data along with links.

Example user response:

```json
{
  "firstName": "An",
  "lastName": "Nguyen",
  "_links": {
    "self": {
      "href": "/people/1"
    },
    "address": {
      "href": "/people/1/address"
    }
  }
}
```

The `firstName` and `lastName` properties are entity data. `self` points to the item resource; `address` is a link to the association resource managed by Spring Data REST. For a collection resource, items may appear under `_embedded`, with page metadata and pagination links added if the repository supports paging.

When overriding a representation, identify which parts of the response must change and which must stay. If you replace the entire default conversion, you may have to recreate self links, association links, collection relations, or pagination metadata yourself.

## 2. Choosing the Right Extension Point

Not every JSON change requires replacing a converter. The table below helps choose the right customization mechanism:

| Need | Appropriate Mechanism | Scope of Change |
| --- | --- | --- |
| Add help or business links | `RepresentationModelProcessor` | Adds links to an existing model. |
| Choose which fields are displayed | Projection or excerpt projection | Changes the set of properties represented. |
| Convert an entity to a different representation structure | `ConversionService` and `Converter<Entity, EntityModel>` | Replaces the default conversion. |
| Create a custom handler in a repository's URI space | `@RepositoryRestController` | Controls request handling, data processing, and response for that route. |
| Create a standalone route under the base path not tied to a specific repository | `@BasePathAwareController` | Adds custom operations inside the Spring Data REST namespace. |
| Format a specific value object or data type | Jackson serializer/deserializer | Changes how that type is serialized or deserialized. |

Prefer the narrowest mechanism that meets the requirement. For instance, if you only need to add a `help` relation, a processor is far less invasive than replacing the converter for the entire entity. If you only need to hide a few fields, a projection is usually clearer than a custom serializer for the whole entity.

## 3. Adding Links to Representations with RepresentationModelProcessor

`RepresentationModelProcessor` lets you process hypermedia models within the exporter's representation-building pipeline. Spring Data REST automatically detects beans of type `RepresentationModelProcessor<EntityModel<T>>` and applies them when serializing entities of type `T` before writing the response.

Example adding a documentation help link to every `Person` representation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class PersonRepresentationProcessor
        implements RepresentationModelProcessor<EntityModel<Person>> {

    @Override
    public EntityModel<Person> process(EntityModel<Person> model) {
        model.add(linkTo(methodOn(PersonDocsController.class).people())
                .withRel("help"));
        return model;
    }
}
```

The documentation controller can be declared as follows:

```java
import org.springframework.data.rest.webmvc.BasePathAwareController;

@BasePathAwareController
class PersonDocsController {

    @GetMapping("/docs/people")
    ResponseEntity<String> people() {
        return ResponseEntity.ok("Documentation for people resources");
    }

    @GetMapping("/docs/people/active")
    ResponseEntity<String> activePeople() {
        return ResponseEntity.ok("Documentation for active people");
    }
}
```

`linkTo(methodOn(...))` builds the URI from the controller mapping instead of hardcoding a hostname. The processor adds the `help` relation to the model; it does not modify `firstName`, `lastName`, or default association links.

This processor applies to representations of type `EntityModel<Person>`. If you need to process a collection model or another representation type, declare the processor with the matching generic type and verify the exporter applies it in actual responses.

## 4. Using Conditional Processors

Links can be added conditionally based on entity data or business state. Here is an alternative version of the previous processor; assume `Person` has a boolean `active` property:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class PersonRepresentationProcessor
        implements RepresentationModelProcessor<EntityModel<Person>> {

    @Override
    public EntityModel<Person> process(EntityModel<Person> model) {
        Person person = model.getContent();

        if (person != null && person.isActive()) {
            model.add(linkTo(methodOn(PersonDocsController.class)
                    .activePeople()).withRel("active-help"));
        }

        return model;
    }
}
```

The condition in this example merely illustrates publishing links based on state. In a real application, if publishing a link depends on the current user's permissions, use a dedicated policy/service to decide. Never store request-specific state in fields of a singleton processor.

Links only help clients discover capabilities. The target endpoint must still enforce authentication, authorization, and business state when handling requests. Omitting a link is not an endpoint protection mechanism.

## 5. Distinguishing Processors from Payload Changes

`RepresentationModelProcessor` is best suited for adding or adjusting hypermedia controls such as links. For example, it can add `help`, `orders`, `cart`, or appropriate affordances to a model.

If the goal is changing payload data, a processor is not the first choice. For selecting or hiding fields, look at projections. For transforming an entity into a DTO with a different structure, look at custom converters or custom controllers.

Avoid forcing a processor into acting as a DTO mapping layer. Data transformation needs clear boundaries, especially when entities have bidirectional JPA relationships, sensitive fields, or lazy associations.

## 6. Selecting Field Sets with Projections

Projections allow Spring Data REST to present a different subset of properties for a domain type. Example:

```java
@Projection(name = "summary", types = Person.class)
public interface PersonSummary {

    String getFirstName();

    String getLastName();
}
```

Clients can request:

```http
GET /people/1?projection=summary
Accept: application/hal+json
```

Projections fit well when you want predefined views such as summary, detail, or a use-case-specific view. An excerpt projection can serve as the default representation of items when they appear in collections or related resources.

Projections do not necessarily alter domain entities or repositories. They change which properties are placed into the response. Carefully weigh which association properties are inlined, because expanding a projection can enlarge payloads or trigger lazy fetches.

## 7. Replacing Default Conversion with Converter<Entity, EntityModel>

When you need a representation structure completely different from the model created by the default exporter, Spring Data REST lets you register a custom `ConversionService` along with a converter from entity to `EntityModel`.

The converter is responsible for turning the entity into the representation clients receive. For example, instead of exposing the entire `Person`, the API can publish a view with a display name and status:

```java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "person", collectionRelation = "people")
public record PersonView(
        Long id,
        String displayName,
        boolean active
) {}
```

Converter:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

class PersonToEntityModelConverter
        implements Converter<Person, EntityModel<PersonView>> {

    @Override
    public EntityModel<PersonView> convert(Person source) {
        PersonView view = new PersonView(
                source.getId(),
                source.getFirstName() + " " + source.getLastName(),
                source.isActive()
        );

        return EntityModel.of(
                view,
                Link.of("/people/" + source.getId(), IanaLinkRelations.SELF)
        );
    }
}
```

Register the converter in the application's `ConversionService`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.ConversionService;
import org.springframework.core.convert.support.DefaultConversionService;

@Configuration
class PersonRepresentationConfiguration {

    @Bean
    ConversionService conversionService() {
        DefaultConversionService service = new DefaultConversionService();
        service.addConverter(new PersonToEntityModelConverter());
        return service;
    }
}
```

If the application already has a `ConversionService` bean used by Spring MVC or other components, check how Spring Data REST obtains its conversion service and add the converter to the appropriate configuration instead of accidentally creating a competing bean.

The example uses a relative URI `/people/{id}` for illustration. If the application has a base path such as `/api`, ensure links contain the correct base path or build links from controller mappings. Never hardcode deployment environment hosts or ports.

Spring Data REST invokes this converter when turning entities into models. This is an advanced extension point: confirm the exporter actually uses the registered `ConversionService` and other required converters continue working. When replacing default conversion, you are responsible for preserving links clients need, including self links and association links.

## 8. What to Preserve When Replacing a Converter

Spring Data REST's default converter does more than copy properties. It also inspects entity metadata to generate links to associations managed by repositories. When replacing default conversion, verify the following:

- Item self links point to the right item resource.
- Association links point to the right association resource.
- Relation names remain stable per the API contract.
- Embedded data contains only the fields clients need.
- Collection representations have the right relation and each item has its own links when needed.
- Pagination responses still include page metadata and navigation links.
- Base paths and URIs are generated accurately behind context paths or reverse proxies.
- Sensitive data is never placed into DTOs or links.

If you only want to change a few fields, consider a projection instead of replacing the entire converter. Replacing a converter can affect multiple endpoints sharing the same domain type.

## 9. Using @RepositoryRestController for Custom Response Handlers

When you need to handle a request inside a repository's URI space, you can use `@RepositoryRestController`. This annotation lets the controller use Spring Data REST's base path, message converters, exception handling, and related configuration.

Example creating a custom collection resource for active people:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RepositoryRestController
class PersonSearchController {

    private final PersonRepository repository;

    PersonSearchController(PersonRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/people/reports/active")
    ResponseEntity<CollectionModel<PersonView>> activePeople() {
        List<PersonView> people = repository.findByActiveTrue().stream()
                .map(person -> new PersonView(
                        person.getId(),
                        person.getFirstName() + " " + person.getLastName(),
                        person.isActive()))
                .toList();

        CollectionModel<PersonView> model = CollectionModel.of(
                people,
                linkTo(methodOn(PersonSearchController.class)
                        .activePeople()).withSelfRel()
        );

        return ResponseEntity.ok(model);
    }
}
```

The mapping `@GetMapping("/people/reports/active")` lies within the `people` repository's URI space; the Spring Data REST base path is applied automatically. The handler can fetch data from the repository, map it to views, and add a self link for the custom collection resource.

`@RepositoryRestController` suits operations tied to a resource/repository. If you need a custom route under the base path that is not bound to a specific repository, look at `@BasePathAwareController`.

When overriding a handler at the exact URI already used by the exporter, check actual mappings and avoid registering two competing handlers for the same method/path. Do not assume every custom mapping automatically overrides the default handler simply because it shares the resource name.

## 10. Using PersistentEntityResourceAssembler to Preserve Spring Data REST Metadata

A custom controller sometimes still wants to return an entity using Spring Data REST's standard representation. `PersistentEntityResourceAssembler` is a `RepresentationModelAssembler` that builds a `PersistentEntityResource` from a domain object, preserving persistent entity metadata and the links the exporter expects.

Example custom handler reading a person and using the assembler:

```java
@RepositoryRestController
class PersonDetailController {

    private final PersonRepository repository;

    PersonDetailController(PersonRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/people/{id}/review")
    ResponseEntity<?> review(
            @PathVariable Long id,
            PersistentEntityResourceAssembler assembler) {

        return repository.findById(id)
                .map(assembler::toModel)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

This example returns the standard entity representation at a custom review route. If a completely different view is needed, switch to a separate DTO/`EntityModel` and construct links explicitly. This assembler is useful when you want to leverage Spring Data REST metadata and linking rules inside a custom handler.

## 11. Distinguishing @RepositoryRestController and @BasePathAwareController

Both annotations register controllers within the base path namespace, but their integration scopes differ:

| Annotation | When to Use | Additional Integration |
| --- | --- | --- |
| `@RepositoryRestController` | Custom handler tied to a repository or a repository's URI space. | Includes CORS configuration from the corresponding repository and `OpenEntityManagerInViewInterceptor` when using JPA. |
| `@BasePathAwareController` | Custom operation, resource, or view under the base path not tied to a specific entity/repository. | Applies the base path to mappings. |
| `@RestController` | Standalone MVC endpoint outside Spring Data REST scope. | Uses standard MVC request handling, message converters, and exception handling. |

If you want to leverage Spring Data REST configuration, message converters, and exception handling, choose `@RepositoryRestController` for repository-related handlers. A standard `@RestController` falls outside that integration scope.

## 12. Using Jackson Serializers When Only One Data Type Needs Changes

If a representation only needs one nested type serialized in a custom format, use a Jackson `Module`, `JsonSerializer`, or `JsonDeserializer` rather than replacing the converter for the entire entity.

For example, `Money` needs to be represented as an amount and currency:

```java
public record Money(BigDecimal amount, String currency) {}
```

The serializer can write the corresponding JSON object while Spring Data REST continues generating `_links` and association links for the entity. `Module` beans in the application context are registered by the exporter with its `ObjectMapper`.

This is a fitting choice for value objects, abstract types, or domain structures that are awkward to serialize by default. If request bodies also need to be parsed in a special format, add a deserializer or use a dedicated input DTO. A serializer does not automatically alter deserialization.

## 13. Keeping Content Negotiation and Hypermedia Stable

Representations are part of the HTTP contract. When overriding them, test responses with the media types supported by the API—typically `application/hal+json`, and `application/json` if configured.

Points to preserve:

- The `Accept` header must be handled by the matching converter.
- The response `Content-Type` must reflect the actual representation.
- HAL responses should preserve `_links`, `_embedded`, and `page` if the endpoint is paginated.
- Relations and URIs must remain consistent across collections, items, and associations.
- If the same URI returns multiple representations based on `Accept`, caches need to distinguish variants properly, typically via `Vary: Accept`.
- Custom DTOs must not accidentally turn a hypermedia response into plain JSON when the client requests HAL.

A custom controller returning `CollectionModel` or `EntityModel` lets Spring HATEOAS serialize according to the negotiated media type. Returning a plain DTO will not automatically add links merely because Spring HATEOAS is installed.

## 14. Do Not Confuse Overriding Representations with Validation or Security

Changing a representation only alters the data and hypermedia controls sent to the client. It does not replace:

- Bean Validation on request bodies.
- Business rule checks in services.
- Authorization by user, tenant, or individual entity.
- Controlling which HTTP methods are exported.
- Protecting sensitive data on domain objects.

For example, hiding a `delete` link from a response does not stop a client from calling DELETE directly. If a field must not be editable, do not just omit it from the representation; control binding and updates on the server.

Custom converters can also accidentally expose new fields. Treat DTOs/representations as an allowlist: include only the properties intended for publication.

## 15. Testing Processors and Representations with MockMvc

HTTP tests verify that the exporter actually applies your processor or converter. Example checking that a `help` link is added to a person representation:

```java
mockMvc.perform(get("/people/{id}", personId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.help.href").exists());
```

If using a projection, check that the exact expected fields are exposed:

```java
mockMvc.perform(get("/people/{id}", personId)
        .param("projection", "summary")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.firstName").exists())
    .andExpect(jsonPath("$.lastName").exists())
    .andExpect(jsonPath("$.email").doesNotExist());
```

The test assumes the `Person` entity has an `email` property, while `PersonSummary` does not declare a getter for that field.

If using a custom controller, verify content type, payload, and self link:

```java
mockMvc.perform(get("/people/reports/active")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.people").isArray());
```

`@Relation` names the item and collection relations in HAL. The test requires a fixture with at least one active person to verify `_embedded.people` is generated.

With a custom converter, check both the new payload and the links that must be preserved:

- DTO fields hold expected values.
- Self link still points to the item resource.
- Association links remain present if required by the contract.
- Collection and pagination metadata are not lost.
- Sensitive fields do not appear.
- Both `Accept: application/hal+json` and other media type requests produce accurate results.

## 16. Common Mistakes

**Using a processor to replace the entire payload.** Processors fit post-processing models and adding links; use projections or converters if you need to change the data structure.

**Replacing a converter just to add one link.** Use `RepresentationModelProcessor` to avoid rebuilding all relations and association links yourself.

**Forgetting the self link when manually creating an EntityModel.** Custom-built representations should publish a self link if clients need to revisit the resource.

**Replacing ConversionService and losing other converters.** Check which service the exporter uses and ensure all needed conversions still work.

**Assuming @RepositoryRestController always overrides default handlers.** Mappings must lie in the repository's URI space and not conflict with other handlers. Test actual mappings.

**Using @RestController for endpoints needing Spring Data REST integration.** Standard controllers fall outside the exporter's message converters, exception handling, and integrations.

**Returning plain DTOs and expecting HAL links.** Use `EntityModel`, `CollectionModel`, or `RepresentationModel` and add the needed links.

**Dropping association links or pagination metadata.** When overriding representations, test item, collection, and paged responses alike.

**Treating hidden fields or links as security.** The server must still enforce write data constraints, access permissions, and HTTP method restrictions.

## 17. Hands-on Exercise and Completion Criteria

Customize a Spring Data REST API for `Person`:

1. Create a `PersonRepository` exported at `/people`.
2. Write a `RepresentationModelProcessor<EntityModel<Person>>` to add a `help` link.
3. Verify the new link appears while self and association links remain intact.
4. Create a `PersonSummary` projection to expose only first name and last name.
5. Create a `PersonView` and custom converter if you need to completely change the output structure.
6. When replacing the converter, recreate the required self link and association links.
7. Write a `@RepositoryRestController` for a custom collection resource.
8. Use `PersistentEntityResourceAssembler` if a custom handler needs to preserve Spring Data REST's standard representation metadata.
9. Compare `@RepositoryRestController`, `@BasePathAwareController`, and `@RestController` by integration scope.
10. Use MockMvc to test HAL responses, content negotiation, fields, links, and access permissions.

You understand how to override representations when you can distinguish adding links from altering payloads, choose appropriately among processors, projections, custom converters, controllers, and Jackson serializers, and preserve required hypermedia controls. A good custom representation presents the exact data clients need, keeps URIs and relations stable, remains compatible with negotiated media types, and still respects server-side validation and security.

## Official References

- [Spring Data REST – Customizing the JSON Output](https://docs.spring.io/spring-data/rest/reference/customizing/customizing-json-output.html)
- [Spring Data REST – Overriding Response Handlers](https://docs.spring.io/spring-data/rest/reference/customizing/overriding-sdr-response-handlers.html)
- [Spring Data REST API – PersistentEntityResourceAssembler](https://docs.spring.io/spring-data/rest/docs/current/api/org/springframework/data/rest/webmvc/PersistentEntityResourceAssembler.html)
- [Spring HATEOAS Reference Documentation – RepresentationModelProcessor](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-processors)
