# Creating collection models

In Spring HATEOAS, `CollectionModel<T>` represents a collection resource containing multiple representations along with collection-level links. When each element also needs its own links, applications typically combine `CollectionModel<EntityModel<D>>` with `RepresentationModelAssembler<T, EntityModel<D>>`.

`RepresentationModelAssembler` centralizes converting a domain object into a hypermedia representation. The `toModel(...)` method creates the model for a single element; `toCollectionModel(...)` applies the assembler to an entire iterable and collects the results into a `CollectionModel`. The controller receives this result and adds collection-level links such as `self`, `search`, or an appropriate affordance.

For example, a user management API can return a collection of users. Each user has a self link to their individual details; the collection has a self link to the collection itself. Clients can navigate from the collection to each item via advertised links without constructing URIs from IDs.

After this lesson, you can:

- Distinguish a collection model from individual item models.
- Implement `RepresentationModelAssembler` to convert domain objects into `EntityModel`.
- Use `toCollectionModel(...)` to build a `CollectionModel` from an iterable.
- Add collection-level links and distinguish them from item links.
- Define relation names for embedded elements in HAL.
- Handle empty collections, filtered collections, and cases with no data.
- Test content, embedded relations, item links, and collection links using MockMvc.

## 1. CollectionModel and individual item representations

A collection resource and an item resource have different scopes:

- A collection resource represents the set, for example `/people`.
- An item resource represents a single element, for example `/people/42`.

A collection response can contain multiple item representations and collection-level links. In HAL, items typically appear under `_embedded`, while links are grouped under `_links`.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/people"
    }
  },
  "_embedded": {
    "people": [
      {
        "id": "42",
        "name": "Lan",
        "_links": {
          "self": {
            "href": "https://api.example.com/people/42"
          }
        }
      },
      {
        "id": "43",
        "name": "Minh",
        "_links": {
          "self": {
            "href": "https://api.example.com/people/43"
          }
        }
      }
    ]
  }
}
~~~

There are two link levels to distinguish:

| Level | Example relations | Purpose |
|---|---|---|
| Collection | `self`, `search`, `create` | Navigate or act on the collection |
| Item | `self`, `manager`, `profile` | Navigate from a specific element |

The collection's self link points to `/people`. Each item's self link points to that person's own URI. Both links share the `self` relation but belong to different representations.

### 1.1. CollectionModel does not convert domain objects automatically

`CollectionModel<T>` is a container for already-created representations. It does not know how to convert a JPA entity or domain object into a DTO, nor does it automatically infer the self link for each element.

It can be constructed manually:

~~~java
CollectionModel<EntityModel<PersonRepresentation>> model =
    CollectionModel.of(List.of(firstPersonModel, secondPersonModel));
~~~

Imports for this example:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
~~~

In real applications, when conversion logic needs to be reused, `RepresentationModelAssembler` handles creating models for each item and assembling them into a collection.

### 1.2. Choosing the element type of CollectionModel

The generic type of `CollectionModel` determines the data inside the collection:

| Type | Meaning |
|---|---|
| `CollectionModel<PersonRepresentation>` | Items are plain DTOs |
| `CollectionModel<EntityModel<PersonRepresentation>>` | Each item has its own content and links |
| `CollectionModel<PersonModel>` | Each item is a custom class extending `RepresentationModel` |

If clients need to navigate from the collection to individual item details, choosing `EntityModel` or a `RepresentationModel` subclass is usually more appropriate.

## 2. Defining the representation for a single element

Suppose an application manages a directory. Domain object:

~~~java
public class Person {

    private UUID id;
    private String name;
    private String email;

