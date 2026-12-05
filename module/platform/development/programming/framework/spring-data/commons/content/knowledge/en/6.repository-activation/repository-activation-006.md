# XML Namespaces When Maintaining Legacy Configurations

In a long-lived Spring system, repositories may be activated via XML instead of `@Enable...Repositories` annotations. When maintaining them, you must read the namespace, scan scope, bean references, and how XML resources are loaded into the application context accurately.

XML is a configuration declaration format. It still has to connect repositories to the appropriate store module, mappings, and data infrastructure. Spring Data Commons provides the shared infrastructure; elements such as `jpa:repositories` or `mongo:repositories` are handled by their respective integration modules.

This lesson belongs to the **Repository Activation** chapter and focuses on maintaining XML configurations that are explainable and verifiable, while preparing for situations where XML and Java configuration coexist.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read the relationship between prefix, namespace URI, and XSD in a Spring XML file.
- Explain how a store's repository element creates beans from interfaces.
- Verify whether XML resources are actually loaded and whether referenced beans are visible to each other.
- Configure repository scope alongside the appropriate entity manager factory, transaction manager, or MongoTemplate.
- Diagnose namespace, schema, missing-bean, and duplicate-scan errors.
- Migrate a group of repositories to Java configuration while keeping configuration ownership clear.

## 2. How Do XML Namespaces Participate in Repository Activation?

A general processing flow:

```text
Application context loads XML resource
    -> XML parser reads namespace and schema
    -> Spring locates the module's namespace handler
    -> repositories element is processed
    -> package scope and repository candidates are identified
    -> corresponding bean definitions/factories are registered
    -> wired to data infrastructure
    -> repository proxy is created
```

An XML file sitting in the resources directory does not mean every way of starting the application will automatically load it. Nor does declaring a namespace activate repositories on its own: the corresponding configuration element must be processed within the context.

As with annotations, repository registration and actual connection usage can occur at different times depending on initialization mode. A context successfully loading XML does not prove every query, projection, or write operation works.

## 3. Distinguishing Prefix, Namespace URI, and Schema Location

Consider the header of a JPA configuration resource:

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:jpa="http://www.springframework.org/schema/data/jpa"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           https://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/data/jpa
           https://www.springframework.org/schema/data/jpa/spring-jpa.xsd">

    <jpa:repositories base-package="example.customer.jpa" />

</beans>
```

The three parts play distinct roles:

| Component | Example | Role |
| --- | --- | --- |
| Prefix | `jpa` | Shorthand name used inside the XML document |
| Namespace URI | `http://www.springframework.org/schema/data/jpa` | Identifier of the vocabulary an element belongs to |
| Schema location | Address ending in `spring-jpa.xsd` | Points to the schema used to describe and validate structure |

The prefix is chosen by the document. You can rename `jpa` to another prefix if changed consistently; the handler is still resolved by namespace URI.

In `xsi:schemaLocation`, entries are written in pairs:

```text
first namespace URI     first schema location
second namespace URI    second schema location
```

Do not pair a JPA URI with a MongoDB XSD. Nor should you arbitrarily change a namespace URI from `http` to `https` just because the XSD location uses `https`. The namespace is an identifier that must match the mapping supported by the module.

### 3.1. Declaring a Schema Does Not Download Java Dependencies

Writing the JPA namespace in XML does not put `spring-data-jpa` on the classpath. The project must still declare the module and compatible libraries via the build tool.

An XSD describing an element or attribute does not add the Java implementation for that feature. Changing a schema URL to another version does not substitute for upgrading dependencies.

### 3.2. Schemas Can Be Resolved from the Classpath

Spring JARs use resources such as `META-INF/spring.handlers` and `META-INF/spring.schemas` to map namespace handlers and corresponding schemas.

With proper mappings, Spring can use schemas packaged inside dependencies rather than having to download XSDs from the Internet on every startup. IDEs may have their own resolution or caching mechanisms, so the absence of red squiggles in the IDE does not prove runtime has the required namespace handler.

