# Organizing mybatis-config.xml and Mapper XML Resources

## 1. Purpose of Resource Organization

In the MYBATIS module, the application actively writes SQL and uses MyBatis to map parameters and results to Java objects consistently. SQL, result maps, cache declarations, or `TypeHandler`s only take effect when loaded into the right configuration. Therefore, resource layout is part of application setup, not merely picking tidy folder names.

This lesson belongs to the **Setup** chapter and focuses on two groups of resources:

- `mybatis-config.xml`: global settings for a MyBatis configuration, such as settings, aliases, handlers, environments, and the Mapper list.
- Mapper XML: defines namespaces, SQL, parameters, result mappings, and Mapper-scoped declarations.

The name `mybatis-config.xml` is a common convention. MyBatis core does not automatically search for any file with that name; the application must pass the right resource into the bootstrap process. Nor are Mapper XML files loaded automatically merely for residing in a folder named `mapper`.

After this lesson, you will be able to structure a plain Java project, explain classpath paths, choose a clear Mapper registration strategy, inspect packaged resources, and recognize differences when integrating Spring Boot.

## 2. Division of Responsibilities Across Files

| Resource / Component | Should Contain | Should Not Be Responsible For |
| --- | --- | --- |
| `mybatis-config.xml` | Settings, aliases, handlers, plugins, environments if plain Java, Mapper registration | Business code or all features' SQL crammed into one file |
| `CustomerMapper.xml` | Statements and result maps scoped to customers | Connection URLs or environment passwords |
| `db.properties` | Connection settings suitable for a learning environment | SQL statements or result maps |
| `CustomerMapper.java` | Method contracts and parameter names | OS file paths to XML files |
| Bootstrap class or framework integration | Selecting resources, DataSource, factory, and lifecycle | Guessing resources from the shell's current working directory |

Separating responsibilities helps diagnose errors accurately. Not finding the config file is a resource-location error; missing a statement in configuration is a loading or registration error; broken SQL belongs to another layer. Do not address all three by copying XML files into multiple folders.

## 3. Plain Java Project Layout

A controllable layout places all resources under `src/main/resources`, separate from Java source code:

```text
src/
├── main/
│   ├── java/
│   │   └── example/shop/
│   │       ├── bootstrap/MyBatisBootstrap.java
│   │       ├── customer/Customer.java
│   │       └── customer/CustomerMapper.java
│   └── resources/
│       ├── mybatis-config.xml
│       ├── db.properties
│       └── mapper/
│           └── customer/
│               └── CustomerMapper.xml
└── test/
    ├── java/
    └── resources/
        └── mybatis-config-test.xml
```

This is an illustrative layout; the lesson does not require adding files to the repository you are studying from. The paths below refer to the example application.

After building with standard resource configuration, contents of `src/main/resources` are placed onto the output classpath. Runtime classpath resources are:

```text
mybatis-config.xml
mapper/customer/CustomerMapper.xml
```

Not:

```text
src/main/resources/mybatis-config.xml
src/main/resources/mapper/customer/CustomerMapper.xml
```

Similarly, `src/test/resources` serves the test classpath under standard build setups, not resources required by the production application.

### Why Not Place XML Arbitrarily in src/main/java?

Many build tools only compile `.java` files under source roots, while resource copying is configured for resource roots. Placing XML beside Java files inside `src/main/java` might work locally in an IDE yet omit the XML from packaged artifacts.

If you want resources to share package-aligned paths, you can replicate the package directory structure under `src/main/resources`. This keeps resource packaging rules clear without relying on IDE-specific copy behavior.

## 4. Plain Java Configuration Example

### 4.1. mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties resource="db.properties"/>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>

  <typeAliases>
    <typeAlias alias="Customer"
               type="example.shop.customer.Customer"/>
  </typeAliases>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.postgresql.Driver"/>
        <property name="url" value="${db.url}"/>
        <property name="username" value="${db.username}"/>
        <property name="password" value="${db.password}"/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/customer/CustomerMapper.xml"/>
  </mappers>