    public UUID getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
~~~

The API does not have to expose the entire domain object. Create a dedicated DTO to define the returned data:

~~~java
@Relation(value = "person", collectionRelation = "people")
public record PersonRepresentation(
    UUID id,
    String name,
    String email
) {}
~~~

`@Relation` belongs to the `org.springframework.hateoas.server.core` package. In this example:

- `value = "person"` defines the relation for a single item.
- `collectionRelation = "people"` defines the relation name for the embedded collection of items.

When serialized as HAL, the collection appears under the `_embedded.people` key. Declaring the relation explicitly avoids coupling clients to Java class names or default inference rules.

Imports:

~~~java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;
~~~

### 2.1. Why separate the DTO from the domain object?

DTOs help control the API contract:

- Expose only the required fields.
- Avoid accidentally leaking internal fields or persistence relationships.
- Keep the API structure stable when the domain model changes.
- Allow a domain object to have multiple representations depending on the use case.

The assembler converts `Person` into `PersonRepresentation` and attaches links. Thus, building the data and building the links are organized in the same representation-assembly step.

## 3. Implementing RepresentationModelAssembler

`RepresentationModelAssembler<T, D>` is the general interface in Spring HATEOAS:

- `T` is the input type, usually a domain object.
- `D` is the output representation type, which must extend `RepresentationModel`.

Its primary method is:

~~~java
D toModel(T entity);
~~~

Assembler for Person:

~~~java
@Component
public class PersonModelAssembler
        implements RepresentationModelAssembler<Person, EntityModel<PersonRepresentation>> {

    @Override
    public EntityModel<PersonRepresentation> toModel(Person person) {
        UUID id = person.getId();

        PersonRepresentation content = new PersonRepresentation(
            id,
            person.getName(),
            person.getEmail()
        );

        return EntityModel.of(
            content,
            linkTo(methodOn(PersonController.class).one(id))
                .withSelfRel()
        );
    }
}
~~~

The assembler performs three tasks:

1. Extracts the fields to expose from the domain object.
2. Creates the `PersonRepresentation` DTO.
3. Wraps the DTO in an `EntityModel` and adds a self link to the detail endpoint.

Key imports:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

`methodOn(...)` describes the controller method and arguments so Spring HATEOAS can build the URI from the mapping. It does not execute the controller's business logic.

### 3.1. Each item has its own link

Given two `Person` objects with different IDs, the assembler creates two models:

~~~java
EntityModel<PersonRepresentation> first = assembler.toModel(person42);
EntityModel<PersonRepresentation> second = assembler.toModel(person43);
~~~

Each model has its own content and a self link pointing to the right ID. The assembler does not need to know how many elements are in the collection; it converts one object at a time.

### 3.2. Adding related links to an item

If each person can link to a profile or manager, the assembler can add additional relations:

~~~java
return EntityModel.of(
    content,
    linkTo(methodOn(PersonController.class).one(id)).withSelfRel(),
    linkTo(methodOn(PersonController.class).manager(id)).withRel("manager")
);
~~~

Only add a link when the endpoint and business relationship exist. If a link depends on state or permissions, add it conditionally and still enforce authorization on the target endpoint.

## 4. Creating a collection model with toCollectionModel

The `RepresentationModelAssembler` interface provides a default method:

~~~java
CollectionModel<D> toCollectionModel(Iterable<? extends T> entities);
~~~

This method iterates over the input elements, calls `toModel(...)` for each element, and collects the results into a `CollectionModel`.

With `PersonModelAssembler` above:

~~~java
CollectionModel<EntityModel<PersonRepresentation>> people =
    assembler.toCollectionModel(personService.findAll());
~~~

If the service returns `List<Person>`, the list is converted into a collection of `EntityModel<PersonRepresentation>` instances. Each item retains the self link created by the assembler.

Important point: `toCollectionModel(...)` creates a collection from the item models. It does not automatically know the specific collection endpoint to build a collection-level self link. Add collection links in the controller or override the method if you want to encapsulate that rule in the assembler.

### 4.1. Controller adding collection-level links

Controller example:

~~~java
@RestController
@RequestMapping("/people")
public class PersonController {

    private final PersonService service;
    private final PersonModelAssembler assembler;

    public PersonController(
            PersonService service,
            PersonModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping
    public CollectionModel<EntityModel<PersonRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(PersonController.class).all())
                .withSelfRel());
    }

    @GetMapping("/{id}")
    public EntityModel<PersonRepresentation> one(
            @PathVariable("id") UUID id) {
        return assembler.toModel(service.getRequired(id));
    }
}
~~~

The collection's self link is created from the `all()` mapping. Each item's self link is created inside `PersonModelAssembler.toModel(...)`.

Key imports:

~~~java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

### 4.2. Adding multiple collection-level links

A collection can expose other links besides self:

~~~java
return assembler.toCollectionModel(service.findAll())
    .add(
        linkTo(methodOn(PersonController.class).all()).withSelfRel(),
        linkTo(methodOn(PersonController.class).search(null, null))
            .withRel("search")
    );
~~~

In this example, assume the controller has a `search(String city, String name)` method with two optional query parameters as in section 8.1. `search` is a custom relation pointing to the search endpoint. Do not add links to actions that the endpoint does not yet support.

A create link can also be exposed if the collection allows adding members:

~~~java
.add(
    linkTo(methodOn(PersonController.class).create(null))
        .withRel("create")
)
~~~

This snippet assumes the controller has a `create(CreatePersonRequest request)` method mapped with `@PostMapping`; `null` is merely a placeholder for the body parameter when building the URI. A basic link provides a relation and an href. If clients need to know the POST method, content type, or body structure, use affordances and a media type capable of describing that operation; do not assume a plain relation describes the full HTTP request.

## 5. Customizing toCollectionModel

In some applications, multiple controllers share an assembler and always want the collection to include a self link. You can override `toCollectionModel(...)` to centralize this rule.

~~~java
@Component
public class PersonModelAssembler
        implements RepresentationModelAssembler<Person, EntityModel<PersonRepresentation>> {

    @Override
    public EntityModel<PersonRepresentation> toModel(Person person) {
        UUID id = person.getId();

        return EntityModel.of(
            new PersonRepresentation(
                id,
                person.getName(),
                person.getEmail()
            ),
            linkTo(methodOn(PersonController.class).one(id)).withSelfRel()
        );
    }

    @Override
    public CollectionModel<EntityModel<PersonRepresentation>> toCollectionModel(
            Iterable<? extends Person> people) {

        return RepresentationModelAssembler.super
            .toCollectionModel(people)
            .add(linkTo(methodOn(PersonController.class).all()).withSelfRel());
    }
}
~~~

Here, `RepresentationModelAssembler.super.toCollectionModel(people)` calls the interface's default implementation to convert each element. Then the assembler adds the collection's self link.

This works well when the assembler always represents the same collection endpoint. If the collection has variants such as filter, sort, or tenant, hardcoding a static self link in the assembler can drop request parameters. In that case, the controller can pass context information or add the link after calling `toCollectionModel(...)`.

### 5.1. When should links be added in the controller?

Add links in the controller when:

- The link depends on current query parameters.
- The same assembler is used for multiple collection endpoints.
- The link reflects request permissions or context.
- The controller is responsible for deciding collection-level capabilities.

Add links in the assembler when:

- The link rules are always the same for every collection model created.
- The assembler is dedicated to a single collection endpoint.
- The link does not depend on request parameters unavailable to the assembler.

The key is maintaining a clear boundary between item links and collection links.

## 6. Creating a CollectionModel manually

You do not always need `RepresentationModelAssembler`. For a small list or a simple conversion, you can build the model manually.

~~~java
List<EntityModel<PersonRepresentation>> items = people.stream()
    .map(person -> {
        PersonRepresentation content = new PersonRepresentation(
            person.getId(),
            person.getName(),
            person.getEmail()
        );

        return EntityModel.of(
            content,
            linkTo(methodOn(PersonController.class).one(person.getId()))
                .withSelfRel()
        );
    })
    .toList();

CollectionModel<EntityModel<PersonRepresentation>> model =
    CollectionModel.of(
        items,
        linkTo(methodOn(PersonController.class).all()).withSelfRel()
    );
~~~

Related imports:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

This approach gives full control over conversion right where the collection is built. However, if the conversion logic is reused in multiple places, an assembler reduces duplication and makes testing easier.

### 6.1. CollectionModel.of and add

Two common ways to construct a collection:

~~~java
CollectionModel<EntityModel<PersonRepresentation>> model =
    CollectionModel.of(items, selfLink);
~~~

or:

~~~java
CollectionModel<EntityModel<PersonRepresentation>> model =
    CollectionModel.of(items)
        .add(selfLink);
~~~

`of(...)` builds the collection from content and initial links. `add(...)` appends links after the model is created.

You can inspect the model's content and links:

~~~java
Iterable<EntityModel<PersonRepresentation>> content = model.getContent();
boolean hasSelf = model.hasLink(IanaLinkRelations.SELF);
~~~