When running a system in a network-restricted environment, verify that the JAR set and packaging preserve these resources properly. Being able to open an XSD URL in a browser also does not fix a missing runtime namespace handler module.

## 4. Activating JPA Repositories via XML

Suppose the application has:

- `CustomerEntity` mapped for JPA.
- `CustomerRepository` in package `example.customer.jpa`.
- Bean `customerEntityManagerFactory` managing the corresponding entity.
- Bean `customerTransactionManager` matching that factory.

Illustrative repository:

```java
package example.customer.jpa;

import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<CustomerEntity, Long> {

    Optional<CustomerEntity> findByEmail(String email);
}
```

Activation XML resource:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:jpa="http://www.springframework.org/schema/data/jpa"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           https://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/data/jpa
           https://www.springframework.org/schema/data/jpa/spring-jpa.xsd">

    <jpa:repositories
            base-package="example.customer.jpa"
            entity-manager-factory-ref="customerEntityManagerFactory"
            transaction-manager-ref="customerTransactionManager" />

</beans>
```

This XML snippet is structurally complete as a document, yet depends on the infrastructure beans named above. Those beans must be declared in the same context, imported, or visible through an appropriate context relationship.

### 4.1. `base-package` Defines Where to Search for Interfaces

`base-package` bounds the repository scan scope. Choose a package with clear boundaries instead of scanning the entire application when only one repository group is needed.

This is a package string, not a bean ID and not an XML file path. When refactoring Java packages, re-check XML values because string references may not be updated like Java type references.

The repository scan scope does not automatically define all entities managed by the entity manager factory. The two concerns are related but distinct.

### 4.2. The `*-ref` Attributes Are Bean References

`entity-manager-factory-ref` must point to the appropriate entity manager factory bean, not a datasource name. `transaction-manager-ref` must point to the transaction manager configured for the repository to use.

The XML resource does not have to live in the same file as every bean it references, but those beans must be visible when the context creates them.

In an application with only a single set of infrastructure using the module's default names, specifying every reference explicitly may not be needed. When maintaining multiple data sources or custom names, explicit declarations reduce guesswork.

## 5. Reading JPA Infrastructure Separately from Repositories

Part of the infrastructure configuration can be organized as follows, assuming the datasource is already provided by environment configuration:

```xml
<bean id="customerEntityManagerFactory"
      class="org.springframework.orm.jpa.LocalContainerEntityManagerFactoryBean">
    <property name="dataSource" ref="customerDataSource" />
    <property name="packagesToScan" value="example.customer.jpa" />
    <property name="jpaVendorAdapter">
        <bean class="org.springframework.orm.jpa.vendor.HibernateJpaVendorAdapter" />
    </property>
</bean>

<bean id="customerTransactionManager"
      class="org.springframework.orm.jpa.JpaTransactionManager">
    <property name="entityManagerFactory"
              ref="customerEntityManagerFactory" />
</bean>
```

This is a fragment placed inside an appropriate `beans` document. It illustrates bean relationships, assuming the Hibernate provider and a compatible JPA stack have been selected. It does not define `customerDataSource`, drivers, migrations, or all provider properties of the application.

Distinguish the three names and roles:

```text
customerDataSource
    -> provides relational database access

customerEntityManagerFactory
    -> creates JPA entity management infrastructure from datasource and mappings

customerTransactionManager
    -> coordinates corresponding JPA transactions
```

`LocalContainerEntityManagerFactoryBean` is a Spring `FactoryBean`; a regular reference to its bean ID supplies the JPA factory object it produces. Do not arbitrarily add a prefix character referencing the `FactoryBean` itself when configuring repositories.

If an unmanaged entity is reported, check `packagesToScan`, entity metadata, and the factory actually bound to the repository. Expanding `jpa:repositories` scope does not substitute for fixing the factory's managed types.

### 5.1. Transactions on Services Are a Separate Configuration Piece

A system with services using transaction annotations may need corresponding configuration, such as:

```xml
<tx:annotation-driven
        transaction-manager="customerTransactionManager" />
