# Domain types in sample data and matching repository selection

## Objectives and scope

A sample data file can contain multiple types of objects: categories, products, customers, or orders. When loading data at the repository layer, Spring Data needs to know which domain type each object belongs to in order to pick the right repository.

This lesson belongs to the **Data Initialization** chapter of the **SPRING_DATA_COMMONS** module. The focus is the relationship between type metadata in fixtures, Java objects after deserialization, and metadata of registered repositories.

After this lesson, you will be able to:

1. Explain the role of `_class` in the JSON repository populator.
2. Choose the right domain type and ID type for a repository.
3. Distinguish type-reading errors, repository-lookup errors, and data-saving errors.
4. Handle fixtures containing multiple aggregates without assuming automatic cascading or linking.
5. Recognize limitations regarding multiple stores, reactive repositories, re-runs, and transactions.

The primary example uses Java 17 or higher, Spring Data Commons 4.x with Jackson 3, and a configured imperative MongoDB application. MongoDB is purely an illustrative store. The type-based routing mechanism belongs to Commons; actual models, mappings, and save behavior must still fit the store module.

The JSON and Java snippets in this lesson are practice material. They describe the example's resources and code units, without requiring every application to use those exact packages or collection names.

## 1. Flow from sample data to repository

Conceptual flow:

~~~mermaid
flowchart LR
    A["JSON or XML resource"] --> B["ResourceReader"]
    B --> C["Object with concrete Java type"]
    C --> D["Look up repository metadata by domain type"]
    D --> E["RepositoryInvoker"]
    E --> F["save on selected repository"]
    F --> G["Store-specific mapping and save operation"]
~~~

With the example's JSON reader, a record:

~~~json
{
  "_class": "com.example.seed.Product",
  "id": "prd-coffee",
  "sku": "COFFEE-01",
  "name": "Coffee",
  "categoryId": "cat-drinks"
}
~~~

is used to instantiate an object of `com.example.seed.Product`. The infrastructure then locates the repository managing that object's type.

It does not select the repository by:

- ID prefix.
- JSON filename.
- A collection name written in the fixture.
- Field names like `sku` or `categoryId`.
- A bean name guessed from the `_class` string.

If the Java object is Product, a repository must manage Product or be determined by infrastructure metadata as matching that type.

An overview of the mechanism is presented in [Spring Data Commons — Repository Populators](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.repository-populators).

## 2. Three type concepts to separate

| Concept | Example | Role |
|---|---|---|
| Domain type | `Product` | The object type managed by the repository |
| ID type | `String` | The identifier type used by the repository |
| Repository type | `ProductRepository` | Interface providing operations for the domain type |

Example:

~~~java
public interface ProductRepository
    extends CrudRepository<Product, String> {
}
~~~

In this signature:

- Product is the domain type.
- String is the ID type.
- ProductRepository is the repository interface.

`_class` in the fixture must help the reader instantiate **Product**, not ProductRepository.

Two repositories can both use String as their ID type while managing two different domains. Having `"id": "sample-001"` in both records does not route them to the same repository.

