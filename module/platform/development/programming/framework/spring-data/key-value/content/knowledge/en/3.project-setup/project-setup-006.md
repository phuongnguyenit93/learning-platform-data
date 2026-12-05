# Initializing a Spring Application with an Entity and a Map Repository

Spring Data KeyValue provides a common storage model based on keyspace and identifier pairs. To start practicing, you can create a small Spring Boot application, declare a `Product` entity, and use a Map repository to save and read products. The Map adapter keeps data in the application's memory, so this setup is well suited for learning the API and testing repository flows without installing a database server.

This exercise builds a minimal application with the following components:

```text
Spring Boot Application
├── Product                 Entity with @Id and @KeySpace
├── ProductRepository       KeyValue-based repository
└── Map adapter             Stores Products in memory
```

Once finished, the application can save a product, look up the product by ID, and list existing products. These operations provide a foundation for learning queries, `KeyValueTemplate`, and switching adapters in later lessons.

## 1. Creating the Spring Boot Project

Create a Java project using Spring Boot via Spring Initializr or your existing build configuration. Choose the Spring Boot version used by your project and a compatible Java version. The examples below use Gradle; if the project uses Maven, the dependency snippet is shown in the next section.

Suppose the application has the root package `com.example.keyvalue` and the following source structure:

```text
src/main/java/com/example/keyvalue/
├── KeyValueApplication.java
└── product/
    ├── Product.java
    └── ProductRepository.java
```

The root package of the application class should be the parent package of repositories and components so Spring Boot's component scan mechanism can find them. In this example, `Product` and `ProductRepository` reside in the subpackage `com.example.keyvalue.product`.

## 2. Adding the Spring Data KeyValue Dependency

Map repositories belong to the Spring Data KeyValue ecosystem. Add the `spring-data-keyvalue` module to the project and let Spring Boot dependency management manage the version compatible with your active Spring platform.

With Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter")
    implementation("org.springframework.data:spring-data-keyvalue")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

If using Maven and the project already declares the Spring Boot parent or BOM, add the corresponding dependency:

```xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
</dependency>
```

Do not pick an arbitrary Spring Data version alongside the version managed by Spring Boot. Spring Data modules are released as a compatible version set; using Spring Boot's dependency management avoids mixing versions from different release lines.

After adding the dependency, sync Gradle or Maven so the IDE recognizes Spring Data KeyValue and Map repository classes. If the IDE does not recognize `@EnableMapRepositories`, `@KeySpace`, or `KeyValueRepository`, verify that the dependency has been downloaded and that the library version is compatible with your project's Spring Boot version.

## 3. Declaring the Product Entity

An entity describes the data the application wants to store. With Spring Data KeyValue, mark the identifier property with `@Id` and declare the keyspace with `@KeySpace`.

Create `Product.java`:

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    private BigDecimal price;

    protected Product() {
        // Default constructor for the mapping process.
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    @Override
    public String toString() {
        return "Product{" +
                "id='" + id + '\'' +
                ", name='" + name + '\'' +
                ", price=" + price +
                '}';
    }
}
```

In this class:

- `@KeySpace("products")` places `Product` objects into the keyspace named `products`.
- `@Id` marks `id` as the identifier used by the repository when saving and looking up a product.
- `String` is suitable for business-code IDs such as `P-100`; the application is responsible for assigning IDs in this example.
- `BigDecimal` represents prices without the binary floating-point rounding inaccuracies commonly seen with `float` or `double`.

The default constructor is kept `protected`, while the parameterized constructor makes it convenient for application code to create instances. If you use constructor mapping or a different accessor convention, adjust the entity to match your project's mapping configuration. The key requirement is that Spring Data can read the ID value and the properties to be stored.

## 4. Declaring the Repository

Create `ProductRepository.java` in the same package:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

`ProductRepository` declares two type parameters:

- `Product` is the entity type managed by the repository.
- `String` is the type of the property marked with `@Id`.

`KeyValueRepository` provides basic repository operations such as `save`, `findById`, `findAll`, `existsById`, `deleteById`, and `deleteAll`. You do not need to write a repository implementation class; Spring Data generates the implementation during application startup based on the repository and adapter configuration.

The repository can be named after the domain concept, such as `ProductRepository`. Avoid declaring a repository with an ID type that does not match the `@Id` property type, as that causes a mismatch between the repository API and entity metadata.

## 5. Enabling Map Repositories

Map repositories must be enabled in Spring configuration. A simple way is placing `@EnableMapRepositories` on the application class or on a dedicated `@Configuration` class.

Create `KeyValueApplication.java`:

```java
package com.example.keyvalue;

import java.math.BigDecimal;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.keyvalue.product.Product;
import com.example.keyvalue.product.ProductRepository;

