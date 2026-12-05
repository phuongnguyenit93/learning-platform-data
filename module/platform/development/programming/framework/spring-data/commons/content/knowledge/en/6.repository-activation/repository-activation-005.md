# Bean Names, Duplicate Repository Names, and Configuration Scope

Two repository interfaces placed in two different packages can still produce beans with the same name. Conversely, two repositories with distinct names can still leave Spring unable to pick one during injection.

These are two distinct problems: **a name collision during bean registration** and **multiple matching candidates during dependency resolution**. You must identify the exact stage to choose the right fix.

This lesson belongs to the **Repository Activation** chapter of the **SPRING_DATA_COMMONS** module. We examine how repository beans are named, the effect of qualifiers, and the boundaries of scan/configuration scopes—especially when an application has multiple modules or multiple data regions.

## 1. Four Concepts to Keep Separate

| Concept | Example | Question it answers |
| --- | --- | --- |
| Fully qualified Java type name | `example.accounts.jpa.UserRepository` | Which interface is this in the source code? |
| Bean name | `userRepository` | Under what name is the bean registered in the context? |
| Type used for injection | `UserRepository`, `CrudRepository<User, Long>` | Which beans are compatible with this dependency? |
| Configuration scope | Package scan and application context | Which configuration creates the bean and where does it register it? |

Package names help Java distinguish two interfaces. They do not automatically guarantee that the default bean name includes the full package path.

Similarly, a bean name does not determine the data store. A bean named `archiveRepository` only accesses the intended store when created by infrastructure wired to the right client, persistence unit, or transaction manager.

In this lesson, “configuration scope” refers to the repository region managed by a configuration and the context where beans are registered. It is distinct from choosing a bean scope such as singleton or prototype.

## 2. How Are Repository Beans Typically Named?

Under the common default convention, the bean name is derived from the interface name following Spring's component naming rules.

Examples:

| Interface | Common bean name |
| --- | --- |
| `ProductRepository` | `productRepository` |
| `OrderRepository` | `orderRepository` |
| `JpaUserRepository` | `jpaUserRepository` |
| `MongoUserRepository` | `mongoUserRepository` |

This is a default convention, not a guarantee that every application must use that exact name. Explicitly declared names or configured name generators can alter the result.

Nor should you invent a rule like “lowercase the entire interface name.” The framework's naming rules handle type names specifically; callers should rely on the actual registered name.

### An Interface Does Not Become a Bean Just Because It Has a Good Name

Example:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long> {
}
```

A bean is created only when the interface is discovered and processed by the appropriate repository infrastructure. Commons supplies the contract, while the store module, mappings, and configuration must still be complete.

There is no bean named `productRepository` without a successful registration mechanism.

## 3. Two Different Packages Can Still Share the Same Bean Name

Suppose an application has:

```text
example.accounts.jpa.UserRepository
example.accounts.mongo.UserRepository
```

To Java, these are two distinct types. Yet if both receive default names from their simple names, both may request the bean name:

```text
userRepository
```

If both are registered into the same context, this causes a bean namespace collision.

```mermaid
flowchart TD
    A["example.accounts.jpa.UserRepository"]
    B["example.accounts.mongo.UserRepository"]
    C["Default name: userRepository"]
    D["Same application context"]

    A --> C
    B --> C
    C --> D
    D --> E["Registration conflict or definition replacement if allowed"]
```

Having each module scan its own package does not automatically resolve name collisions. Two configurations can still register their results into the same context.

### What Happens When Names Collide?

When configuration disallows bean definition overriding, startup can be blocked by a duplicate registration error.

If overriding is allowed, one definition can replace the other according to registration order. That does not turn the two repositories into two independent beans sharing one name for a qualifier to choose later.

Therefore, enabling bean overriding is not an appropriate way to keep two distinct repositories alive side by side.

## 4. First Approach: Name Interfaces to Reflect Their Roles

A readable approach is using distinct interface names:

```java
package example.accounts.jpa;

import example.accounts.domain.UserEntity;

import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaUserRepository
        extends JpaRepository<UserEntity, Long> {
}
```

```java
package example.accounts.mongo;

import example.accounts.document.UserDocument;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoUserRepository
        extends MongoRepository<UserDocument, String> {
}
```

`UserEntity` and `UserDocument` are models properly mapped for their respective technologies. The example focuses on repository names and configuration, not the full connection environment.

Under default conventions, the two expected bean names are:

```text
jpaUserRepository
mongoUserRepository
```

Advantages:

- Immediately distinguishable in Java code and logs.
- No need to import two interfaces with the same simple name.
- Contracts clearly convey the technology choice in this example.

Technology-based naming is not the only option. You can name them by role—such as `UserProfileRepository` and `UserDirectoryRepository`—if that accurately reflects the model.

What matters is that the two contracts have clear meanings and do not accidentally compete for the same bean name.

## 5. Second Approach: Declare Explicit Bean Names on the Interfaces

If you want to keep the same simple name across different packages, you can declare an explicit component name recognized by Spring Data's repository registration mechanism.

JPA example:

```java
package example.accounts.jpa;

