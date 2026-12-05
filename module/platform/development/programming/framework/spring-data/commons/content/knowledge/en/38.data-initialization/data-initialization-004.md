# Optional dependencies, resource configuration, and initialization lifecycle

## 1. Three conditions for initialization data to load properly

In the **Data Initialization** chapter of the **SPRING_DATA_COMMONS** module, repository populators read objects from resources and save them through matching repositories.

This mechanism is useful for small reference data, illustrative datasets, or fixtures in a learning environment. For it to work properly, you must determine at the same time:

1. Which dependencies provide the JSON or XML reader.
2. Where resources live and how they map to domain objects.
3. At which point in the application context lifecycle saving actually runs.

Having JSON on the classpath is not enough to load data automatically. Having populator classes in Commons is also not enough to create repositories or a database.

High-level flow:

```text
JSON/XML resource
      |
      v
ResourceReader or Unmarshaller
      |
      v
Domain object or Collection<domain object>
      |
      v
Locate repository matching object type
      |
      v
Invoke save operation via RepositoryInvoker
```

The common layer coordinates reading and saving. Entity mapping, new-object detection, transactions, cascading, and write mechanics still belong to the storage module and application configuration.

After this lesson, you will be able to select required dependencies, configure resources clearly, explain when population runs, and recognize limitations regarding re-runs, ordering, and atomicity.

## 2. What do optional dependencies mean?

### 2.1. Only pull into the application what you actually use

Commons provides abstractions and integration points, without forcing every application to pull in all JSON/XML libraries.

For instance, in the Commons 3.5 line POM, `jackson-databind` and `spring-oxm` are declared as optional. Applications using those integration paths must ensure required dependencies are present via direct declaration or another suitable dependency. See [Official Commons 3.5 POM](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/pom.xml).

| Need | Components required in the application |
| --- | --- |
| JSON populator using Jackson 2 | Commons plus Jackson 2 databind and required data modules |
| JSON populator using Jackson 3 API | Commons version with matching API plus compatible Jackson 3 |
| XML populator via Spring OXM | `spring-oxm` and a configured `Unmarshaller` |
| XML via JAXB | Platform-compatible JAXB API and runtime |
| Saving domain objects | Storage module, repositories, mapping, and backend connection |

Common coordinates:

- Jackson 2 databind: `com.fasterxml.jackson.core:jackson-databind`.
- Spring OXM: `org.springframework:spring-oxm`.
- JAXB API: `jakarta.xml.bind:jakarta.xml.bind-api`.
- A compatible JAXB runtime, such as the implementation chosen by your platform.

You do not need the XML stack if your application only uses JSON. Conversely, adding a JAXB API alone does not necessarily supply the runtime performing unmarshalling.

Keep versions aligned with your platform's BOM or dependency management. "Optional" does not mean library versions can be picked arbitrarily.

### 2.2. Distinguishing Jackson 2 and Jackson 3 by version

The main JSON examples in this lesson use **Java 17, Commons 3.5, and Jackson 2**:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.repository.init.Jackson2RepositoryPopulatorFactoryBean;
```

Starting in Commons 4.0, `JacksonRepositoryPopulatorFactoryBean` serves the Jackson 3 path:

```java
import tools.jackson.databind.ObjectMapper;
import org.springframework.data.repository.init.JacksonRepositoryPopulatorFactoryBean;
```

The new factory appeared in 4.0; the Jackson 2 factory is deprecated from that line onward to transition to the new API. See [JacksonRepositoryPopulatorFactoryBean API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/init/JacksonRepositoryPopulatorFactoryBean.html) and [source at tag 4.0.0](https://raw.githubusercontent.com/spring-projects/spring-data-commons/4.0.0/src/main/java/org/springframework/data/repository/init/JacksonRepositoryPopulatorFactoryBean.java).

The two `ObjectMapper` types above belong to different packages. Do not just rename the factory and pass a mapper from the other branch.

When applying to a different version, verify against the resolved API and dependencies; do not mix snippets from different documentation lines.

## 3. Domain and repository for the JSON example

To make the example concrete, this section picks JPA. The populator still coordinates via the repository, while the persistence annotations below belong to the JPA choice.

```java
package example.catalog;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "countries")
public class Country {