</configuration>
```

The example uses PostgreSQL. The application needs MyBatis and the PostgreSQL JDBC driver; dependency versions must fit the project in use.

The order of top-level elements must follow the MyBatis XML structure: `properties`, `settings`, `typeAliases`, `typeHandlers`, `objectFactory`, `objectWrapperFactory`, `reflectorFactory`, `plugins`, `environments`, `databaseIdProvider`, `mappers`. Unused sections may be omitted, but used sections must not be reordered arbitrarily.

The `Customer` alias merely shortens the Java type name in XML. It does not change the Mapper's namespace, name tables, or generate SQL automatically.

### 4.2. db.properties

```properties
db.url=jdbc:postgresql://localhost:5432/shop
db.username=shop_app
db.password=replace_with_local_password
```

These are illustrative values for a learning environment. Real credentials should follow the deployment environment's configuration mechanism. During bootstrap, the application can also pass a `Properties` object to override placeholders; MyBatis core does not treat `${db.password}` as a directive to read OS secrets automatically.

The path `resource="db.properties"` is resolved on the classpath. If the main config moves to `config/mybatis-config.xml`, that path does not automatically become `config/db.properties`. To put properties under `config`, declare `resource="config/db.properties"`.

### 4.3. Result Object

```java
package example.shop.customer;

public class Customer {
    private Long id;
    private String fullName;
    private String email;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

### 4.4. Mapper Interface

```java
package example.shop.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

In plain Java, no Spring annotations are required for the interface to exist. Registration with MyBatis is handled via configuration. Annotations like `@Param` still belong to MyBatis and serve parameter binding.

### 4.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.customer.CustomerMapper">
  <resultMap id="customerMap" type="Customer">
    <id property="id" column="id"/>
    <result property="fullName" column="full_name"/>
    <result property="email" column="email"/>
  </resultMap>

  <select id="findById" resultMap="customerMap">
    SELECT id, full_name, email
    FROM customer
    WHERE id = #{id,jdbcType=BIGINT}
  </select>
</mapper>
```

The resource has path `mapper/customer/CustomerMapper.xml`, whereas the namespace is `example.shop.customer.CustomerMapper`. These two strings serve two distinct purposes:

- The resource path locates the XML file.
- The namespace identifies declarations inside it and binds to the interface when using a Mapper proxy.

Do not change the namespace to `mapper.customer.CustomerMapper` just to match the XML path.

`resultMap` is written explicitly to show the relationship between `full_name` and `fullName`. In simple examples, `resultType` can be combined with column-name mapping settings, though that does not change resource lookup rules.

### 4.6. Loading Configuration and Using the Mapper

```java
package example.shop.bootstrap;

import java.io.IOException;
import java.io.InputStream;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import example.shop.customer.Customer;
import example.shop.customer.CustomerMapper;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory createFactory() throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder().build(input);
        }
    }

    public static void main(String[] args) throws IOException {
        SqlSessionFactory factory = createFactory();

        try (SqlSession session = factory.openSession()) {
            Customer customer = session.getMapper(CustomerMapper.class)
                    .findById(1L);
            System.out.println(
                    customer == null ? "Not found" : customer.getFullName());
        }
    }
}
```

Initialize the factory once for the application configuration, then open sessions per unit of work. The example config creates an application-owned pool; in a complete lifecycle design, the application must also close the pool on shutdown. Closing a session does not close the entire DataSource.

To run queries, the database needs a `customer` table with matching columns, for instance:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255)
);