import example.accounts.domain.UserEntity;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository("jpaUserRepository")
public interface UserRepository
        extends JpaRepository<UserEntity, Long> {
}
```

MongoDB example:

```java
package example.accounts.mongo;

import example.accounts.document.UserDocument;

import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

@Repository("mongoUserRepository")
public interface UserRepository
        extends MongoRepository<UserDocument, String> {
}
```

The two beans receive distinct names even though the interfaces share the same simple name.

### Understanding the Exact Role of @Repository in This Example

The annotation is used to supply an explicit name. It does not replace:

- Repository contract inheritance.
- Module repository scanning.
- Domain type mapping.
- Connection configuration.
- Implementation-creation infrastructure.

An arbitrary interface annotated with `@Repository("someName")` does not gain an implementation solely from regular component scanning.

For a properly configured Spring Data interface, this annotation is unnecessary when the default name already works. Using it here is an intentional naming choice.

Renaming the interfaces and declaring explicit names are alternative options; you do not have to do both for the same requirement.

## 6. Unique Names Are Not Enough: Repository Scopes Must Still Be Separated

With the two explicitly named `UserRepository` interfaces from the previous section, configuration can define separate management regions:

```java
package example.accounts.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.mongodb.repository.config.EnableMongoRepositories;

@Configuration
@EnableJpaRepositories(
    basePackageClasses =
        example.accounts.jpa.UserRepository.class
)
@EnableMongoRepositories(
    basePackageClasses =
        example.accounts.mongo.UserRepository.class
)
public class AccountRepositoryConfiguration {
}
```

The example assumes:

- The configuration class is loaded into the application context.
- JPA and MongoDB infrastructure are configured accordingly.
- Entity/document mappings are valid.
- No other configuration accidentally scans overlapping repository regions.

`basePackageClasses` selects the anchor type's package and matching subpackages; it does not register only that single interface.

### Two Problems Solved in Two Places

| Problem | Mechanism in the example |
| --- | --- |
| Which interface belongs to JPA or MongoDB? | Package configuration and module metadata |
| Under what name is the bean registered? | Explicit name on the interface |
| Which bean is chosen upon injection? | Dependency type and qualifier when needed |
| Where does the actual data go? | Module's client, persistence unit, and connection config |

Fixing only the bean name is not enough if a repository is still scanned by two overlapping configurations or assigned to the wrong module.

Conversely, separating packages alone does not guarantee two distinct default names when the results land in the same context.

## 7. Distinguishing Registration Conflicts from Multiple Injection Candidates

This is the key diagnostic point before making edits.

| Case | Stage | Example | Main direction to fix |
| --- | --- | --- | --- |
| Two definitions with the same name | Bean registration | Both want the name `userRepository` | Rename or fix registration scope |
| Multiple differently named beans match one dependency | Injection resolution | Two beans both satisfy a shared contract | Narrow the type or use appropriate qualifier/primary |
| No matching bean | Injection resolution or initialization | Repository not detected or wrong qualifier | Check registration, type, and name |
| Right bean name, wrong infrastructure | Execution | Repository writes to an unintended datasource | Fix factory and connection configuration |

### Why Can't @Qualifier Fix a Duplicate Name Error?

If the context cannot complete registration because two definitions share a name, there are not yet two independent beans for injection to choose between.

`@Qualifier` affects candidate filtering during dependency resolution. It does not rename a bean definition or split one name into two beans.

### Why Can't @Primary Fix a Duplicate Name Error?

Primary is a priority signal among already registered matching candidates. It does not create a separate namespace or prevent duplicate definition names.

When you want a default choice among multiple compatible beans, configure primary through a supported registration mechanism. Before that, however, the beans must still be able to coexist under valid names.

## 8. Using Qualifiers When Selecting a Specific Bean

Suppose two differently named repositories can both be viewed through the contract:

```java
CrudRepository<Product, Long>
```

If a service requests that shared type, both can become candidates. You can select by bean name:

```java
package example.products.application;

import example.products.domain.Product;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.repository.CrudRepository;
import org.springframework.stereotype.Service;

@Service
public class ProductMaintenanceService {

    private final CrudRepository<Product, Long> products;