    @Id
    private String code;

    private String name;

    public Country() {
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Repository:

```java
package example.catalog;

import org.springframework.data.repository.CrudRepository;

public interface CountryRepository
        extends CrudRepository<Country, String> {
}
```

The application still needs JPA configuration, entity and repository scanning, and a schema or appropriate schema-generation mechanism. For other stores, use the identifier mapping and repositories supported by that store.

Illustrative JSON resource at `seed/countries.json` on the classpath:

```json
[
  {
    "_class": "example.catalog.Country",
    "code": "VN",
    "name": "Vietnam"
  },
  {
    "_class": "example.catalog.Country",
    "code": "JP",
    "name": "Japan"
  }
]
```

In this JSON reader path, `_class` helps determine the Java type of each object. The class name must match a class present in the application, and a matching repository must exist for that type.

This is initialization data metadata, not a requirement to add a `_class` property to the entity.

The reader does not automatically turn an arbitrary DTO into an entity. If `_class` points to a type with no corresponding repository to save it, persistence can fail.

Because the type hint determines which class gets instantiated, seed resources should be application-controlled data. This mechanism differs from designing an API accepting arbitrary JSON from clients.

## 4. Configuring the JSON populator in Commons 3.5

### 4.1. Spring-managed FactoryBean

Assume the application already has an `ObjectMapper` bean configured for the data types to be read:

```java
package example.catalog;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.data.repository.init.Jackson2RepositoryPopulatorFactoryBean;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

@Configuration
@Profile("demo")
public class ReferenceDataConfiguration {

    @Bean
    Jackson2RepositoryPopulatorFactoryBean referenceDataPopulator(
            ObjectMapper applicationMapper) {

        ObjectMapper seedMapper = applicationMapper.copy();
        seedMapper.addMixIn(Country.class, SeedTypeHint.class);
        seedMapper.enable(
                DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

        Resource[] resources = {
                new ClassPathResource("seed/countries.json")
        };

        for (Resource resource : resources) {
            if (!resource.exists() || !resource.isReadable()) {
                throw new IllegalStateException(
                        "Cannot read initialization resource: "
                                + resource.getDescription());
            }
        }

        Jackson2RepositoryPopulatorFactoryBean factory =
                new Jackson2RepositoryPopulatorFactoryBean();

        factory.setMapper(seedMapper);
        factory.setResources(resources);
        return factory;
    }

    @JsonIgnoreProperties("_class")
    private abstract static class SeedTypeHint {
    }
}
```

Four application decisions are visible in this example:

1. Register configuration only when the `demo` profile is active.
2. Use a mapper copy to preserve needed data-type support without mutating the shared mapper.
3. Ignore `_class` metadata specifically when mapping `Country`, while rejecting other JSON fields not in the model.
4. Verify expected resources exist and are readable.

The profile controls configuration registration. It does not replace dependencies required to compile or load that configuration.

### 4.2. Why pay attention to custom mappers?

In Commons 3.5's Jackson 2 reader, the default mapper is created separately with `FAIL_ON_UNKNOWN_PROPERTIES` disabled. The reader reads the type hint and uses the mapper to map the node into the resolved type. See [Jackson2ResourceReader](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/init/Jackson2ResourceReader.java).

When supplying a custom mapper, the application is responsible for the unknown-field policy and registered modules. If the mapper enables unknown-field checks without handling `_class`, this metadata can cause deserialization to fail.

The mixin in the example keeps the domain free of properties solely for seed metadata. It also catches typos like `nmae` instead of silently dropping that field.

For domains with `Instant`, `LocalDate`, `Optional`, or custom types, verify the seed mapper has the needed modules, formats, and converters. Do not assume a populator-created mapper matches the web application's mapper.

### 4.3. Creating the bean does not mean data is already saved

The bean method returns `Jackson2RepositoryPopulatorFactoryBean`. Spring manages the factory's callbacks and listeners; the factory's product is `ResourceReaderRepositoryPopulator`.

Do not instantiate the factory with `new` in random code, call `getObject()` before the lifecycle finishes, and expect it to automatically receive context events.

In Spring bean lookup, the plain bean name points to the factory's product; the `&` prefix accesses the factory itself. Distinguishing these avoids confusing factory configuration with directly invoking population.

## 5. Resources: location, count, and ordering

### 5.1. Choosing the right abstraction

| Configuration style | Meaning |
| --- | --- |
| `new ClassPathResource("seed/countries.json")` | A single resource by classpath path |
| `resourceLoader.getResource("classpath:seed/countries.json")` | Resolve a location via `ResourceLoader` |
| Location with `file:` prefix | Filesystem resource depending on deployment environment |
| Pattern `classpath*:seed/reference/*.json` | Find multiple resources via `ResourcePatternResolver` |

The `ClassPathResource` constructor takes a classpath path; do not add a `classpath:` prefix to that constructor's string.

Classpath resources may reside inside a JAR. Therefore, do not replace stream reading with `getFile()` assuming every resource is a standalone physical file. Spring documents these capabilities in [Resources documentation](https://docs.spring.io/spring-framework/reference/core/resources.html).

### 5.2. Empty patterns and duplicate resources

When using a resolver to fetch multiple files, decide clearly what happens if the pattern matches no files.

For example, replacing the resource-array creation in the bean method, with `context` as an injected `ApplicationContext`:

```java
Resource[] resources =
        context.getResources("classpath*:seed/reference/*.json");

if (resources.length == 0) {
    throw new IllegalStateException(
            "Reference data resources not found");
}

java.util.Arrays.sort(
        resources,
        java.util.Comparator.comparing(Resource::getDescription));

factory.setResources(resources);
```

This snippet belongs in a method handling `IOException`, where `factory` already has its mapper configured.

An empty resource array does not always cause an error in the populator by itself. If data is mandatory, the application must check that requirement.

`classpath*:` can discover multiple resources with the same name from different classpath entries. Thus, also decide whether duplicate resource sources are allowed.

### 5.3. Technical order does not substitute for data relationships

The populator reads resources in the configured collection order. Sorting by description makes ordering clearer, but does not prove that order satisfies business dependencies.

If a cities table requires countries to exist first, design resource ordering or the seed flow around that relationship. For data with complex dependencies, an explicit initialization service can be better than relying on glob results.

Each factory uses a single chosen reader path. Do not mix JSON and XML in the same list expecting it to infer the reader from file extensions.

Resources are configured before the factory builds its product. This is not a file-watching mechanism; editing a resource after the application has initialized does not automatically trigger another population pass.

## 6. The XML option via Spring OXM

### 6.1. Choosing an appropriate Unmarshaller

`UnmarshallerRepositoryPopulatorFactoryBean` uses the `org.springframework.oxm.Unmarshaller` abstraction. The factory requires a provided unmarshaller; adding XML resources alone is not enough.

If choosing JAXB for the example, domain `Country` needs corresponding JAXB mappings. For the XML practice variant, you can add to `Country`:

```java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlRootElement;

@XmlRootElement(name = "country")
@XmlAccessorType(XmlAccessType.FIELD)
```

These annotations sit alongside persistence annotations on the declared class. They are an addition for the XML option, not a required dependency for the JSON option.

Illustrative `seed/country.xml` resource for one object:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<country>
    <code>VN</code>
    <name>Vietnam</name>
</country>
```

### 6.2. Configuring the XML factory

```java
package example.catalog;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.data.repository.init.UnmarshallerRepositoryPopulatorFactoryBean;
import org.springframework.oxm.Unmarshaller;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
@Profile("xml-demo")
public class XmlReferenceDataConfiguration {

    @Bean
    Jaxb2Marshaller seedUnmarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setClassesToBeBound(Country.class);
        return marshaller;
    }

    @Bean
    UnmarshallerRepositoryPopulatorFactoryBean xmlReferenceDataPopulator(
            @Qualifier("seedUnmarshaller") Unmarshaller unmarshaller) {

        UnmarshallerRepositoryPopulatorFactoryBean factory =
                new UnmarshallerRepositoryPopulatorFactoryBean();

        factory.setUnmarshaller(unmarshaller);
        factory.setResources(new Resource[] {
                new ClassPathResource("seed/country.xml")
        });

        return factory;
    }
}
```

`Jaxb2Marshaller` implements both marshaller and unmarshaller abstractions. A compatible JAXB API/runtime is required; Spring OXM does not supply every XML implementation itself. See [Spring OXM documentation](https://docs.spring.io/spring-framework/reference/data-access/oxm.html).

In the XML factory, a missing unmarshaller is caught during bean initialization. This check is shown in [UnmarshallerRepositoryPopulatorFactoryBean](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/init/UnmarshallerRepositoryPopulatorFactoryBean.java).

### 6.3. Pay attention to object shape after unmarshalling

The populator saves the object returned by the reader, or each element if the result is a collection. It does not automatically understand every application-defined XML wrapper.

For example, if the unmarshaller returns a `Countries` object containing a `List<Country>` field, do not assume the populator will extract that field and save each country. Ensure the result shape matches or add a reading/conversion step per your design.

XML mapping, schema validation, and business validation are also separate concerns. Having an `Unmarshaller` does not prove all XML content has been checked against an XSD.

The JSON and XML configurations in this lesson are illustrative alternatives. Enabling both simultaneously with the same data can cause both to save; actively avoid unintended duplicate loading.

## 7. Initialization lifecycle: when does writing actually occur?

### 7.1. Two distinct phases

In the Commons 3.5 factory mechanism, we can distinguish:

| Phase | What happens |
| --- | --- |
| Creating and configuring the factory bean | Receives mapper/unmarshaller, resources, and application context |
| Initializing the factory product | Creates `ResourceReaderRepositoryPopulator` with reader and resources |
| Receiving `ContextRefreshedEvent` for that context | Looks up repositories and invokes `populate(...)` |
| Successfully reading and saving resources | May publish `RepositoriesPopulatedEvent` via configured publisher |

The factory checks the event's application context before populating. Do not treat an event from an arbitrary context as a request to populate this factory. See [AbstractRepositoryPopulatorFactoryBean](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/init/AbstractRepositoryPopulatorFactoryBean.java).

### 7.2. Typical sequence with synchronous events

```text
Start ApplicationContext refresh
        |
        v
Register and instantiate required beans
        |
        v
Factory receives resources and reader
        |
        v
Create ResourceReaderRepositoryPopulator
        |
        v
ContextRefreshedEvent
        |
        v
Factory handles event for the matching context
        |
        v
Read resource -> instantiate domain object -> invoke repository save
        |
        v
RepositoriesPopulatedEvent for that population pass
        |
        v
Complete refresh path
        |
        v
In Spring Boot: ApplicationRunner / CommandLineRunner
        |
        v
ApplicationReadyEvent
```

The diagram shows the typical synchronous event path. If the application swaps the event multicaster for an asynchronous mechanism, re-verify assumptions about data readiness before other consumers run.

In Boot, runners are invoked after the context has refreshed; `ApplicationReadyEvent` follows the runners. Application sequencing is described in [SpringApplication documentation](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html).

### 7.3. Places that can read too early

A bean using `@PostConstruct` to check for country `VN` may execute before the populator receives the refresh event. Therefore, depending on a repository bean does not mean depending on seeding having completed.

Similarly, a singleton initialization callback running before the refresh event is published is not a signal that seed data already exists.

If a consumer needs data after population, pick an appropriate phase:

- A step executing after refresh in a synchronous design.
- A coordination mechanism tied to the required population pass.
- An initialization service with an explicit workflow and completion state.

Do not assume putting `@Order` on an arbitrary bean automatically resolves every before/after relationship among bean creation, event listeners, and migrations.

### 7.4. What does RepositoriesPopulatedEvent indicate?

This event indicates that one populate call reached completion in its execution flow. It does not automatically guarantee:

- Every other populator in the application has also finished.
- Required record counts match business expectations.
- An outer transaction has committed.
- The entire application is ready to serve every request.

If multiple factories exist, identify which event corresponds to which consumer. A generic listener should not treat the first event as a signal that all data sources have been loaded.

In the described implementation, the publisher is supplied to the factory from the context. If instantiating a populator manually outside that mechanism, configuring the publisher and calling populate are the caller's responsibility.

## 8. Coordinating with schemas, migrations, and consumers

### 8.1. Having a repository is not enough for the backend to be ready

Before saving data, persistence prerequisites must be satisfied:

- Backend connection works.
- Required schemas, collections, or structures exist as the store requires.
- Mandatory migrations have completed.
- Mappings and repository metadata are valid.
- The application account has appropriate write permissions.

A repository populator does not replace a full schema migration system. For SQL, the order in which Flyway, Liquibase, or schema initialization runs depends on platform configuration.

If a custom runner only creates tables after refresh, a populator running on refresh may access tables too early. Design real dependencies or lifecycle phases rather than merely renaming beans.

### 8.2. A runner can verify the outcome

In a Boot application using synchronous events, a post-refresh verification step can be used:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Profile;

@Bean
@Profile("demo")
ApplicationRunner verifyReferenceData(CountryRepository repository) {
    return args -> {
        if (!repository.existsById("VN")) {
            throw new IllegalStateException(
                    "Missing country VN after initialization");
        }
    };
}
```

This bean method sits in application configuration. It verifies the result; it does not call populate again.

If choosing a runner to coordinate seeding yourself instead of a refresh-listening factory, keep a single execution path for that dataset. Registering an automatic factory and also calling populate in a runner can cause double saves.

### 8.3. Do not mix every task into seeding

We can distinguish:

| Need | Commonly suitable mechanism |
| --- | --- |
| Small profile-scoped demo data | Repository populator |
| Loading simple reference data via repository | Populator, accompanied by an explicit re-run policy |
| Versioned schema changes | Appropriate migration tool |
| Initialization with multi-step business logic and transactions | Explicit service/seed flow |
| High-volume imports needing checkpoints and retries | Dedicated import or batch process |

No option is inferred solely from JSON or XML format. Decisions depend on lifecycle, volume, data relationships, and re-run requirements.

## 9. Atomicity, re-runs, and multiple instances

### 9.1. The populator does not wrap the whole dataset in one transaction

The `ResourceReaderRepositoryPopulator` implementation reads each resource and calls `invokeSave` per object. Inside this class, there is no single transaction spanning all resources and all repositories. See [ResourceReaderRepositoryPopulator source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/init/ResourceReaderRepositoryPopulator.java).

Actual transaction scope depends on the caller, repository, and store. Thus, when a later item fails to save, earlier items may already be committed.

Do not assume adding `@Transactional` to the factory-creating bean method covers later writes triggered on refresh event. Those are two different execution times.

If all-or-nothing is required, design a transaction boundary suited to the store and the actual call path performing writes.

### 9.2. Distinguishing read errors from save errors

In the example's JSON reader, an array resource is read and mapped into a list before the populator iterates to save each element.

Therefore, if deserializing that resource fails, the populator may not have saved any items from that resource yet. However, earlier resources may have already been processed.

Another example: every object deserializes, yet the second object violates a constraint on save. Then data state depends on transactions, and the first object already being written is a possibility to consider.

"Application startup failed" does not automatically mean "the backend remained untouched."

### 9.3. Fixed IDs aid identification, not guaranteed idempotency

The sample JSON uses keys `VN` and `JP` for stable identification. This helps on re-runs, but does not by itself dictate save behavior:

- The store may update an existing record.
- New-entity detection may take a different persist branch.
- Constraints or versions may cause errors.
- Seed values may overwrite user-modified data.

The populator does not automatically call `existsById` to insert only when missing. Nor does it maintain a versioned history of executed seeds.

Pick a clear policy: run only on an empty store, insert missing records only, synchronize reference data, or apply versioned seeds.

### 9.4. Singleton does not mean system-wide run-once

A factory typically produces a singleton bean in the context. That is not a "already seeded" flag stored in the backend.

Starting a new context can reload the data. Multiple application instances can run seeds concurrently with the same data. Checking context state in a listener also does not create a distributed lock.

If multiple instances share common reference data, use a coordination mechanism or idempotent write operations. Even a standalone "check absent then insert" pattern must account for races and backend constraints.

## 10. Validation, auditing, and per-store capabilities

Deserializing an object only proves the reader mapped the data. It does not prove every validation or rule in application services/controllers ran.

Seed operations going straight through repositories can bypass business flows located in services. Modules or persistence providers may have their own callbacks and checks on save; verify exactly which layer enforces the rules you rely on.

For auditing, startup initialization typically has no current HTTP request or user. If an auditor is required, the application needs a system-auditor policy or suitable mechanism for this phase.

Also verify:

- Whether pre-assigned IDs match the identifier strategy.
- Whether nested relationships cascade as the module actually supports.
- Which format date/time fields are parsed with.
- How versions and optimistic locking behave when seeds re-run.
- When a domain has multiple repositories/modules, whether metadata selects the intended repository.

Commons provides shared coordination. It does not give every store identical cascading, transaction, or upsert semantics.

For large datasets, saving object by object through this loop is not equivalent to a self-optimizing bulk loader. The JSON reader also constructs a tree and object list in memory for the resource. Choose a suitable import process if data size exceeds the small-seed target of this design.

## 11. Practicing lifecycle and error observation

A useful checklist of observations:

| Scenario | What to verify |
| --- | --- |
| Demo profile on, valid resource | Context starts and repository reads back VN, JP |
| Demo profile off | No writes from the demo configuration |
| Missing resource | Fails cleanly at the designed check/read step |
| Malformed JSON | Reader error; identify which prior resources were processed |
| Missing or wrong `_class` | Type resolution error before repository selection |
| Mapper missing date/time module | Deserialization error on that type, not mistaken for repository error |
| Type hint pointing to type without repository | Reading the object is insufficient to save successfully |
| XML missing unmarshaller/runtime | Distinguish bean configuration error from XML parse error |
| Write of one item rejected by constraint | Check actual state of earlier items/resources |
| Restart against the same backend | Verify behavior matches re-run policy |
| Two factories loading the same data | Observe save count and update impact |
| Resource edited after startup | No automatic reload unless the application adds one |

Observe resource-reading logs, event timing, repository calls, and resulting data. A completion event does not replace checking mandatory business keys.

In integration tests, seeding during application context startup may occur before individual test method transactions. Do not assume `@Transactional` on a test method rolls back data seeded at startup.

Cached test contexts also do not mean seeding re-runs before every test method. Use an isolated database or data namespace with a reset policy suited to your test goals.

## 12. Common issues and reasoning

| Symptom | Cause to check | Resolution approach |
| --- | --- | --- |
| Missing Jackson/OXM class | Integration branch used without optional dependency | Add the right dependency for your platform |
| Passing mapper of wrong type | Mixing Jackson 2 and Jackson 3 | Align factory, mapper package, and Commons version |
| JSON file present but no data | Populator not registered, profile off, or resource not selected | Check beans, active profiles, and resource list |
| Empty pattern yet startup succeeds | Empty resource array not rejected by application | Validate mandatory data conditions |
| Works in IDE but fails in JAR | Assuming classpath resource is a physical file or resource not packaged | Use Resource/stream and inspect artifact |
| Mapper reports unknown `_class` field | Custom mapper checks unknown fields without handling type hint | Add matching mapping/mixin for seeding |
| Date/time data fails to read | Seed mapper differs from app mapper or lacks module | Configure reader with a capable mapper |
| PostConstruct consumer sees no data | Consumer runs before refresh-event population | Choose a post-data phase or coordinate explicitly |
| Seed runs before custom schema creation | Initialization phases lack proper dependency ordering | Design order around real dependencies/lifecycle |
| Startup fails yet records remain | No shared transaction spanning the entire seed | Inspect partial state and write boundaries |
| Restart overwrites or duplicates | No re-run policy | Design IDs, constraints, and seed behavior properly |
| Completion event arrives yet data incomplete | Multiple populators or empty resources, missing business check | Track exact sources and assert required outcomes |

Before enabling an initialization configuration, establish the reader and dependencies, resource list, target repositories, write timing, transaction boundaries, and re-run policy. These decisions ensure repository populators operate reliably within the application lifecycle and match your chosen data store's capabilities.