```

This fragment requires declaring the `tx` namespace and its schema in the document:

```text
xmlns:tx="http://www.springframework.org/schema/tx"

schemaLocation pair:
http://www.springframework.org/schema/tx
https://www.springframework.org/schema/tx/spring-tx.xsd
```

Enabling transaction annotation processing on services is different from enabling repository scanning. Services must also be registered as beans, and calls must pass through the appropriate transaction mechanism.

Do not assume every resource in the same context automatically shares one transaction. When multiple transaction managers exist, clearly specify boundaries and participating resources per design.

## 6. MongoDB Namespace Pattern

For MongoDB, use the MongoDB module's namespace—do not use the JPA element for document repositories.

Assuming `CustomerDocument`, `MongoCustomerRepository`, and an appropriate `customerMongoTemplate` bean exist:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:mongo="http://www.springframework.org/schema/data/mongo"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           https://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/data/mongo
           https://www.springframework.org/schema/data/mongo/spring-mongo.xsd">

    <mongo:repositories
            base-package="example.customer.mongo"
            mongo-template-ref="customerMongoTemplate" />

</beans>
```

`mongo-template-ref` points to the appropriate MongoDB operations infrastructure, not merely a connection client name. The template must be configured with the client/database and mappings required by that repository group.

Example repository:

```java
package example.customer.mongo;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoCustomerRepository
        extends MongoRepository<CustomerDocument, String> {
}
```

The example assumes `CustomerDocument` has appropriate MongoDB metadata with a `String` ID. It does not require documents to share the same ID type or object lifecycle as JPA entities.

### 6.1. Preserve Semantics Instead of Copying Syntax Across Stores

Both elements mean “enable repositories,” yet their infrastructure references differ:

| JPA | MongoDB |
| --- | --- |
| `jpa:repositories` | `mongo:repositories` |
| `entity-manager-factory-ref` | `mongo-template-ref` |
| Entity manager factory and JPA mappings | Template with document mappings |
| JPA transaction manager when applicable | MongoDB transaction mechanism when configured and supported by environment |

Do not copy JPA attributes onto the MongoDB element. Likewise, do not assume every newer annotation feature has a corresponding XML element in every module and version.

When reactive repositories or additional capabilities are needed, verify whether the module in use supports corresponding XML configuration. Do not guess element names by lowercasing annotation names.

## 7. The XML File Must Be Loaded into the Right Application Context

### 7.1. Loading Directly in a Plain Spring Application

One way to initialize the context is:

```java
import org.springframework.context.support.ClassPathXmlApplicationContext;

public class LegacyApplication {
    public static void main(String[] args) {
        try (ClassPathXmlApplicationContext context =
                     new ClassPathXmlApplicationContext(
                             "legacy/customer-repositories.xml")) {
            // Retrieve beans or start application components here.
        }
    }
}
```

The loaded resource must supply or import the required dependencies. Resource names in this lesson are layout examples; they do not represent files already present in a specific project.

One resource can import the infrastructure part:

```xml
<import resource="classpath:/legacy/customer-infrastructure.xml" />
```

Splitting files makes responsibilities clearer, but does not relax the requirement that beans be properly loaded and referenced. Circular imports or overlapping import branches should be investigated rather than randomly adding another copy of the configuration.

### 7.2. Loading from Java Configuration

You can keep XML and bring it into a Java-configured context:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ImportResource;