Standard relation import:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
~~~

Do not mutate or reuse a collection model as a business data list. It is a representation meant for hypermedia exchange.

## 7. Empty collections

A collection still exists even when it has no elements. For example, `GET /people` can return an empty collection while still having a self link.

The controller needs no separate branch:

~~~java
@GetMapping
public CollectionModel<EntityModel<PersonRepresentation>> all() {
    return assembler.toCollectionModel(service.findAll())
        .add(linkTo(methodOn(PersonController.class).all()).withSelfRel());
}
~~~

If `service.findAll()` returns an empty list, `toCollectionModel(...)` creates a collection with no items. The collection-level self link is still added.

In HAL, `_embedded.people` may be omitted when there are no items, depending on how the serializer represents empty collections. Clients should treat a missing embedded relation as a collection with zero elements according to the API contract; they should not conclude the endpoint does not exist simply because `_embedded` is absent.

Distinguish between:

- Existing but empty collection: typically returns 200 with the collection representation and self link.
- Non-existent item: item endpoints typically return 404.
- Non-existent collection endpoint: may return 404 depending on routing and the API contract.

## 8. Filtered and sorted collections

If a collection supports filtering or sorting, the self link must accurately describe the current result set.

Endpoint example:

This is a variant of the `all()` method in section 4.1: replace the no-argument signature with one accepting filter and sort parameters. Do not declare two handlers simultaneously mapped to GET `/people` without mapping conditions to distinguish them.

~~~java
@GetMapping
public CollectionModel<EntityModel<PersonRepresentation>> all(
        @RequestParam(required = false) String city,
        @RequestParam(defaultValue = "name") String sort) {

    List<Person> people = service.findPeople(city, sort);

    return assembler.toCollectionModel(people)
        .add(linkTo(methodOn(PersonController.class).all(city, sort))
            .withSelfRel());
}
~~~

The self link is built from the current filter and sort values. If a client follows the self link, it returns to the same collection variant.

Do not add a parameterless self link when the response contains filtered results, as the client could end up at a different dataset. For user-supplied query parameters, use Spring mappings and link builders to build URIs rather than manual string concatenation.

### 8.1. Search link

If the API provides a separate search endpoint, you can add a `search` link relation at the collection level:

~~~java
@GetMapping("/search")
public CollectionModel<EntityModel<PersonRepresentation>> search(
        @RequestParam(required = false) String city,
        @RequestParam(required = false) String name) {

    List<Person> people = service.search(city, name);

    return assembler.toCollectionModel(people)
        .add(linkTo(methodOn(PersonController.class).search(city, name))
            .withSelfRel());
}
~~~

Additional imports:

~~~java
import java.util.List;

import org.springframework.web.bind.annotation.RequestParam;
~~~

In another collection response, you can expose a link to this endpoint via `linkTo(methodOn(PersonController.class).search(null, null)).withRel("search")`. In an API with search templates or affordances, you can also advertise parameter structures so clients discover how to search. A plain link alone does not fully describe the names and types of every input.

## 9. CollectionModel and PagedModel

`CollectionModel` fits collections returned as a single set. When pagination and metadata such as page number, page size, total elements, and first/prev/next/last links are needed, use `PagedModel`.

| Type | Content | Pagination metadata |
|---|---|---|
| `CollectionModel<T>` | A set of representations | No standard page metadata |
| `PagedModel<T>` | Current page content | Has `PageMetadata` and navigation links |
| `Page<T>` | Spring Data query result | Has page info at the data layer |

If a service returns `Page<Person>`, you can use `PagedResourcesAssembler<Person>` to convert it into `PagedModel<EntityModel<PersonRepresentation>>`. Do not convert a `Page` into a `List` and use `CollectionModel` if the API needs to expose pagination metadata, because `totalElements` and `totalPages` information would be lost.

For small collections that do not need pagination, `CollectionModel` and `toCollectionModel(...)` are the simpler choice.

## 10. Testing a collection model with MockMvc

Tests should verify both levels:

- The collection's self link.
- Each item's self link.
- Content and relation names inside `_embedded`.
- The HAL media type.

Example:

~~~java
@WebMvcTest(PersonController.class)
@Import(PersonModelAssembler.class)
class PersonControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    PersonService service;

    @Test
    void returnsCollectionWithItemAndCollectionLinks() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.findAll()).willReturn(List.of(person(id)));

        mvc.perform(get("/people").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/people")))
            .andExpect(jsonPath("$._embedded.people[0].id")
                .value(id.toString()))
            .andExpect(jsonPath("$._embedded.people[0].name")
                .value("Lan"))
            .andExpect(jsonPath("$._embedded.people[0]._links.self.href")
                .value(endsWith("/people/" + id)));
    }
}
~~~

The `person(id)` fixture creates a `Person` object named Lan. The `people` relation is declared with `@Relation(collectionRelation = "people")`.

Common imports:

~~~java
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

Depending on your Spring Boot configuration and Spring version, the slice test may need to import additional hypermedia configuration or service configuration. Keep the test setup aligned with the application's `ApplicationContext`.

### 10.1. Testing an empty collection

When the service returns an empty list:

~~~java
given(service.findAll()).willReturn(List.of());

mvc.perform(get("/people").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

Do not assert that `$._embedded.people` must exist if the serializer omits embedded relations when content is empty. Verify that the response still represents the collection and includes the self link.

### 10.2. Testing that each item has its own link

When the collection has multiple elements, verify that each item's href is generated from its corresponding ID. This catches bugs where the assembler uses the wrong ID or every item points to the same URI.

### 10.3. Testing the embedded collection relation

If `@Relation(collectionRelation = "people")` is changed to another name, the HAL structure changes as well. Testing the relation protects the contract clients rely on. Do not let clients depend on Java class names or Spring's inferred relations if those names have not been explicitly declared.

## 11. Common pitfalls when creating collection models

| Pitfall | Consequence | Fix |
|---|---|---|
| Returning only a list of plain DTOs | Items have no navigation links | Use `EntityModel` or `RepresentationModel` for items |
| Adding self links only to items | The collection has no self link | Add links at the `CollectionModel` level |
| Assuming `toCollectionModel` adds collection links automatically | Response lacks the collection's self link | Add links in the controller or override the method |
| Using the wrong generic type | Cannot add item links or produces wrong serialization structure | Choose `CollectionModel<EntityModel<DTO>>` when items need links |
| Not declaring a relation for the embedded collection | Relation name may rely on default inference | Use `@Relation` and test the name |
| Treating an empty collection as a non-existent endpoint | Clients handle the state incorrectly | Return an empty collection with a self link |
| Dropping filters from the self link | Clients navigate back to a different result set | Pass current filter and sort parameters |
| Using `CollectionModel` for data needing page metadata | Loses total pages and page navigation info | Use `PagedModel` |
| Duplicating link creation logic across many places | Inconsistent hrefs and relations | Centralize in an assembler |
| Assuming links grant access permissions | Endpoints can still be called directly | Enforce permissions and business rules on the server |

## 12. Process for creating a collection model

When building an endpoint that returns a hypermedia collection, follow this sequence:

1. Identify the domain type and the fields allowed to be exposed.
2. Create an item DTO and declare the relation for the embedded collection.
3. Implement `RepresentationModelAssembler<T, EntityModel<D>>`.
4. In `toModel(...)`, convert the domain object into a DTO and build the item's self link.
5. In the controller, call `assembler.toCollectionModel(iterable)`.
6. Add the self link and other collection-level links.
7. Preserve current filter/sort parameters in links if the response is a filtered collection.
8. Use `PagedModel` if the API needs pagination metadata and navigation.
9. Test non-empty collections, empty collections, embedded relations, and links at both levels.

## 13. Conclusion

`RepresentationModelAssembler` helps convert individual domain objects into hypermedia representations via `toModel(...)`. The `toCollectionModel(...)` method applies that conversion to an iterable and returns a `CollectionModel`. As a result, DTO creation and per-item link logic are reused, while the controller can add collection-level links.

When combining `CollectionModel<EntityModel<DTO>>`, each item's self link and the collection's self link remain clearly separated. `@Relation` controls the embedded relation name in HAL; MockMvc tests protect the content, relations, and hrefs. For data requiring pagination, use `PagedModel` to preserve metadata and navigation links instead of losing that information by converting to a plain collection.
