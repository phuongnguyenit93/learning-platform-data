# Loading JSON via Jackson or XML via Spring OXM

A learning application, demo environment, or test suite may need an initial set of products. Spring Data Commons provides a repository populator mechanism to read objects from resources and save them through the corresponding repositories. JSON can be read using Jackson integration; XML can be converted into objects via Spring OXM's `Unmarshaller` abstraction.

In the **Data Initialization** chapter of **Spring Data Commons**, this lesson focuses on the path from documents to domain objects and the save operation. The mechanism uses repositories instead of hardcoding table/collection names in seed files, yet mapping, CRUD capabilities, transactions, callbacks, and auditing still depend on the storage module.

## 1. What does a repository populator do?

Conceptual pipeline:

```text
JSON or XML resource
    → appropriate ResourceReader
    → domain object or object collection
    → resolve repository for domain type
    → invoke save operation via repository invoker
    → module performs persistence
```

Components to distinguish:

| Component | Role |
|---|---|
| `Resource` | Identifies the document source, such as a classpath resource |
| Jackson reader | Reads JSON and instantiates objects using the required type information |
| OXM `Unmarshaller` | Converts XML into objects according to XML mapping |
| Repository populator | Coordinates reading and saving through repositories |
| Module repository | Provides persistence operations for the domain type |
| Schema/indexes and mapping | Underlying prerequisites for saving and reading data accurately |

Successfully reading JSON/XML does not prove objects have been persisted. Conversely, a single successful save does not prove the entire seed set completed if the process spans multiple objects or resources.

The populator does not automatically define schemas, generate all indexes, order business dependencies, or establish an update policy for existing data.

## 2. Prerequisites for loading data through repositories

The examples assume:

1. The domain type has valid persistence mapping for the active module.
2. The corresponding repository is registered as a bean in the application context.
3. The repository contract exposes a save operation usable by the invoker mechanism.
4. The data store, required schema/indexes, and connection are ready.
5. The JSON or XML library stack is compatible with the application's Spring Data configuration.

An illustrative repository contract:

```java
package example.catalog;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, String> {
}
```

The interface provides CRUD operations and domain/ID metadata. It still needs to be discovered and implemented by the appropriate Spring Data module.

Do not assume an arbitrary DAO or an interface with only a few read methods will be picked automatically by the populator to save objects. In a multi-module application, verify which repository owns the domain and how the module recognizes its mapping.

The examples illustrate the synchronous repository path. Do not treat reactive or coroutine repositories as an automatic drop-in replacement for every synchronous factory/invoker shown.

## 3. Product model used for the examples

Assume domain `example.catalog.Product` has a string ID and a title:

```java
package example.catalog;

import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(name = "product")
@XmlAccessorType(XmlAccessType.FIELD)
public class Product {

    private String id;
    private String title;

    public Product() {
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }
}
```

This snippet shows the Java structure and XML mapping needed for the lesson. Persistence mapping identifying IDs, aggregates/entities, table/collection names, and other requirements must be configured according to your application's module; JAXB annotations do not replace persistence annotations.

The XML example uses the Jakarta XML Binding namespace with a compatible Spring OXM stack. An older version using a different namespace requires corresponding configuration; do not arbitrarily mix `javax` and `jakarta`.

If you only load JSON, adding JAXB mappings to the domain is not required. You can choose a single reader option without pulling in dependencies for the other.

## 4. Loading JSON via the Jackson repository populator

### 4.1. JSON resource with domain type information

An illustrative fixture, such as classpath resource `seed/products.json`:

```json
[
  {
    "_class": "example.catalog.Product",
    "id": "SEED-PRODUCT-001",
    "title": "Spring Data Basics"
  },
  {
    "_class": "example.catalog.Product",
    "id": "SEED-PRODUCT-002",
    "title": "Repositories and Pagination"
  }
]
```

In the corresponding JSON repository reader convention, `_class` supplies the domain class name to instantiate. It is neither a repository bean name nor a table/collection name.

Conceptual flow:

```text
_class = example.catalog.Product
    → instantiate Product from JSON
    → locate repository for Product
    → save via ProductRepository
```

A document can contain multiple objects and may include multiple domain types if the reader, metadata, and corresponding repositories support it. Each type must be instantiated properly and have a valid persistence path.

Class names in fixtures create coupling to application packages and classes. Renaming packages or domain classes can break fixtures even though the data looks unchanged.

`_class` is a convention of this reader path, not a general requirement for all JSON in the application. An ordinary request DTO does not need this field.

### 4.2. Java configuration with the corresponding Jackson 2 API

In versions providing the Jackson 2 integration API, you can use the factory bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.data.repository.init.Jackson2RepositoryPopulatorFactoryBean;