@Configuration
@ImportResource("classpath:/legacy/customer-repositories.xml")
public class LegacyRepositoriesImport {
}
```

The `LegacyRepositoriesImport` class must also be known to the context via scanning, import, or explicit registration. An annotation on a class that is never loaded has no effect.

In a Boot application, this approach allows retaining part of legacy configuration while the rest uses auto-configuration or Java configuration. Check the module's auto-configuration conditions and avoid having multiple mechanisms unintentionally register the same repository group.

### 7.3. Legacy Web Systems May Have Parent and Child Contexts

Some traditional Spring MVC applications have a root context and a servlet-specific child context. Beans in the child context can see matching beans in the parent context; visibility in the reverse direction is not enabled by default.

If a repository is placed in the child context while a service in the root context needs to inject it, the application may fail to find the bean under that layout.

If the same repository resource is loaded in both parent and child, it can produce two sets of beans or shadowing behavior that complicates diagnosis. Determine where data configuration ownership belongs before changing scan scopes.

## 8. Component Scan, Mapping, and Repository Scan Are Three Separate Questions

An XML file may contain both `context:component-scan` and `jpa:repositories`, yet they do not replace one another.

| Mechanism | Question resolved |
| --- | --- |
| Component scan | Which components, services, or configuration classes need registration? |
| Repository scan | Which interfaces need a module repository factory to create implementations/proxies? |
| Store mapping | Which persistence types are managed and how are they represented? |

Adding `@Repository` on an interface does not make the component scanner generate implementations the way a module's repository factory does.

Conversely, a repository that was found may still fail to be created due to a missing factory, template, or mapping. Pinpoint the exact step where the error occurs instead of widening all types of scans simultaneously.

Generic base interfaces used for inheritance must be classified properly, usually with `@NoRepositoryBean`. XML does not eliminate this requirement merely because its activation mechanism differs from annotations.

## 9. Multiple Repository Groups and Multiple Data Sources

When maintaining XML with multiple datasources, make each group's relationships explicit. JPA example:

```xml
<jpa:repositories
        base-package="example.sales.repository"
        entity-manager-factory-ref="salesEntityManagerFactory"
        transaction-manager-ref="salesTransactionManager" />

<jpa:repositories
        base-package="example.audit.repository"
        entity-manager-factory-ref="auditEntityManagerFactory"
        transaction-manager-ref="auditTransactionManager" />
```

Both groups need their corresponding infrastructure beans and managed types. Do not overlap their package scans unless design truly requires it and the module supports that classification.

With MongoDB:

```xml
<mongo:repositories
        base-package="example.catalog.mongo"
        mongo-template-ref="catalogMongoTemplate" />

<mongo:repositories
        base-package="example.archive.mongo"
        mongo-template-ref="archiveMongoTemplate" />
```

Fragments must be placed inside documents with the matching namespaces. If both JPA and MongoDB appear together, declare both namespaces along with their corresponding schema pairs.

Crucially, packages, target beans, and mappings must stay aligned. Having two templates is insufficient if both repository groups accidentally point to the same template.

### 9.1. Bean Names and Aliases Must Be Read Carefully

A legacy system may use aliases to preserve bean name compatibility after configuration changes. Trace aliases back to the real bean rather than inferring roles solely from a name in one file.

Changing a referenced bean name can cause a repository to use a different data source even when interfaces and queries remain unchanged. This is a behavioral change that should be verified with distinguishable data or connections.

`@Qualifier` at the service layer only picks which bean to inject; it cannot fix a repository already created with the wrong factory or template.

## 10. Managing Schemas and Dependencies When Upgrading Legacy Systems

XML has two compatibility layers to inspect:

1. Syntax and attributes supported by the schema/module.
2. Java classes, provider APIs, drivers, and behaviors created by the configuration.

An XML file that parses successfully does not prove that referenced constructors, properties, or APIs still match newer dependencies.

### 10.1. Do Not Use XSD Version Numbers in Place of Dependency Versions

The examples in this lesson use versionless schema locations. When applying them, verify that those locations are supported and resolved properly by the dependency set in use.

If a legacy document pins a versioned XSD, check the reason, mappings, and upgrade requirements before replacing it. Changing a schema URL alone does not upgrade Spring Data or restore a changed Java API.

### 10.2. XML Namespaces Do Not Dictate Java Entity Namespaces

A file continuing to use the Spring Data JPA XML namespace does not mean Java entities can freely mix `javax.persistence` and `jakarta.persistence` APIs.

When crossing a platform upgrade that changes persistence namespaces, align entities, providers, Spring Framework, and modules to a compatible set. XSDs do not rewrite Java type names in bytecode.

### 10.3. Verify Legacy Elements Against the Exact Module

Some client, converter, index, auditing, or repository attribute configurations may change across release lines. Do not apply blanket assumptions like “legacy XML always works as-is” or “all XML must be deleted” across the entire system.

Evaluate each configuration against the capabilities of the module in use. If a feature no longer has an appropriate XML configuration mechanism, you can migrate just that portion to Java configuration while retaining the rest.

## 11. Avoiding Duplicate Activation When XML and Annotations Coexist

A common situation:

```text
XML:
    jpa:repositories scans example.customer.jpa