These generics are fundamental elements of [Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

### Domain type does not necessarily match the API response type

If a public endpoint returns `ProductSummaryResponse`, that does not mean repository fixtures should use:

~~~json
{
  "_class": "com.example.api.ProductSummaryResponse",
  "id": "prd-coffee",
  "name": "Coffee"
}
~~~

The reader can instantiate that DTO if the class exists and the data is valid. However, if no repository manages this DTO, the repository selection step cannot work as intended.

To use a fixture schema independent of domain classes, you need a loader that maps fixture DTOs to aggregates before calling repositories. A repository populator does not automatically infer a mapping from matching field names.

## 3. _class selects the class to instantiate

In the example's Jackson resource reader, the default type key is `_class`. The value is typically a fully qualified class name:

~~~json
{
  "_class": "com.example.seed.Category",
  "id": "cat-drinks",
  "name": "Drinks"
}
~~~

The reader reads the type metadata, resolves the class via the class loader, and deserializes the object into that class.

Different values:

| Value | Suitable by default for the example? |
|---|---|
| `com.example.seed.Category` | Yes, if the class exists and is deserializable |
| `Category` | No automatic mechanism prepends the application's package |
| `categoryRepository` | An illustrative bean name, not a domain class name |
| `categories` | Might be a collection name, not automatically a domain class |
| `category` | Does not automatically become a domain alias |

When renaming a package or class, fixtures using fully qualified class names must also be updated accordingly.

Lookup behavior can be checked against [JacksonResourceReader](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/init/JacksonResourceReader.html) and [the reader source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/init/JacksonResourceReader.java).

### Renaming the type key differs from creating aliases

The reader can be configured to use a different key:

~~~java
JacksonResourceReader reader = new JacksonResourceReader();
reader.setTypeKey("entityType");
~~~

Fixtures can then place the class name under `entityType`. This operation changes the **key name**; it does not create a lookup table from `"product"` to Product.class.

If you want a schema like:

~~~json
{
  "kind": "product",
  "id": "prd-coffee",
  "name": "Coffee"
}
~~~

you need a reader or loader with explicitly defined kind-mapping rules. Do not simply rename the type key to `kind` and expect the default reader to understand arbitrary shorthand names.

Fixtures containing class information should be application-controlled resources. Do not directly reuse this class-resolution mechanism to accept arbitrary class names from HTTP requests.

## 4. Example with two aggregates and two repositories

To illustrate concretely, we use two records with MongoDB mappings.

### 4.1. Category

~~~java
package com.example.seed;

import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("sample_categories")
public record Category(
    @Id String id,
    String name
) {
    public Category {
        Objects.requireNonNull(id, "category id is required");
        Objects.requireNonNull(name, "category name is required");
    }
}
~~~

### 4.2. Product

~~~java
package com.example.seed;

import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("sample_products")
public record Product(
    @Id String id,
    String sku,
    String name,
    String categoryId
) {
    public Product {
        Objects.requireNonNull(id, "product id is required");
        Objects.requireNonNull(sku, "sku is required");
        Objects.requireNonNull(name, "product name is required");
        Objects.requireNonNull(categoryId, "category id is required");
    }
}
~~~

The constructors only check a few required values in the example. They do not yet check SKU uniqueness or Category existence.

The model uses pre-assigned IDs and a simple `categoryId` field. It does not declare an ORM relationship or an automatic Category lookup mechanism.

### 4.3. Repositories

~~~java
package com.example.seed;

import org.springframework.data.repository.CrudRepository;

public interface CategoryRepository
    extends CrudRepository<Category, String> {
}
~~~

~~~java
package com.example.seed;

import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
    extends CrudRepository<Product, String> {

    Optional<Product> findBySku(String sku);
}
~~~

The application needs the MongoDB module and configuration registering these repositories. Domain annotations together with module configuration determine the store; Commons interfaces alone do not create a database connection.

If switching to JPA, JDBC, or another store, design the appropriate model/mapping and configuration. Do not add one store's annotations and assume this record automatically becomes a valid entity for every other store.

## 5. One fixture can contain multiple domain types

Suppose resource `seed/catalog.json` has the contents:

~~~json
[
  {
    "_class": "com.example.seed.Category",
    "id": "cat-drinks",
    "name": "Drinks"
  },
  {
    "_class": "com.example.seed.Product",
    "id": "prd-coffee",
    "sku": "COFFEE-01",
    "name": "Coffee",
    "categoryId": "cat-drinks"
  }
]
~~~

Each top-level element declares its own type. The infrastructure can produce a heterogeneous list of Java objects:

~~~text
Category
Product
~~~

During population, each object is routed to its matching repository.

| Element | Class after JSON reading | Expected repository |
|---|---|---|
| Sample Category | `Category.class` | CategoryRepository |
| Sample Product | `Product.class` | ProductRepository |

You do not have to put only one domain type per file. Splitting files by aggregate can still help with organization, ordering, and diagnostics, yet filenames do not replace type metadata.

### Keep root metadata clear

Place each root object's type key in an obvious position matching the resource reader's schema. Do not rely on metadata tucked inside a nested object to guess the root type.

The `categoryId` field only holds an ID. It does not make the populator automatically look up Category and replace the field with a Category object.

If a record uses a different schema such as `"category": {"id": "..."}`, that is a different model requiring matching constructors, mappings, and relationship rules.

## 6. Configuring the populator for the right Jackson version

With Spring Data Commons 4.x and Jackson 3, you can use:

~~~java
package com.example.seed;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.data.repository.init.JacksonRepositoryPopulatorFactoryBean;

@Configuration
@Profile("demo-data")
public class SampleDataConfiguration {

    @Bean
    JacksonRepositoryPopulatorFactoryBean sampleDataPopulator() {
        JacksonRepositoryPopulatorFactoryBean factory =
            new JacksonRepositoryPopulatorFactoryBean();

        factory.setResources(new Resource[] {
            new ClassPathResource("seed/catalog.json")
        });

        return factory;
    }
}
~~~

This snippet only configures resource reading and repository population. It assumes the database, mappings, and repositories are already configured by the application, and the `demo-data` profile is active when sample data should be loaded.

The factory bean integrates into the application context lifecycle. You do not need to call populate directly inside the `@Bean` method before the context finishes registering required components.

The API is documented in [JacksonRepositoryPopulatorFactoryBean](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/init/JacksonRepositoryPopulatorFactoryBean.html).

### Do not mix Jackson 2 and Jackson 3

| Infrastructure | Illustrative reader/factory | Corresponding ObjectMapper |
|---|---|---|
| Jackson 3 line of Commons 4.x | `JacksonResourceReader` / `JacksonRepositoryPopulatorFactoryBean` | `tools.jackson.databind.ObjectMapper` |
| Jackson 2 line in supported versions | `Jackson2ResourceReader` / `Jackson2RepositoryPopulatorFactoryBean` | `com.fasterxml.jackson.databind.ObjectMapper` |

The newer classes do not have the number 3 in their names. Do not invent a name like `Jackson3RepositoryPopulatorFactoryBean` by guessing.

The Jackson2 factory has been deprecated since Commons 4.0 in favor of the new factory. That does not mean renaming the class alone suffices if dependencies or mappers still belong to the other Jackson branch.

See version details in [Jackson2RepositoryPopulatorFactoryBean](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/init/Jackson2RepositoryPopulatorFactoryBean.html).

If configuring a custom mapper, handle type metadata and domain fields properly. The referenced default reader has a policy of ignoring unknown properties; therefore, readable JSON does not prove every field name in the fixture matches business intent.


## 7. Repositories are selected from registered metadata

`Repositories` is an abstraction for accessing repositories and their metadata in a bean factory. You can query:

~~~java
Repositories repositories = new Repositories(applicationContext);

boolean exists = repositories.hasRepositoryFor(Product.class);

Optional<Object> selected =
    repositories.getRepositoryFor(Product.class);
~~~

Variables in this snippet assume an appropriately configured and initialized application context.

A bean named `productRepository` is not enough to prove it is the repository managing Product. The infrastructure needs domain/repository metadata produced during repository creation.

Nor should you select a repository by the bean's runtime proxy class. The proxy class may bear an internal technical name different from the interface; domain metadata and repository interface are what must be checked.

See the [Repositories](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/Repositories.html) API.

### Verifying repository, domain, and ID type together

An inspection utility for the example:

~~~java
package com.example.seed;

import org.springframework.data.repository.core.RepositoryInformation;
import org.springframework.data.repository.support.Repositories;

public final class SeedRepositoryInspection {

    private SeedRepositoryInspection() {
    }

    public static void requireTarget(
        Repositories repositories,
        Class<?> expectedDomain,
        Class<?> expectedRepository,
        Class<?> expectedIdType
    ) {
        RepositoryInformation information = repositories
            .getRepositoryInformationFor(expectedDomain)
            .orElseThrow(() -> new IllegalStateException(
                "No repository metadata for "
                    + expectedDomain.getName()
            ));

        if (!information.getDomainType().equals(expectedDomain)) {
            throw new IllegalStateException(
                "Unexpected repository domain type"
            );
        }

        if (!information.getRepositoryInterface()
                .equals(expectedRepository)) {
            throw new IllegalStateException(
                "Unexpected repository interface for "
                    + expectedDomain.getName()
            );
        }

        if (!information.getIdType().equals(expectedIdType)) {
            throw new IllegalStateException(
                "Unexpected repository ID type"
            );
        }

        if (information.isReactiveRepository()) {
            throw new IllegalStateException(
                "This initializer expects an imperative repository"
            );
        }

        if (!information.getCrudMethods().hasSaveMethod()) {
            throw new IllegalStateException(
                "The repository does not expose save"
            );
        }

        Object selected = repositories
            .getRepositoryFor(expectedDomain)
            .orElseThrow(() -> new IllegalStateException(
                "Repository instance not available"
            ));

        if (!expectedRepository.isInstance(selected)) {
            throw new IllegalStateException(
                "The selected bean does not match the expected interface"
            );
        }
    }
}
~~~

It can be called in a test or custom initializer:

~~~java
SeedRepositoryInspection.requireTarget(
    repositories,
    Category.class,
    CategoryRepository.class,
    String.class
);

SeedRepositoryInspection.requireTarget(
    repositories,
    Product.class,
    ProductRepository.class,
    String.class
);
~~~

The helper intentionally requires the domain type and repository interface to match the example's design exactly. If your application supports subtypes or inheritance, define the corresponding policy.

This is an application-written inspection tool. The default populator factory does not call this helper automatically. To verify all targets before saving, explicitly incorporate this step into an appropriate loader or test the configuration before use.

The metadata used here belongs to [RepositoryMetadata](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMetadata.html) and [CrudMethods](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/CrudMethods.html).

## 8. Having a repository is not enough; a suitable save method is required

A read-only repository can be valid for the application:

~~~java
public interface ProductReadRepository
    extends Repository<Product, String> {

    Optional<Product> findById(String id);
}
~~~

Yet it does not provide the save method the initializer needs.

Similarly, `PagingAndSortingRepository` in modern Spring Data generations does not automatically extend full CRUD. An interface can read and paginate without having a corresponding save capability.

You do not have to expose every method of CrudRepository. You can define compatible methods as needed, provided the save method is properly recognized by the infrastructure.

A custom method named `importProduct` does not automatically become the method the populator calls just because it accepts Product.

`RepositoryInvoker` is the class abstracting CRUD method invocation. Without a save method, calling `invokeSave` is not considered successful. See [RepositoryInvoker](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/support/RepositoryInvoker.html).

### Generic base repositories must be specialized

Example base interface:

~~~java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface SeedBaseRepository<T, ID>
    extends CrudRepository<T, ID> {
}
~~~

A concrete repository needs to bind T and ID, such as Product and String. Do not expect a still-generic base interface to resolve the domain type automatically for every sample object.

`@NoRepositoryBean` prevents the infrastructure from trying to instantiate that base repository directly. The concrete repository's metadata is what gets used when routing fixtures.

## 9. Two different "selections" when using multiple modules

In a multi-store application, distinguish:

1. At bean registration time: which module does the repository interface belong to?
2. At population time: which registered repository receives the domain object?

`_class` handles instantiating the object type; it does not replace module selection configuration.

For example, a system with:

~~~text
ProductDocument -> Mongo repository
ProductEntity   -> JPA repository
~~~

Two distinct domain classes clearly express two storage models. The fixture points to each class, and each class must have a matching repository in the context.

When multiple repository factories are present, Spring Data offers stricter configuration modes to determine bindings based on module interfaces, domain annotations, and scan scopes. See [Using Repositories with Multiple Spring Data Modules](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html#repositories.multiple-modules).

### Same domain type, multiple repositories

Suppose two repositories both manage `Product.class` but serve different purposes or stores. The fixture:

~~~json
{
  "_class": "com.example.seed.Product",
  "id": "prd-coffee",
  "sku": "COFFEE-01",
  "name": "Coffee",
  "categoryId": "cat-drinks"
}
~~~

does not indicate on its own whether it wants the first or second repository.

Do not assume that:

- Both repositories will be invoked together.
- The filename decides the target repository.
- A `@Qualifier` on another service controls the populator.
- Scan order is always a stable contract for target selection.

Priority configuration can affect how a registry selects repositories in a given infrastructure. If an application has multiple candidates, check the actual lookup result for your version/configuration rather than guessing.

You can inspect the registry mechanism in [Repositories source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/support/Repositories.java).

If you need to seed into two stores, use an initializer calling both targets explicitly, or separate models, contexts, or initialization flows appropriately. One object in a fixture is not a fan-out command saving to every repository of a similar type.

### Module interfaces and annotations must stay consistent

If a model carries annotations from multiple stores, or scan scopes overlap, repository binding can become ambiguous.

In the main MongoDB example, Category and Product carry `@Document` and repositories are registered through the MongoDB module. If switching a repository to `JpaRepository`, the model must also be a valid JPA model; do not just swap the interface to "force" sample data into a different database.

Repository creation and scan scoping are described in [Creating Repository Instances](https://docs.spring.io/spring-data/commons/reference/repositories/create-instances.html).

## 10. Do not confuse fixture _class with store type hints

Spring Data MongoDB can also store a `_class` field inside documents for type mapping. `@TypeAlias` can be used to customize how the type hint is represented at the mapping layer.

Despite sharing the same field name, these are two separate processing points:

| Stage | Processing component | Purpose |
|---|---|---|
| Reading JSON fixture | Repository ResourceReader | Instantiate Java objects from sample data |
| Reading/writing MongoDB documents | MappingMongoConverter and type mapper | Convert between objects and documents in the store |

Therefore, a MongoDB alias such as:

~~~java
@TypeAlias("product")
~~~

does not automatically make the default JacksonResourceReader understand:

~~~json
{
  "_class": "product"
}
~~~

The example's reader resolves class names via the class loader. To use aliases in fixtures, you need an alias-resolution mechanism inside the fixture reading path itself.

MongoDB's type hint policy is covered separately in [MongoDB Type Mapping](https://docs.spring.io/spring-data/mongodb/reference/mongodb/converters-type-mapping.html).

Similarly, a table, collection, or keyspace name is not a class name. Renaming a storage target may not require changing fixtures if the domain type and data keep the same contract.

## 11. Nested aggregates are not automatically split to other repositories

Example Product fixture containing a nested object:

~~~json
{
  "_class": "com.example.seed.Product",
  "id": "prd-coffee",
  "sku": "COFFEE-01",
  "name": "Coffee",
  "category": {
    "id": "cat-drinks",
    "name": "Drinks"
  }
}
~~~

This JSON does not match the lesson's main Product model because that model has `categoryId`, not a `category` property.

Even if the domain had a Category property and the reader built the graph, the populator does not implicitly treat each nested object as a root to route to its own repository. It saves the root returned by the reader through the populate mechanism.

Saving the graph might mean:

- An embedded document in one store.
- A cascaded relationship in another model.
- A reference requiring the target aggregate to be saved first.
- A graph unsupported by the store under the current configuration.

Do not treat nested JSON as proof of cascading or ID-based lookup.

### Referenced IDs do not automatically create constraints

In the main fixture:

~~~json
"categoryId": "cat-drinks"
~~~

merely assigns a string to Product. It does not prove the corresponding Category exists.

If business rules require every Product to reference a valid Category, check that condition at the appropriate layer. Placing Category before Product in the file does not replace relationship validation.

If using store-generated IDs, subsequent sample objects also do not automatically receive the ID just generated for an earlier object. A loader needs an explicit linking mechanism if you want that behavior.

You can use stable sample IDs when the model/store allows, or use a loader coordinating saves and capturing returned instances to establish links.

## 12. The right type does not prove save has the right semantics

Finding the matching repository solves only one stage.

Still ahead are:

- Domain constructors or invariants.
- Field and ID mappings.
- New-entity detection.
- Versioning/optimistic locking.
- Database constraints.
- Callbacks and auditing.
- Transactions and infrastructure failures.

In JPA, save can result in persist or merge depending on entity state. Pre-assigned IDs and versions affect new-entity detection. See [Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html).

In MongoDB, save/insert and document mapping have their own contracts. Do not assume switching stores preserves identical ID semantics or update behavior. See [Saving, Updating, and Removing Documents](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html).

### Re-running does not automatically become idempotent

A fixture using stable IDs can make repeated outcomes easier to control in some models, yet it does not guarantee every run is free of side effects.

Determine:

- Should a subsequent run update, skip, or fail if data already exists?
- May data edited after the previous seed be overwritten?
- Must existing createdAt or version values be preserved?
- Do unique keys besides the ID cause conflicts?
- Do callbacks trigger tasks or events on every save?

A repository populator is not a migration tool with per-record versioning and completion state.

### Auditing runs through configured infrastructure

If the domain uses auditing, saved values may be affected by callbacks, DateTimeProvider, and AuditorAware.

At startup time, there may be no current HTTP user. If a system identity or deterministic timestamp is needed in tests, configure them appropriately instead of assuming fixtures dictate all metadata.

Auditing must also be enabled per module to work. See [Spring Data Commons Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).


## 13. Lifecycle and transactions must be understood accurately

The example's populator factory integrates with the corresponding application context refresh event. It builds a repository registry from the context and populates the configured resources.

That does not mean:

- Every file is always a single transaction.
- All stores roll back together if one element fails.
- Other runners or initializers run in the right order merely because they have similar names.
- One successful startup turns a fixture into permanently once-only loaded data.

The lifecycle mechanism is shown in [AbstractRepositoryPopulatorFactoryBean](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/init/AbstractRepositoryPopulatorFactoryBean.java).

### Calling save per object is not automatic bulk insert

In the referenced populator flow, each object is passed through RepositoryInvoker to call save.

A large JSON array does not turn all elements into an optimized database bulk statement. If large data volumes are needed, batching, import strategies, or store-specific tools must be evaluated separately.

If a save operation on a later element fails, earlier saved elements may remain if there is no appropriate surrounding transaction. Earlier resources may also have been processed already.

Putting `@Transactional` only on the factory bean method does not place the later population run inside that bean-creation method's transaction.

To achieve atomicity, identify the real execution boundary, transaction manager, and store capabilities. With multiple stores, do not assume distributed transactions exist just because all repositories live in the same context.

The invoker save flow is shown in [ResourceReaderRepositoryPopulator](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/repository/init/ResourceReaderRepositoryPopulator.java).

### When coordinating relationships or business rules is required

A custom initializer is often a better fit if you need to:

- Read all fixtures and validate everything before the first write.
- Resolve aliases or business codes instead of class names.
- Call services to create aggregates with complex invariants.
- Save object A, obtain its generated ID, and then create B.
- Explicitly select among multiple repositories for the same type.
- Apply skip/update/replace policies against existing data.
- Control transactions or retries at a defined boundary.

You do not have to write a custom loader for every fixture. For simple models, clear repositories, and project-controlled data, the built-in populator may suffice.

## 14. Reactive repositories need a matching initialization flow

The main example uses imperative repositories. Do not assume replacing:

~~~java
CrudRepository<Product, String>
~~~

with:

~~~java
ReactiveCrudRepository<Product, String>
~~~

preserves all behavior of the imperative populator.

The referenced ResourceReaderRepositoryPopulator flow calls `invokeSave` and does not describe a pipeline coordinating publishers, subscriptions, and completion for reactive operations.

For reactive stores, identify supported initializer mechanisms or coordinate saves explicitly in the reactive model. Completion criteria must mean the save work actually completed under the contract, not merely that a publisher was constructed.

Nor is calling `subscribe()` and letting the initializer return immediately proof that seeding finished. Lifecycle, errors, and application readiness must be tied to actual execution.

Capabilities of each repository kind are outlined in [Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html). Also check the specific integration of your active store module.

## 15. Testing in three stages

Thorough testing needs to separate at least three questions:

| Stage | Question |
|---|---|
| Reading fixtures | Did each item become the right class and keep the right values? |
| Selecting repositories | Does context metadata point to the right repository and save method? |
| Actual saving | Is the data in the right store with valid IDs, links, and constraints? |

A passing parser test does not prove the database was written. An application starting without deserialization errors also does not prove misspelled fields were caught.

### 15.1. Testing the reader from in-memory data

Example using the Category/Product records above and the Commons 4.x Jackson reader:

~~~java
package com.example.seed;

import java.nio.charset.StandardCharsets;
import java.util.List;

import org.junit.jupiter.api.Test;

import org.springframework.core.io.ByteArrayResource;
import org.springframework.data.repository.init.JacksonResourceReader;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SeedTypeResolutionTest {

    private final JacksonResourceReader reader =
        new JacksonResourceReader();

    private Object read(String json) throws Exception {
        return reader.readFrom(
            new ByteArrayResource(
                json.getBytes(StandardCharsets.UTF_8)
            ),
            getClass().getClassLoader()
        );
    }

    @Test
    void readsEachRootUsingItsOwnDomainType() throws Exception {
        String json = """
            [
              {
                "_class": "com.example.seed.Category",
                "id": "cat-drinks",
                "name": "Drinks"
              },
              {
                "_class": "com.example.seed.Product",
                "id": "prd-coffee",
                "sku": "COFFEE-01",
                "name": "Coffee",
                "categoryId": "cat-drinks"
              }
            ]
            """;

        Object decoded = read(json);
        List<?> objects = assertInstanceOf(
            List.class,
            decoded
        );

        assertEquals(2, objects.size());

        Category category = assertInstanceOf(
            Category.class,
            objects.get(0)
        );

        Product product = assertInstanceOf(
            Product.class,
            objects.get(1)
        );

        assertEquals("cat-drinks", category.id());
        assertEquals("prd-coffee", product.id());
        assertEquals("COFFEE-01", product.sku());
        assertEquals(category.id(), product.categoryId());
    }

    @Test
    void requiresTheTypeMetadata() {
        String json = """
            {
              "id": "cat-drinks",
              "name": "Drinks"
            }
            """;

        assertThrows(
            IllegalArgumentException.class,
            () -> read(json)
        );
    }

    @Test
    void doesNotTreatARepositoryBeanNameAsADomainClass() {
        String json = """
            {
              "_class": "categoryRepository",
              "id": "cat-drinks",
              "name": "Drinks"
            }
            """;

        assertThrows(
            IllegalArgumentException.class,
            () -> read(json)
        );
    }
}
~~~

This sample uses in-memory resources and JUnit. It verifies type resolution/deserialization without creating repositories or writing data.

When upgrading the reader or configuring mappers, keep tests aligned with the actual contract of your active version. Do not turn a long internal Jackson error message into a test contract if the application only needs to distinguish error categories.

### 15.2. Inspecting metadata in a real application context

In an integration test with the module/store configured, create the registry from that context and invoke the helper:

~~~java
Repositories repositories = new Repositories(context);

SeedRepositoryInspection.requireTarget(
    repositories,
    Category.class,
    CategoryRepository.class,
    String.class
);

SeedRepositoryInspection.requireTarget(
    repositories,
    Product.class,
    ProductRepository.class,
    String.class
);
~~~

This snippet requires a context with real repositories and metadata generated by Spring Data infrastructure. Merely registering a mock named like the repository in a bean factory does not necessarily create the metadata needed for Repositories discovery.

If the test aims to verify module binding, use the corresponding module configuration instead of mocking lookup results.

### 15.3. Readback via repository

After the initializer completes against an appropriate test store:

~~~java
Category category = categories
    .findById("cat-drinks")
    .orElseThrow();

Product product = products
    .findById("prd-coffee")
    .orElseThrow();

assertEquals("Drinks", category.name());
assertEquals("COFFEE-01", product.sku());
assertEquals(category.id(), product.categoryId());
~~~

Here, `categories` and `products` are repositories injected into the integration test. Configure the test store and trigger the initializer under the exact lifecycle you want to test.

Only checking `count() > 0` can miss wrong repositories, wrong types, or broken links. Read back by exact ID and assert key fixture fields.

### 15.4. Verifying subsequent runs

Re-run the fixture against existing data and verify the chosen policy:

- Did the record count change as expected?
- Were modified values preserved or updated intentionally?
- Were there unique constraint or optimistic locking errors?
- Did auditing/callbacks produce acceptable effects?
- If one record failed mid-run, does the remaining state match the designed transaction boundary?

These are testing patterns and practice guidance; the lesson does not claim tests were executed on a specific application or database.

## 16. Classifying errors to fix the right stage

| Symptom | Stage to check | Common cause |
|---|---|---|
| Type key not found | Resource reading | Missing `_class` or reader uses a different type key |
| Class cannot be resolved | Type resolution | Wrong package, renamed class, class not on classpath |
| Right class but object creation fails | Deserialization | Constructor, required values, or field types mismatch |
| Object is a non-domain DTO | Repository selection | Fixture points to a type not managed by any repository |
| No repository found | Registration/lookup | Wrong scan, profile, context, or domain generics |
| Unexpected repository selected | Registry | Multiple repositories for the same domain or unclear module setup |
| Repository exists but cannot save | Invocation | Read-only repository or missing compatible save method |
| Save fails at the store | Mapping/persistence | ID, version, constraints, schema, or connection |
| Product has categoryId but Category is absent | Data/linking | No validation mechanism or related seed did not complete |
| Extra data appears on next run | Re-run policy | Newly generated IDs or non-idempotent seed |
| Type alias readable from DB fails in fixture | Wrong metadata layer | Store alias is not automatically a ResourceReader alias |
| Publisher created but no data written | Execution model | Completion of reactive operation was not coordinated |
| Some records exist despite seed failure | Transactions | No atomic boundary wrapping the entire job |

Fixing errors at the right stage avoids irrelevant changes. For instance, renaming a repository bean will not fix a class loader failure; adding a `collection` field to JSON will not fix a DTO having no managing repository.

## 17. When to use which option?

| Scenario | Potentially suitable approach |
|---|---|
| Small fixtures, clear domains, clear save targets | Built-in repository populator |
| Prefer reading XML instead of JSON | Suitable ResourceReader/unmarshaller with repository mechanism |
| Want stable aliases decoupled from Java names | Reader or loader with a controlled mapping table |
| Need to call services to build valid business aggregates | Custom initializer orchestrating services |
| Need save results to wire generated IDs | Loader retaining returned instances/IDs and linking explicitly |
| Same domain must be saved to two stores | Call each target explicitly instead of relying on ambiguous lookup |
| Reactive store | Seed flow managing publishers, errors, and completion |
| Large data or versioned migrations | Batch/import/migration mechanism matching real requirements |

Store-independent at the Commons layer means the mechanism uses the repository abstraction rather than hardcoding a single SQL dialect. It does not mean every store shares the same schema, transactions, cascading, ID generation, or lifecycle callbacks.

## 18. Practice exercises

1. Define two aggregates with explicit repositories and ID types.
2. Write a fixture containing type metadata for each root object.
3. Use the reader matching your Jackson version to inspect classes and values after deserialization.
4. Inspect the repository interface, domain type, ID type, and save method in the context.
5. Load the fixture into a supported test store and read records back by ID.
6. Try changing type metadata to a repository bean name and classify the resulting error.
7. Try a loadable class that has no managing repository.
8. Try a read-only repository to observe how it differs from a deserialization error.
9. Explicitly design how two aggregates are linked instead of relying on nested JSON.
10. Re-run the fixture and verify your update/skip/error policy.
11. If using multiple modules, check both module binding and runtime repository lookup.
12. When aliases, complex relationships, or reactive flows are needed, choose a loader capable of coordinating them.

The key takeaway to explain is: **type metadata instantiates the domain object; repository metadata determines the save target; save executes through the store implementation; being able to read a fixture does not mean the right repository was chosen or data initialization succeeded.**