INSERT INTO customer (id, full_name, email)
VALUES (1, 'Nguyễn Minh An', 'an@example.test');
```

A database is not needed to understand resource paths, yet building the factory and running a query are two separate verification levels.

## 5. Classpath Resources and OS File Paths

### 5.1. Reading from the Classpath

In the example:

```java
Resources.getResourceAsStream("mybatis-config.xml");
```

This string locates the resource through MyBatis's classloader mechanism. It does not depend on the terminal's current working directory. Running from an IDE, another directory, or a JAR can use the same resource name as long as the file is packaged and readable by the classloader.

With `<mapper resource="mapper/customer/CustomerMapper.xml"/>`, the name starts from the classpath root, not relative to `mybatis-config.xml`. Moving the main config into `config/` does not automatically turn the Mapper path into `config/mapper/customer/CustomerMapper.xml`.

Use `/` in resource names, even when developing on Windows. Classpath names are not disk paths and do not need `\`.

### 5.2. Reading External Files Outside the Application

If you intentionally place configuration outside the packaged artifact, the application can open a stream using file APIs and pass it to the builder. This is a separate deployment strategy requiring clear paths and permissions.

```java
try (InputStream input = java.nio.file.Files.newInputStream(
        java.nio.file.Path.of(args[0]))) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder().build(input);
    // Pass factory to components that use it next.
}
```

This snippet uses `Path.of`, requiring Java 11 or higher and input validation on `args` in a complete application. Reading the main config from an external file does not make `<mapper resource="...">` resolve relative to that file's directory; `resource` declarations still use the classpath.

Do not attempt to convert a resource inside a JAR into a regular `File`. The resource URL may point to an archive entry; reading via a stream is appropriate when you only need the contents.

### 5.3. Prefixes Belong to Different Mechanisms

| Declaration Place | Suitable Example | Mechanism |
| --- | --- | --- |
| MyBatis core, mapper resource | `mapper/customer/CustomerMapper.xml` | Classpath resource name |
| MyBatis core, mapper url | Full URL such as `file:///...` | Loaded by URL; requires matching physical resource |
| Spring, config location | `classpath:mybatis-config.xml` | Spring Resource |
| Spring, mapper locations | `classpath*:mapper/**/*.xml` | Spring resource pattern resolver |

Do not put `classpath:` inside MyBatis core's `<mapper resource="...">` expecting it to behave like a Spring Resource. Likewise, MyBatis core does not expand `**/*.xml` in a `resource` attribute.

## 6. Choosing How to Register Mappers

### 6.1. Registering XML by resource

```xml
<mappers>
  <mapper resource="mapper/customer/CustomerMapper.xml"/>
  <mapper resource="mapper/order/OrderMapper.xml"/>
</mappers>
```

This suits layouts where XML files are grouped under `mapper`. An explicit list makes clear which resources load, though it must be updated when adding Mappers.

When the namespace names an existing interface, MyBatis can bind that interface while parsing the XML. Therefore, in plain Java examples, registering the XML with the right namespace suffices for `session.getMapper(CustomerMapper.class)`.

A Mapper XML containing only shared fragments or mappings can also use a namespace not backed by an interface. You do not have to create an empty interface just to host XML fragments.

### 6.2. Registering an Interface by class

```xml
<mappers>
  <mapper class="example.shop.customer.CustomerMapper"/>
</mappers>
```

MyBatis parses annotations on the interface and can look for an XML file at the path matching the interface's fully qualified name:

```text
example/shop/customer/CustomerMapper.xml
```

If using this approach, organize resources as:

```text
src/main/java/example/shop/customer/CustomerMapper.java
src/main/resources/example/shop/customer/CustomerMapper.xml
```

The file is placed on the classpath at the same logical path as the interface's package. The XML still resides under the resource root in the source tree.

Registering the interface does not search arbitrary directories for XML files. If the XML stays at `mapper/customer/CustomerMapper.xml`, it does not match the same-package convention above and needs an explicit XML loading mechanism.

### 6.3. Registering by package

```xml
<mappers>
  <package name="example.shop.customer"/>
</mappers>
```

MyBatis scans to register matching Mapper interfaces in the package. This is not a scan of every XML file under a resource directory named `mapper`.

If a Mapper uses XML, the same-package path convention can help locate the matching resource. If XML lives in a separate directory, resources must be registered with an appropriate strategy. Fragment-only files without an interface also need separate loading.

### 6.4. One Primary Convention per Resource Group

Choose and document the convention the team follows:

| Need | Suitable Layout |
| --- | --- |
| Plain Java, few Mappers, explicit loading | XML in `resources/mapper/...`, listed via `resource` |
| Keep interface and XML on the same logical path | XML under `resources/<package>/`, registered by interface or package |
| Spring Boot, group XML by feature directory | `mapper/...` directory with integration `mapper-locations` |
| Shared SQL fragments without an interface | Register `resource` or ensure the resource loader picks up that file |