Java:
    @EnableJpaRepositories also scans example.customer.jpa
```

Depending on registration methods and framework conditions, this can produce bean name conflicts, multiple beans, or unexpected behavior. With Boot, auto-configuration conditions also participate in the decision, so inspect which configurations actually take effect.

Do not default to enabling bean overriding as a proper solution. If the last bean overrides the earlier one, the system may start yet no longer use the intended factory or template.

A configuration ownership table clarifies maintenance:

| Repository group | Registration mechanism | Scope | Target infrastructure |
| --- | --- | --- | --- |
| Customer JPA | XML | `example.customer.jpa` | Customer factory and transaction manager |
| Catalog MongoDB | Java configuration | `example.catalog.mongo` | Catalog template |

Each group needs a clear owning configuration source. The entire system does not have to use a single style, but you must avoid having multiple places unintentionally register the same group.

## 12. Migrating Incrementally to Java Configuration

When migrating, map the semantics of the XML to the new configuration rather than simply deleting the old file and adding an annotation.

Corresponding JPA examples:

| XML | Java configuration |
| --- | --- |
| `jpa:repositories` | `@EnableJpaRepositories` |
| `base-package` | `basePackages` or equivalent boundary via `basePackageClasses` |
| `entity-manager-factory-ref` | `entityManagerFactoryRef` |
| `transaction-manager-ref` | `transactionManagerRef` |

Corresponding MongoDB examples:

| XML | Java configuration |
| --- | --- |
| `mongo:repositories` | `@EnableMongoRepositories` |
| `base-package` | `basePackages` or equivalent boundary |
| `mongo-template-ref` | `mongoTemplateRef` |

A practical migration procedure:

1. Record the packages, filters, referenced beans, and options currently in effect.
2. Identify from which paths and in which contexts the XML resource is loaded.
3. Create the new configuration for one exact repository group with identical semantics.
4. Transfer registration ownership of that group to the new configuration, avoiding simultaneous ownership of the same scope by two mechanisms.
5. Keep or migrate infrastructure beans as separate decisions, without accidentally dropping mappings or transactions.
6. Re-verify data sources, queries, and related business flows.

Moving the repository portion to annotations does not force migrating every datasource, transaction manager, and service in one pass. Dividing along testable boundaries reduces simultaneous changes.

## 13. Diagnosing Common Errors

| Symptom | Cause categories to inspect |
| --- | --- |
| `NamespaceHandler` not found | Wrong namespace URI, missing module, or namespace mapping resources not packaged properly |
| XML rejects an element/attribute | Mismatched schema, attribute not belonging to the module, or unsupported by version |
| No repository bean | XML not loaded, wrong package, interface not a candidate, or excluded |
| Missing referenced factory/template bean | Wrong bean ID, missing import, or bean not visible across context hierarchy |
| Entity is not managed | Factory mapping does not include the right entity type |
| Bean name already registered | Overlapping scan scopes, repeated config import, or another activation source participating |
| Bean exists, but reads wrong data | Wrong factory/template reference or alias pointing to wrong source |
| Query creation fails | Invalid property name, operator, return type, or declared query |
| Infrastructure initialization fails after upgrade | Constructor, property, provider, or driver no longer matches dependency set |

### 13.1. Separate Parse Errors from Bean Creation Errors

A `SAXParseException` usually directs investigation toward XML structure or schemas. Bean creation errors after parsing may involve the classpath, bean references, or resource configuration.

If XML already parses yet `customerEntityManagerFactory` is missing, reloading the XSD will generally not fix the cause. If the parser does not understand `jpa:repositories`, renaming the datasource will not fix the right layer either.

### 13.2. Read the Full Cause Chain

A message stating a service could not be injected can stem from repository creation failure; the repository in turn may have failed due to mapping or queries. Follow down to the meaningful root cause rather than fixing only the bean name in the outermost error message.

In systems with multiple XML files, also verify import paths and which context owns each bean. Two individually valid files can still be loaded into two contexts lacking the required visibility relationship.

## 14. Verifying an XML Change Meaningfully

A change editing just a few XML attributes can still alter where data is read or written. Checks should match actual impact:

- Load the context via the exact startup path the application uses.
- Confirm required repositories are created and injected.
- Confirm repositories bind to the right factory or template.
- Execute an appropriate read/write operation and a representative query if present.
- Verify transaction boundaries if changing transaction managers or service proxy configuration.
- With multiple sources, use distinguishable data to catch misrouted access.

Mocking repositories does not test XML namespace handlers or factory creation. Conversely, only verifying context startup does not prove CRUD, derived queries, projections, or auditing follow the intended path.

If packaging or dependencies change, test on the actual deployment artifact. Running from an IDE can have a different classpath and resource resolution than the packaged environment artifact.

## 15. Practice Scenario

A system has `customer-repositories.xml` declaring `jpa:repositories`, loaded in the root context. A team adds a Java class with `@EnableJpaRepositories` scanning the same package to “supplement with new configuration.” Afterward, duplicate bean errors appear or the repository's registration source becomes unclear.

A reasoned resolution:

1. Locate both registration sources currently claiming responsibility for the customer package.
2. Compare the factory and transaction manager of each source.
3. Decide whether to keep XML or migrate this group to Java configuration.
4. Ensure only the chosen source registers that repository group in the new design.
5. Confirm legacy infrastructure beans that are still needed remain loaded.
6. Re-run data operations to verify target data source and transactional behavior.

Simply enabling bean overriding might make the registration error vanish while leaving configuration ownership ambiguous. The maintenance goal is knowing where beans are created from and which resources they use.

## 16. Self-Check Questions

### Question 1

Does renaming the `jpa` prefix to `customerData` switch repositories to a different store?

**Suggested answer:** No, provided the namespace URI stays accurate and the prefix is renamed consistently. The URI identifies the vocabulary; the prefix is a document shorthand.

### Question 2

Does declaring the Spring Data JPA XSD automatically download JPA dependencies for the application?

**Suggested answer:** No. Dependencies must be supplied via the build/runtime classpath. A schema does not replace Java modules and namespace handlers.

### Question 3

Why can accurate repository scanning still encounter an unmanaged entity error?

**Suggested answer:** Repository scope and entity manager factory mappings are two separate configurations. The factory used by the repository must know about the corresponding domain types.

### Question 4

Two XML files declare the right beans, yet the service still fails to inject the repository. Beyond bean names, what should be checked?

**Suggested answer:** Check whether the files are loaded, import paths, parent/child contexts, and bean visibility across contexts.

### Question 5

Can you keep the datasource in XML while migrating repository activation to Java configuration?

**Suggested answer:** Yes, provided the new configuration references the right beans and maintains clear registration boundaries. You do not need to migrate every piece of configuration at once.

### Question 6

Is an XML document parsing successfully enough to prove derived queries and auditing work?

**Suggested answer:** Not enough. You must instantiate and use the repository, and ensure appropriate configuration and execution paths exist for each feature.

### Question 7

Why shouldn't duplicate scanning be resolved simply by allowing bean overriding?

**Suggested answer:** Overriding can obscure the configuration source and leave the final bean using the wrong infrastructure. Identify the source owning the repository package and keep resource relationships clear.