@Configuration
@Profile("local-seed")
class JsonSeedConfiguration {

    @Bean
    Jackson2RepositoryPopulatorFactoryBean jsonRepositoryPopulator() {
        Jackson2RepositoryPopulatorFactoryBean factory =
                new Jackson2RepositoryPopulatorFactoryBean();

        factory.setResources(new Resource[] {
                new ClassPathResource("seed/products.json")
        });

        return factory;
    }
}
```

This is an illustrative configuration for the API named `Jackson2RepositoryPopulatorFactoryBean`, not a guarantee that all Spring Data/Jackson lines share the same class name. If your project uses a different Jackson integration line, use the factory/reader supported by that version instead of guessing a new import.

`ClassPathResource` reads resources packaged on the classpath; it does not require the document to be a filesystem file accessible via `getFile()`. This works even when the application is packaged.

The `local-seed` profile controls configuration registration in the example. It does not guarantee the datasource points to test data; environment configuration must still target the intended store.

## 5. Jackson must be able to map the actual domain object

`_class` metadata only identifies the type to instantiate. Deserialization requirements must still be met:

| Requirement | Example issue |
|---|---|
| Object instantiation | Constructors, creators, or support for immutable types |
| Property mapping | JSON names differing from Java names without matching configuration |
| Data types | Strings that cannot convert to expected numbers, enums, or IDs |
| Extra modules | Date/time, Kotlin, or custom value types needing corresponding setup |
| Extra property policy | The reader has its own metadata and ObjectMapper must be configured accordingly |

Do not assume the ObjectMapper used by the populator is always the same instance as the HTTP controller's ObjectMapper. If the application customizes mappers, verify how your version's factory/reader receives that configuration.

Nor should you enable broad polymorphic typing system-wide just so a fixture with `_class` can be read. Fixtures and readers form a separate contract that should be restricted to application-managed initialization sources.

If the domain uses immutable objects, Java records, or Kotlin data classes, ensure the active Jackson path understands the constructors and property names. Persistence's ability to instantiate an object does not automatically mean the JSON reader creates it the same way.

## 6. Loading XML via Spring OXM

Spring OXM provides the `Unmarshaller` abstraction. A repository populator avoids forcing the application to write custom XML parsers for each load.

### 6.1. XML resource for a single Product

Example `seed/product-spring.xml`:

```xml
<product>
    <id>SEED-PRODUCT-001</id>
    <title>Spring Data Basics</title>
</product>
```

With the JAXB mapping from section 3, this document can be unmarshalled into a `Product`. The Java type comes from XML mapping and the unmarshaller, not from `_class` as in the JSON example.

### 6.2. Configuring Jaxb2Marshaller and the populator

```java
import example.catalog.Product;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.data.repository.init.UnmarshallerRepositoryPopulatorFactoryBean;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
@Profile("local-seed-xml")
class XmlSeedConfiguration {

    @Bean
    Jaxb2Marshaller seedUnmarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setClassesToBeBound(Product.class);
        return marshaller;
    }

    @Bean
    UnmarshallerRepositoryPopulatorFactoryBean xmlRepositoryPopulator(
            Jaxb2Marshaller seedUnmarshaller) {

        UnmarshallerRepositoryPopulatorFactoryBean factory =
                new UnmarshallerRepositoryPopulatorFactoryBean();

        factory.setUnmarshaller(seedUnmarshaller);
        factory.setResources(new Resource[] {
                new ClassPathResource("seed/product-spring.xml")
        });

        return factory;
    }
}
```

`Jaxb2Marshaller` can serve as the OXM `Unmarshaller`. You need the Spring OXM dependency along with compatible JAXB API/runtime artifacts; do not assume every JDK bundles the full XML Binding runtime.

This configuration is the XML alternative to the JSON option. If both configurations are enabled simultaneously loading the same IDs, the application must have a policy for the duplicate saves; do not enable both just to compare formats while ignoring the target data.

If only one format is needed, picking a single configuration keeps the initialization path easier to follow.

## 7. An XML document with multiple elements is not automatically multiple domain objects

The following document has an outer root element:

```xml
<products>
    <product>
        <id>SEED-PRODUCT-001</id>
        <title>Spring Data Basics</title>
    </product>
    <product>
        <id>SEED-PRODUCT-002</id>
        <title>Repositories and Pagination</title>
    </product>