Do not add the same group of XML files through multiple mechanisms "just to be sure they load." MyBatis tracks loaded resources, yet overlapping mechanisms, differing resource names, or duplicate XML copies can still cause duplicate registrations. You should be able to trace how each resource is discovered and loaded.

## 7. Namespace, Statement ID, and XML References

### 7.1. Relationship to the Interface

Given:

```text
Interface: example.shop.customer.CustomerMapper
Method:    findById
```

The matching XML declaration is:

```xml
<mapper namespace="example.shop.customer.CustomerMapper">
  <select id="findById" resultMap="customerMap">
    ...
  </select>
</mapper>
```

The full ID is `example.shop.customer.CustomerMapper.findById`. The filename `CustomerMapper.xml` is a readable convention; when loaded explicitly by resource, statement lookup depends on registered namespace and ID, not solely on the filename.

Do not leave old package names behind after moving an interface. Java refactoring tools may not update every namespace string in XML; inspect them together.

### 7.2. Shared Resources and include

Suppose you extract a shared column list into `mapper/common/CustomerColumns.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.sql.CustomerColumns">
  <sql id="baseColumns">
    id, full_name, email
  </sql>
</mapper>
```

In the customer Mapper:

```xml
<select id="findById" resultMap="customerMap">
  SELECT
  <include refid="example.shop.sql.CustomerColumns.baseColumns"/>
  FROM customer
  WHERE id = #{id,jdbcType=BIGINT}
</select>
```

And register both resources:

```xml
<mappers>
  <mapper resource="mapper/common/CustomerColumns.xml"/>
  <mapper resource="mapper/customer/CustomerMapper.xml"/>
</mappers>
```

`refid` is a fragment identifier within a namespace, not a file path. `<include>` does not read an arbitrary XML file from disk. The resource containing the fragment must be loaded into the same `Configuration`.

The example registers the fragment first to make dependencies easy to follow. With complex cross-file references, do not rely on accidental wildcard ordering to hide missing declarations. Only extract fragments when there is clear reuse value; extracting every column into a separate resource makes SQL harder to read.

### 7.3. Avoid Duplicate IDs When Splitting Files

If two XML files share the same namespace and both declare `findById`, renaming the files does not make them two distinct statements. Keep namespaces and IDs unique within the configuration.

Do not split one Mapper across files named `CustomerMapper-1.xml` and `CustomerMapper-2.xml` without clear statement ownership rules. Splitting by interface/business scope is usually much easier to manage.

## 8. Distinguishing Plain Java and Spring Boot Configurations

### 8.1. Plain Java

The application takes responsibility for reading config, selecting the environment, building the factory, and managing sessions and the DataSource. The `<environments>` section at the start of this lesson makes sense in that context.

MyBatis core does not read `application.properties` by default, does not interpret `mybatis.mapper-locations`, and does not create Spring beans.

### 8.2. Spring Boot with MyBatis Starter

When using the appropriate integration, Spring Boot can create and manage the `DataSource`, `SqlSessionFactory`, and Mapper beans. Example properties for a single-DataSource setup:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/shop
spring.datasource.username=shop_app
spring.datasource.password=${DB_PASSWORD}

mybatis.config-location=classpath:mybatis-config.xml
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

In this example, `${DB_PASSWORD}` is resolved by Spring's configuration mechanism. Do not infer that MyBatis core reads environment variables for every placeholder of a similar form.

`mybatis-config.xml` can then contain only the required MyBatis settings:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>
  <typeAliases>
    <typeAlias alias="Customer"
               type="example.shop.customer.Customer"/>
  </typeAliases>