    public ProductMaintenanceService(
            @Qualifier("productMaintenanceRepository")
            CrudRepository<Product, Long> products) {
        this.products = products;
    }

    public boolean contains(Long productId) {
        return products.existsById(productId);
    }
}
```

The snippet assumes a matching bean was registered under the name `productMaintenanceRepository`.

Qualifiers do not only carry bean-name semantics; Spring also supports qualifier metadata. In this example, the string is used to pick the bean with the corresponding name.

### Prefer Specific Types When They Express the Exact Need

If the service actually needs the `ProductMaintenanceRepository` contract, the constructor can accept that specific type instead of the generic CRUD contract.

This usually makes intent clearer and reduces the number of candidates. Still, if multiple beans share that concrete interface type, you still need to distinguish them via appropriate configuration or qualifiers.

Avoid widening a dependency type to an overly broad abstraction and relying on constructor parameter names to guess the selection. Explicit bean names or qualifiers keep intent stable across refactoring and compiler changes.

## 9. Two Interfaces with the Same Name in Java Code Must Also Be Distinguished

With:

```text
example.accounts.jpa.UserRepository
example.accounts.mongo.UserRepository
```

you cannot import both by the same simple name and use `UserRepository` without disambiguation.

An illustrative service can use fully qualified names:

```java
package example.accounts.application;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class UserLookupService {

    private final example.accounts.jpa.UserRepository relational;
    private final example.accounts.mongo.UserRepository document;

    public UserLookupService(
            @Qualifier("jpaUserRepository")
            example.accounts.jpa.UserRepository relational,
            @Qualifier("mongoUserRepository")
            example.accounts.mongo.UserRepository document) {
        this.relational = relational;
        this.document = document;
    }
}
```

The two fields have different Java types. If only one matching bean exists for each type, type-based injection can already distinguish them; the qualifier here makes the declared name choice explicit.

Fully qualified names resolve type ambiguity in source code. Qualifiers resolve bean selection in the context. They are not the same mechanism.

If fully qualified names make code harder to read in many places, renaming interfaces by role may yield a more maintainable design.

## 10. Multiple JPA Configurations: Bean Names Do Not Decide the Persistence Unit

Suppose an application has two JPA repository regions for two data sources. Each region must be wired to the right infrastructure:

```java
package example.sales.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
    basePackages = "example.sales.repository",
    entityManagerFactoryRef = "salesEntityManagerFactory",
    transactionManagerRef = "salesTransactionManager"
)
public class SalesRepositoryConfiguration {
}
```

```java
package example.billing.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration
@EnableJpaRepositories(
    basePackages = "example.billing.repository",
    entityManagerFactoryRef = "billingEntityManagerFactory",
    transactionManagerRef = "billingTransactionManager"
)
public class BillingRepositoryConfiguration {
}
```

This is the configuration binding repositories to existing infrastructure. The `EntityManagerFactory`, transaction manager, datasource, and mapping beans must be created with the exact names and relationships in the application.

Do not simply rename repository beans to `sales...` or `billing...` and assume the datasource has been selected.

### Avoid Overlapping Scan Scopes

If the sales configuration scans `example` while billing scans `example.billing.repository`, the billing region still falls inside both scopes.

Even if a naming conflict happens to be avoided, the binding between repositories and persistence units remains ambiguous or wrong. Partition scopes around intentional repository sets.

Entity scanning and each persistence unit's model are also separate concerns. A repository having the right name does not prove its entity belongs to the right persistence model.

## 11. ApplicationContext Is the Boundary of the Bean Namespace

Within a single application context, each bean name identifies one corresponding registration; aliases can provide additional names for that same bean.

Switching to an alias does not create a second repository with a different implementation or data source.

### Parent and Child Contexts

In an application with hierarchical contexts, a bean in a child context can shadow a bean with the same name in the parent context during name lookup.

Thus, “same name” across two contexts is not identical to two definitions competing for the same name in one context. When diagnosing, determine:

- Which context registered the bean.
- Which context owns the component requesting injection.
- Whether a parent context exists.
- Which region the lookup targets.

Do not treat package names as automatic context namespaces. Contexts are distinct only when application architecture actually creates and configures them that way.

### Tests Also Have Their Own Configuration Scope

A test class may import extra configurations or activate profiles that register two repository regions together, while the main application runs with a different configuration.

When errors appear only in tests, inspect the configuration set loaded by the test. Do not rush to rename repositories system-wide before checking whether the test caused duplicate scanning or imports.

## 12. Repository Bean, Factory, and Fragment Implementation Are Different Concepts

A repository provided by Spring Data usually involves a `FactoryBean`.

When registered through that mechanism:

```text
context.getBean("productRepository")
```

returns the repository object used by the application.

Name syntax with an `&` prefix, such as:

```text
context.getBean("&productRepository")
```

is used by Spring to request the factory itself, not the produced repository. This is an infrastructure detail; do not put `&` inside a qualifier just to “be more specific” about a repository for a business service.

A fragment implementation such as `ProductQueriesImpl` is yet another component. Fragment names and lookup conventions do not rename the main repository.

If multiple fragment implementations follow colliding conventions in different packages, resolve it through fragment detection and composition configuration. Do not rename the repository bean and assume every fragment conflict disappears too.

## 13. Inspecting Registered Beans

Inside a loaded configuration class, you can use this verification snippet:

```java
import java.util.Arrays;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.data.repository.Repository;