@SpringBootApplication
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }

    @Bean
    CommandLineRunner loadSampleProduct(ProductRepository products) {
        return args -> {
            Product product = new Product(
                    "P-100",
                    "Mechanical keyboard",
                    new BigDecimal("1290000.00")
            );

            products.save(product);

            Product loaded = products.findById("P-100")
                    .orElseThrow();

            System.out.println("Saved: " + loaded);
            System.out.println("Total products: " + products.count());
        };
    }
}
```

`@EnableMapRepositories` tells Spring Data to discover repositories in the specified package and set up the Map repository infrastructure. In this example, Spring creates a `ProductRepository` bean that can be injected into `CommandLineRunner`.

`CommandLineRunner` runs after Spring Boot initializes the context. We use it to quickly verify the save and read flow as soon as the application starts. This is demonstration code for the exercise; in real applications, data operations are typically placed in a service and invoked from a controller or another business component.

If the repository lives in a subpackage of the package containing the `@EnableMapRepositories` class, you can use `basePackageClasses` to avoid writing package names as raw strings:

```java
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
```

This lets the IDE handle package renames more safely. Use one of the two package declaration styles; do not declare both for the same scope.

## 6. Running the Application and Observing Output

Run the application from your IDE or using the Gradle wrapper:

```bash
./gradlew bootRun
```

On Windows, you can run:

```powershell
./gradlew.bat bootRun
```

When the application starts successfully, Spring creates the repository, `CommandLineRunner` saves product `P-100`, and then finds the product back by ID. The log output printed by the application looks similar to:

```text
Saved: Product{id='P-100', name='Mechanical keyboard', price=1290000.00}
Total products: 1
```

Actual output may be interleaved with Spring Boot startup logs. If the application reports that the `ProductRepository` bean cannot be found, check package scanning and the `@EnableMapRepositories` configuration. If you encounter an error stating that Map repository classes cannot be found, check the `spring-data-keyvalue` dependency and the version managed in the build.

## 7. Trying Basic Repository Operations

Once the repository is created, you can try additional operations through the API inherited from `KeyValueRepository`:

```java
Product second = new Product(
        "P-200",
        "Wireless mouse",
        new BigDecimal("450000.00")
);

products.save(second);

products.findById("P-200").ifPresent(System.out::println);

products.findAll().forEach(System.out::println);

boolean exists = products.existsById("P-100");
System.out.println("P-100 exists: " + exists);

products.deleteById("P-200");
```

These operations verify that the repository is using the entity's ID type and keyspace properly. `findById` returns `Optional<Product>` because the record might not exist. Handle the absent case rather than assuming every ID has data.

When saving an object whose ID already exists, update or overwrite behavior depends on the semantics of the repository and adapter. In the Map example, treat a keyspace-and-ID pair as a storage slot; if you need to distinguish creation from update, the application should check existence or implement dedicated business rules.

## 8. Testing the Repository

A small integration test confirms that Spring configuration creates the repository and the Map adapter saves and reads data properly.

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class ProductRepositoryTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clearStore() {
        products.deleteAll();
    }

    @Test
    void savesAndFindsProductById() {
        Product product = new Product(
                "P-300",
                "Monitor",
                new BigDecimal("3990000.00")
        );

        products.save(product);

        assertThat(products.findById("P-300"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Monitor");
    }
}
```

`@SpringBootTest` initializes the application context using the application's configuration, so the test also verifies repository registration. `deleteAll` ensures each test run starts with an empty store. With the Map adapter, data can remain inside a reused application context between tests, so actively clean up state if tests depend on initial data.

If the project uses a dedicated test configuration, ensure that configuration still enables Map repositories and uses the same entity types. Do not replace an integration test by manually instantiating a `HashMap` inside the test, because that does not verify whether Spring Data has wired the repository to the adapter.

## 9. Understanding the Map Adapter Data Lifecycle

The Map adapter stores data in process memory. This carries several implications to keep in mind:

- Data can be read back as long as the application continues using the same in-memory storage region.
- Restarting the process normally loses previously written data.
- Multiple application instances have separate memory spaces unless configured to share an appropriate storage structure.
- The Map adapter does not by itself provide backups, replication, distributed transactions, or crash recovery.

Therefore, Map repositories are useful for lessons, prototypes, temporary data, and testing basic operations. If product data must survive after the application stops or be shared across multiple instances, choose a durable storage system and an adapter that meets those requirements.

Do not infer that because the repository has a `save` API like other repositories, every adapter offers the same guarantees regarding durability, transactions, or consistency. The repository is the operation API; the underlying adapter and storage system determine many of the operational properties.

## 10. Common Initialization Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| Cannot inject `ProductRepository` | Map repositories not enabled or repository package outside scan scope | Check `@EnableMapRepositories` and the specified package |
| Cannot resolve `@KeySpace` or `KeyValueRepository` | Missing Spring Data KeyValue dependency or unsynced dependencies | Inspect build file and dependency tree |
| Repository ID mismatches entity ID | ID type parameter in repository differs from `@Id` property type | Compare `KeyValueRepository<Product, String>` with `String id` |
| Record not found after saving | ID passed to `findById` differs from saved ID, or operation runs against a different repository setup | Print ID before saving and when finding; check the entity's keyspace |
| Data disappears after restart | Map adapter only keeps data in memory | This is the expected lifecycle of a Map store; choose a durable adapter if data must be retained |
| Tests interfere with each other | Map data persists inside a reused test context | Clear data in `@BeforeEach` or use a dedicated context when needed |

## 11. Practice Exercises

1. Add a `description` property to `Product`, save a product with a description, and read it back to confirm mapping.
2. Add a method to `CommandLineRunner` to save two products and print all results from `findAll`.
3. Try looking up a non-existent ID and handle `Optional.empty()` appropriately.
4. Add tests for `existsById` and `deleteById`.
5. Start the application, save data, stop it, and start it again. Observe the difference to confirm that Map data is not persisted across process lifecycles.

After this lesson, the application has an entity mapped to a keyspace, a Map repository created by Spring Data, and a runnable data-operation flow. These components are the starting point for exploring how `KeyValueTemplate` executes operations, how queries are constructed, and how to swap adapters when storage requirements change.