</configuration>
```

This is the **Spring variant** replacing the plain Java config from earlier. The DataSource and transactions are managed by Spring integration; do not copy `<environments>` verbatim expecting it to replace Spring's DataSource configuration.

In this variant, XML files under `mapper/...` are selected via `mapper-locations`; there is no need to list the same XML files again inside `<mappers>`. Interfaces are registered as Mapper beans via scanning, for example on a Spring configuration class:

```java
@Configuration
@MapperScan("example.shop.customer")
public class MyBatisMapperConfiguration {
}
```

These annotations belong to `org.springframework.context.annotation.Configuration` and `org.mybatis.spring.annotation.MapperScan`, respectively.

Two things to distinguish:

- Interface scanning creates Mapper beans that can be injected into services.
- Loading Mapper XML registers SQL and mappings into the corresponding configuration.

Some interface registration paths support finding XML in the same package, yet do not infer that interface scanning automatically loads XML from arbitrary directories. `mapper-locations` explicitly declares XML locations decoupled from Java packages.

Once using `config-location`, place settings in that file according to your chosen organization, avoiding overlapping settings under `mybatis.configuration.*`. Follow the active integration's contract rather than hoping two sources merge in an arbitrary order.

### 8.3. Multiple Factories or Multiple Modules

With multiple DataSources/factories, bind the exact set of interfaces and XML files to each factory. A Mapper created from factory A cannot see statements loaded only into factory B.

Spring's `classpath*:` searches across multiple classpath locations, helpful when XML files live across multiple dependency JARs. At the same time, overly broad patterns can load Mappers from modules that do not belong to the current factory.

Use sufficiently specific conventions, such as `mapper/customer/**` and `mapper/billing/**` for separate data domains. When multiple dependencies carry resources with identical names, specifying unique resource paths reduces collisions.

## 9. Organizing for Tests and Deployment Environments

### 9.1. Do Not Copy All Mappers into Test Resources

Integration tests should use production Mappers when the goal is verifying the application's SQL and mappings. Copying XML into `src/test/resources` can create a copy that diverges from the actual deployed version.

If separate configuration is needed, use a clear name like `mybatis-config-test.xml` and select it explicitly. In plain Java, test configuration can use separate environments or properties while still referencing the production Mapper resources.

Placing an identically named file in test resources can shadow the production file depending on classpath order. Passing tests therefore do not prove production XML was tested if both hold XML files at the same logical path.

### 9.2. Change Values, Keep the Resource Contract

What normally varies across environments are URLs, credentials, and operational settings. Namespaces, statement IDs, and Mapper locations should remain stable unless an intentional architectural change is made.

Do not maintain three identical sets of Mappers for local, test, and production just to swap connection URLs. That causes SQL to drift across environments. If DBMS-specific SQL variants genuinely exist, use an explicit variant selection strategy, such as configuring a suitable `databaseIdProvider`.

### 9.3. Inspect Resource Contents After Packaging

A standard Java JAR might contain:

```text
mybatis-config.xml
mapper/customer/CustomerMapper.xml
example/shop/customer/Customer.class
example/shop/customer/CustomerMapper.class
```

In a Spring Boot executable JAR, application resources typically reside under `BOOT-INF/classes/`, and dependencies under `BOOT-INF/lib/`. This is a packaging layout, not a reason to rename resources to `BOOT-INF/classes/mapper/...` in configuration. The application classloader abstracts classpath reading.

You can list the entries of a JAR using the JDK tool:

```text
jar tf shop-app.jar
```

This command is a guide for learners to inspect their own artifacts. Look for the exact XML files, exact casing, and no unexpected duplicates.

If a custom build filters which resource extensions are kept, ensure `.xml` is not excluded. Resource filtering must also be deliberate: the build tool should not accidentally substitute `${...}` or alter Mapper encoding before MyBatis reads it.

## 10. Verification Workflow from Resource to Query

### Step 1: Is the Resource on the Classpath?

```java
String resource = "mapper/customer/CustomerMapper.xml";
ClassLoader loader = Thread.currentThread().getContextClassLoader();
java.net.URL location = loader.getResource(resource);

if (location == null) {
    throw new IllegalStateException("Missing resource: " + resource);
}
System.out.println(location);
```

This checks via the context classloader; if the application uses a special classloader mechanism, check the exact loader used during bootstrap. The returned URL may point inside a JAR, not only a file on disk.

To check for duplicates at the same path via that loader:

```java
java.util.Enumeration<java.net.URL> locations = loader.getResources(resource);
while (locations.hasMoreElements()) {
    System.out.println(locations.nextElement());
}
```

Multiple results can indicate a dependency or test resources supplying another copy of the same name. Do not fix this by hardcoding an absolute path to a development machine.

### Step 2: Does the Configuration Parse?

Build the factory using the explicitly selected resource. On error, inspect the cause chain and the resource name being parsed. Generally well-formed XML can still violate MyBatis structure, reference wrong alias classes, miss fragments, or refer to nonexistent result maps.

### Step 3: Are the Mapper and Statement Registered?

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

boolean mapperPresent = configuration.hasMapper(CustomerMapper.class);
boolean statementPresent = configuration.hasStatement(
        "example.shop.customer.CustomerMapper.findById");

System.out.println("Mapper: " + mapperPresent);
System.out.println("Statement: " + statementPresent);
```

These two checks mean different things. An interface can be registered while a method still lacks a corresponding SQL statement. With multiple factories, run this on the exact configuration the service uses.

### Step 4: Does a Representative Query Run Properly?

After verifying resources and registration, check connectivity, SQL, and mapping against the target database. Building a factory successfully does not guarantee all SQL is valid, the database is reachable, or credentials are valid across every bootstrap path.

These steps separate packaging errors, configuration errors, binding errors, and execution errors. Do not treat a single failed query as sole proof that "MyBatis cannot find the XML."

## 11. Common Errors

| Symptom | Possible Cause | How to Isolate |
| --- | --- | --- |
| Configuration not found | Wrong resource name or resource not packaged | Check classpath and JAR contents |
| Runs in IDE, fails as JAR | XML in source root not copied, or local file path used | Move XML to resource root and read via stream |
| Mapper XML not found | Wrong path, or glob used in MyBatis core | Use exact resource or integration's pattern resolver |
| `Invalid bound statement` | XML unloaded, namespace/ID mismatch, wrong factory | Check exact `Configuration` and full ID |
| Mapper not injected by Spring | Interface not scanned or wrong package scanned | Check Mapper bean creation mechanism |
| Duplicate statement registration | XML copied or multiple sources declare same ID | Check resource sources and namespaces |
| Fragment not found | File with `<sql>` not loaded or wrong `refid` | Check fragment namespace and loaded resources |
| Cannot resolve alias | Alias not registered in active config | Check alias or use FQCN to isolate |
| Works on one machine, fails on another | Case sensitivity or OS-dependent `\` path | Use exact names and `/` for resources |
| Tests pass, production lacks SQL | Test resources shadow production or Mapper only in test | Check packaged artifact and what tests actually load |

## 12. Conventions as the Project Grows

Keep a consistent convention for XML paths, namespaces, statement names, and registration. Organizing `mapper/customer`, `mapper/order` by business domain helps find SQL faster than one ungrouped folder containing hundreds of files.

Keep `resultMap`s, fragments, and statements close together when they belong to one Mapper. Extract shared resources only when genuine cross-Mapper reuse exists, and keep namespaces clear so readers can trace references.

When adding `TypeHandler`s or plugins, register them in global configuration or the appropriate integration mechanism; do not scatter global config across multiple Mapper files. As you learn caching and batching, continue maintaining the boundary between declarative resources and session/transaction lifecycles.

Changes that must move together when relocating a Mapper include the interface package, XML namespace, resource path, scan or mapper-locations config, and qualified references from other Mappers. Renaming a single file is rarely sufficient.

## 13. Practice Exercises

1. Apply the example's plain Java layout in a dedicated test app. Read `mybatis-config.xml`, confirm `CustomerMapper.findById` is registered, and run a query against the sample table.
2. Move the main config to `config/mybatis-config.xml` while keeping XML in `mapper/customer`. Identify the exact string that must change and explain why the Mapper path does not automatically gain a `config/` prefix.
3. Switch to `<mapper class="..."/>`, placing the XML under the matching package path in the resource root. Explain why XML in the old `mapper/customer` folder is not automatically found under this convention.
4. Extract a column fragment into a shared Mapper. Register the resource, use the full `refid`, then remove registration to observe the reference error.
5. Inspect the contents of the packaged artifact and verify XML presence. Compare JAR entry names with the resource names used by the application, including executable JAR packaging.
6. For the Spring Boot variant, distinguish interface scanning from XML loading. Verify the right factory if the application has multiple data sources.

Your work is complete when you can point to where a resource sits in source, under what name it appears on the classpath, which mechanism loads it, and which namespace/statement is registered in the active configuration.