</products>
```

You must know exactly what the unmarshaller and resource reader return. If the result is a `Products` wrapper, do not assume the populator will automatically treat an inner `products` property as a collection to save via `ProductRepository`.

Collection handling by the resource reader depends on the actual object type it receives. A business wrapper does not automatically become domain `Product` instances merely because it contains `<product>` elements inside.

Possible options include:

- Representing one domain object per XML resource, as in section 6.
- Configuring the unmarshaller/reader to return a collection structure supported by the populator path.
- Reading the wrapper in a dedicated initializer and passing each item to a service or repository under the required policy.

If using multiple resources, you can list additional `ClassPathResource` entries in the array passed to `setResources`. Organize dependent data ordering explicitly rather than expecting an XML wrapper to resolve every relationship automatically.

## 8. When does the loading process run?

The repository populator factories integrate with the application context lifecycle; population is triggered by their lifecycle mechanism tied to context initialization/refresh.

Note that configuring the bean does not merely create a reader object for the application to hold onto. When properly registered, the populator path performs reading and saving according to the infrastructure lifecycle.

Ensure repositories and persistence prerequisites are ready at that moment. If the application also runs migrations, schema initializers, or another startup loader, design the execution order carefully.

Do not infer that being able to inject a repository into another bean proves all seed resources have finished loading. Bean creation order, lifecycle callbacks, and initialization tools are not the same event.

Nor should you treat every refresh or restart as a migration that runs only once. If the loader is triggered again, repeated execution must be handled by the data policy.

A log line saying the reader opened a document is not proof that every object was successfully committed.

## 9. save does not guarantee idempotency

A fixture with fixed IDs helps identify records, but it is not enough to guarantee repeated runs yield identical results.

When `save` is called, the module may choose insert, update, or merge based on metadata, newness state, version, `Persistable`, or its specific implementation. The same ID can lead to an update, a conflict, a constraint error, or another outcome depending on configuration.

Scenarios to distinguish:

| Data strategy | Consequence to control |
|---|---|
| Newly generated IDs on every run | Can create duplicate records on reload |
| Fixed IDs | Aids identification but still needs a save/update policy |
| Seed only when absent | Must also handle concurrent startup execution |
| Seed updates existing records | Can overwrite user changes without explicit rules |
| Seed with version | Must understand optimistic locking and entity newness state |

Do not call `deleteAll()` before seeding just to avoid duplicates in an application whose data needs to be preserved. Wiping all data is a separate decision from loading a fixture.

If you need "create if missing, preserve if modified" behavior, an initializer/service with an explicit policy is usually a better fit than relying solely on populator saves.

Checking `existsById` then saving does not eliminate race conditions when multiple instances start concurrently. Rely on data constraints, coordination mechanisms, or an initialization strategy suited to your environment.

## 10. Transactions and mid-run failures

Suppose resource A has already been saved, then resource B fails to parse or a subsequent object violates a constraint. Do not assume all data from A was rolled back.

The repository populator coordinates save calls; each operation's transaction scope and transactional capability depend on the module and configuration. A series of `save` calls does not automatically become a single transaction spanning all files and all data stores.

Questions to determine:

| Question | Implication |
|---|---|
| Does each save run in its own transaction? | Part of the data may already be committed before a failure |
| Is there a transaction covering the entire batch? | Requires the right execution mechanism and matching manager |
| Are multiple datasources/stores involved? | Distributed transactions are not automatic |
| Are documents read upfront or interleaved with saves? | Affects failure points and already-written state |
| What happens on the next startup after partial data? | Requires a recovery/re-run policy |

Putting `@Transactional` on the `@Bean` factory method does not ensure the populate callback running later executes within that transaction. Transaction boundaries must sit on the actual execution path performing the work and pass through the appropriate Spring proxy/mechanism.

For strict atomicity or detailed per-item reporting, you can read the fixture as input data, validate upfront, and invoke an import service with a dedicated transaction boundary.

Do not swallow all exceptions and continue startup with a success message. If seed data is required for the application to function properly, errors should surface according to an intentional startup policy.

## 11. Relationships, loading order, and business logic

The populator selects a repository by domain type; it does not automatically resolve a full dependency graph across objects.

For example, a product references an existing category. Putting a category ID in JSON does not prove a converter constructed the right domain relationship or that the repository will look up that category by business key.

Verify:

- Whether dependent data is created beforehand or cascaded by mapping.
- Whether referenced IDs are scalars, nested objects, or persistence relationships.
- Whether the module shares the aggregate/cascade semantics your design assumes.
- Whether required constraints are satisfied at save time.

If the product-creation service also checks pricing rules, status, tenant, or category existence, saving directly via the repository does not automatically invoke all of that service logic.

Module callbacks, converters, entity listeners, or domain events may participate along the actual persistence path, but they should not be equated with a full invocation through a business use case.

Auditing must also be considered: startup initialization may lack a request identity. An auditor provider or system identity must be configured appropriately if the data requires that metadata. Timestamps in fixtures may interact with auditing policies; do not assume they are always preserved verbatim.

## 12. Repository population differs from migrations and large imports

| Problem | Required characteristics |
|---|---|
| Demo/test fixtures | Relatively small, understandable object set in a controlled environment |
| Reference data bootstrap | Needs stable identifiers and idempotent re-run rules |
| Data migration | Needs version management, history, and upgrade strategy |
| Large import | Needs batching/streaming, progress tracking, and proper recovery |

Repository populators are useful for initial object loading, yet they do not provide every feature of a migration engine or import pipeline.

A large JSON array may need to be held and processed however the underlying library's reader implements it; do not infer streaming or batching merely because the source is a file.

Likewise, passing many objects through a repository does not guarantee they are sent to the backend in a single batch statement. Write optimization must be designed per module if data volume demands it.

For data requiring change management across releases, use an explicit versioning strategy and update policy. Do not treat editing a fixture and restarting as proof that every environment has transitioned to the same state.

## 13. Comparing the two formats

| Aspect | JSON via Jackson | XML via Spring OXM |
|---|---|---|
| How domain type is determined in examples | Reader `_class` metadata | Unmarshaller mapping |
| Document structure | JSON objects/arrays | XML root, elements, and namespaces |
| Mapping prerequisites | Jackson configuration and Java types | OXM configuration with an implementation like JAXB |
| Multiple objects | Reader supports corresponding collection structures | Depends on the object/collection returned by unmarshaller-reader |
| Saving data | Via matching repository | Via matching repository |
| Transactions/re-runs | Requires separate policy | Requires separate policy |

Choose the format based on how data is managed and mapping needs. Switching JSON to XML does not fix a repository lacking save support or a fixture without a re-run policy.

If both formats represent the same data, compare the resulting domain objects and desired persistence state rather than merely counting lines or fields in the documents.

## 14. Diagnosing by boundary

| Symptom | Boundary to inspect |
|---|---|
| Resource not found | Classpath location, resource name, and packaging |
| JSON fails to instantiate domain object | `_class`, class name, constructors, and mapper setup |
| XML fails to unmarshal | Root element, namespace, bound classes, and OXM/JAXB runtime |
| No repository for object | Actual domain type and repository scanning |
| Save fails | Mapping, schema, constraints, ID/version, and module behavior |
| Restart creates duplicates or overwrites | Re-run policy and entity newness detection |
| Only part of the data is present | Transactions and mid-run failures |
| Audit metadata missing | Auditor source and startup lifecycle |
| Logs succeed but data is unexpected | Verify target datasource and read back by ID/content |

When verifying a load pass, simply checking that `count()` equals an expected number may not suffice: duplicate data, stale data, or records with wrong content can still yield the same total. Verify stable IDs and key properties against the seed contract.

In multi-store environments, confirm read-back goes through the exact repository/datasource that was populated. An application connecting to multiple stores does not prove every resource was routed to the intended place.

## 15. Self-check exercises

### Scenario 1: JSON has _class but no repository bean

The `Product` object is created successfully, yet loading cannot find a save path.

**Analysis:** Deserialization and persistence are separate steps. You need an appropriate repository created and discovered by the module, along with valid domain metadata.

### Scenario 2: XML has a products root but only binds Product

The development team expects every inner product element to be saved individually.

**Analysis:** Determine the exact object produced by the unmarshaller-reader. A wrapper is not automatically a domain collection handled by the populator; you can use separate resources, an appropriate reader configuration, or an explicit initializer.

### Scenario 3: Fixed IDs assumed to guarantee unchanged data on reload

A user-modified record gets overwritten by the fixture, or a subsequent save hits a version error.

**Analysis:** Stable IDs do not fully define save semantics. You need a re-run policy grounded in the module, entity state, and requirements for preserving or updating existing data.

### Scenario 4: Putting Transactional on the factory bean method

A subsequent populate pass still leaves partial data when an error occurs.

**Analysis:** A transaction around bean creation does not automatically wrap later lifecycle callbacks. The boundary must sit on the actual execution path and use the right transaction manager.

### Scenario 5: Seed calls save so all service checks are assumed to run

A business rule written only in the service layer is not enforced.

**Analysis:** A populator saves through repositories without calling business-service use cases. If seeding needs full business logic, design a corresponding import/service path.

### Scenario 6: Both JSON and XML seeds enabled with the same IDs

The application loads two sources representing the same data.

**Analysis:** Two sources still trigger two save passes. Pick one source or explicitly define coordination, ordering, and re-run policies; differing formats do not make the operation inherently unique.

Loading JSON with Jackson or XML with Spring OXM routes initialization data through the common repository abstraction. To keep post-initialization state accurate and controllable, stay explicit about how domain objects are created, which repository is selected, when loading runs, where transaction boundaries sit, and what policy governs subsequent runs.