@Bean
ApplicationRunner listRepositoryBeans(
        ApplicationContext context) {
    return args -> Arrays.stream(
            context.getBeanNamesForType(Repository.class)
        )
        .sorted()
        .forEach(name ->
            System.out.println(
                name + " -> " + context.getType(name)
            )
        );
}
```

This is a method placed inside a configuration class, not a standalone Java file. The example uses `ApplicationRunner` in a Spring Boot application.

The snippet filters by the repository type provided in the context. The output reflects beans registered in the queried context scope, not a list of every repository interface present in source code or dependencies.

To inspect a specific repository, you can request both name and type:

```java
example.accounts.jpa.UserRepository repository =
    context.getBean(
        "jpaUserRepository",
        example.accounts.jpa.UserRepository.class
    );
```

Do not rely on runtime-generated proxy class names when setting qualifiers. The contract interface and registered bean name are the appropriate anchors.

### When the Context Fails to Start

If a registration conflict blocks startup, the runner above cannot execute to list beans. In that case, read the registration error and look for:

- The duplicated bean name.
- The two interfaces or bean definitions involved.
- Which configuration classes or registrars created them.
- Whether base packages overlap.
- Whether explicit names were copied identically.

The snippets above are for self-observation in a practice environment; this article does not claim that the application has already been executed.

## 14. Choosing Fixes by Root Cause

| Root cause | Well-founded fix |
| --- | --- |
| Two interfaces in different packages share default name | Rename interfaces by role or declare distinct bean names |
| Same repository registered by two configurations | Fix scan/import scopes to avoid overlapping registration |
| Two differently named beans both match one dependency | Use a more specific type, qualifier, or sensible primary choice |
| Qualifier points to a nonexistent name | Verify actual registered names and naming mechanism |
| Bean name is right, but accesses wrong datasource | Fix factory/persistence unit/transaction manager binding |
| Test loads an extra unintended configuration | Fix the test configuration set or profile |
| Child context shadows parent bean | Review context boundaries and lookup intent |
| Fragment implementation detected ambiguously | Fix names, scopes, or corresponding fragment composition config |

Some configurations allow customizing the bean name generator. Exact capabilities and configuration attributes depend on the module and version. If choosing that route, verify the mechanism actually applies to repository registration; changing component scan's bean name generator does not prove repository scanning changed too.

In many cases, clear interface names or explicit names are sufficient and easier to trace than a custom name generator.

## 15. Self-Check Scenarios

### Scenario A: JPA and MongoDB packages were separated, yet userRepository still fails

**Explanation:** separate scan scopes do not guarantee separate default names. Both results can still register into the same context under one name. Resolve the bean namespace and confirm each region belongs to the right module.

### Scenario B: @Qualifier was added, yet startup still reports duplicate definitions

**Explanation:** qualifiers filter candidates at the injection step. They do not fix the earlier conflict when registering two definitions with the same name.

### Scenario C: two beans have different names, yet a service taking a shared contract is ambiguous

**Explanation:** this is a multiple-type-candidates problem. Narrow the contract or select the bean explicitly instead of renaming beans further without changing injection criteria.

### Scenario D: named archiveUserRepository, yet it still reads the primary data source

**Explanation:** the name only identifies the bean. Check which factory creates the repository and which client or persistence unit it is wired to.

### Scenario E: enabling override makes the error disappear

**Explanation:** that does not prove both repositories still exist as intended. One definition may have been replaced. Re-verify registrations, types, and infrastructure bindings.

## 16. Key Takeaways

Java type names, bean names, injection criteria, and configuration scopes are four distinct layers of information. Two different packages do not automatically yield different bean names; different bean names do not automatically narrow a dependency down to one candidate.

Address the right stage: **register unique names, partition repository regions clearly, declare dependencies intentionally, and wire the right store infrastructure**. Commons provides the shared repository model; naming and configuration must express the application's intent accurately.
