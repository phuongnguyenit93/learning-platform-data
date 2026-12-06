# Loading Configuration from the Classpath with Resources

## 1. Objective of Loading Configuration

A Java application using MyBatis must read its configuration before creating a `SqlSessionFactory`. The configuration can declare data sources, transactions, mapping settings, and Mappers containing SQL written by the application.

In the **Setup** chapter of the **MYBATIS** module, `org.apache.ibatis.io.Resources` helps locate and open application resources via classloaders. This is the common way to load `mybatis-config.xml` from the classpath without depending on the process's current working directory.

After this lesson, learners should be able to:

- Place configuration and Mapper XML files into the right resource area.
- Distinguish classpath paths from filesystem paths.
- Open configuration via `Resources` and build a `SqlSessionFactory`.
- Choose proper character decoding and close resources cleanly.
- Identify whether an error lies in finding the resource, parsing XML, loading Mappers, or connecting to the database.

Loading the file is the first step of the configuration chain. For parameters and results to map consistently, MyBatis must also read the right Mappers, resolve the right Java types, and execute against a valid data source.

## 2. What Is the Classpath in This Context?

The classpath consists of the locations Java's loading mechanism searches for classes and resources. A resource can live in a directory of compiled classes or inside a JAR; it does not necessarily exist as a standalone file on disk.

Common source layout:

```text
src/
  main/
    java/
      com/
        example/
          App.java
          persistence/
            HealthMapper.java
    resources/
      mybatis-config.xml
      mapper/
        HealthMapper.xml
```

After standard packaging, resources are placed into the corresponding classpath space:

```text
classpath root/
  com/example/App.class
  com/example/persistence/HealthMapper.class
  mybatis-config.xml
  mapper/HealthMapper.xml
```

Therefore, the resource name to open is:

```java
Resources.getResourceAsReader("mybatis-config.xml");
```

Not:

```java
Resources.getResourceAsReader("src/main/resources/mybatis-config.xml");
```

`src/main/resources` is a location in the source tree. Build tools normally use it as input for copying resources, not as part of the resource name at runtime.

### Path Mapping Table

| Resource in Source Code | Name Used to Load from Classpath |
| --- | --- |
| `src/main/resources/mybatis-config.xml` | `mybatis-config.xml` |
| `src/main/resources/mybatis/config.xml` | `mybatis/config.xml` |
| `src/main/resources/mapper/HealthMapper.xml` | `mapper/HealthMapper.xml` |
| `src/main/resources/config/database.properties` | `config/database.properties` |

Use `/` to separate segments in resource names, even when developing on Windows. Do not use an absolute path from a development machine as a classpath resource name.

## 3. What Resources Does and Does Not Do

`Resources` is a MyBatis utility class for opening resources, URLs, or loading certain related data. For resources on the classpath, common methods include:

| Method | Return Value | When Appropriate |
| --- | --- | --- |
| `getResourceAsReader` | `Reader` | Reading a resource as characters |
| `getResourceAsStream` | `InputStream` | Reading bytes or letting the parser handle encoding |
| `getResourceURL` | `URL` | Inspecting the location found by the classloader |
| `getResourceAsProperties` | `Properties` | Loading properties per the corresponding load rules |

`Resources` does not build a `SqlSessionFactory`, create schemas, or validate database credentials.

The flow of responsibilities can be shown as:

```mermaid
flowchart LR
    A[Classpath resource name] --> B[Resources opens Reader or InputStream]
    B --> C[SqlSessionFactoryBuilder reads config]
    C --> D[Configuration and Mappers loaded]
    D --> E[SqlSessionFactory]
    E --> F[Open session and invoke Mapper]
    F --> G[JDBC and database]
```

If the file cannot be found when opening the resource, there is no need to inspect business SQL yet. If XML is read successfully but the driver is missing, the error belongs to a later stage.

## 4. Basic Loading with Reader

Common plain MyBatis pattern:

```java
import java.io.IOException;
import java.io.Reader;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory createFactory() throws IOException {
        String resource = "mybatis-config.xml";
        try (Reader reader = Resources.getResourceAsReader(resource)) {
            return new SqlSessionFactoryBuilder().build(reader);
        }
    }
}
```

What happens step by step:

1. `Resources` searches for `mybatis-config.xml` via MyBatis's classloader mechanism.
2. A `Reader` is opened to supply characters to the builder.
3. The builder parses the configuration and loads declared Mappers.
4. The factory is returned once building succeeds.
5. The read resource is closed at the end of the `try` block.

Do not open a single `Reader` and retain it for multiple threads to build configurations concurrently. A `Reader` holds read-position state; once read or closed, it cannot be arbitrarily reused.

A built factory does not need to keep the `Reader` alive for individual queries. Applications typically retain the factory to open short-lived sessions rather than re-reading XML on every request.

## 5. Complete Example of a Plain MyBatis Application

### 5.1. Example Prerequisites

The example uses:

- MyBatis library on the classpath.
- H2 JDBC driver on the runtime classpath.
- Configuration and Mapper XML copied into the application's resource area.
- Java with `try-with-resources` support.

Corresponding coordinates are `org.mybatis:mybatis` and `com.h2database:h2`. Versions are chosen via the project's dependency management; this lesson focuses on resource loading and does not prescribe a latest version.

In-memory H2 is used to minimize database server setup. In a real application, substitute the environment's data source and manage connection lifecycles properly.

### 5.2. mybatis-config.xml File

Place the following at `src/main/resources/mybatis-config.xml` in the illustrative application:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="defaultStatementTimeout" value="5"/>
  </settings>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:resources_demo;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/HealthMapper.xml"/>
  </mappers>
</configuration>
```

`sa` and an empty password apply only to the example's local H2 database. `UNPOOLED` is chosen to keep configuration concise; do not infer that production applications handling real traffic should always create connections this way.

`DB_CLOSE_DELAY=-1` keeps the in-memory H2 database alive after the last connection closes, until the database is shut down or the process exits. For the constant query below, no table creation is needed yet.

The order of sections in `mybatis-config.xml` must conform to MyBatis XML structure: for instance, `settings` comes before `environments` and `mappers` comes after.

### 5.3. Mapper Interface

Place the class in package `com.example.persistence`:

```java
package com.example.persistence;

public interface HealthMapper {
    int ping();
}
```

### 5.4. Mapper XML File

Place at `src/main/resources/mapper/HealthMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.HealthMapper">
  <select id="ping" resultType="int">
    SELECT 1
  </select>
</mapper>
```

`namespace` matches the interface's fully qualified name; `id="ping"` matches the method name. In this XML registration model, MyBatis can link the namespace to the matching interface when the interface exists on the classpath.

Spring's `@Mapper` scanning annotation is not required to run this plain MyBatis example. Loading is handled explicitly via `<mapper resource="..."/>`.

### 5.5. Launch Code

```java
package com.example;

import java.io.IOException;
import java.io.Reader;
import com.example.persistence.HealthMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        SqlSessionFactory factory;
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader);
        }

        try (SqlSession session = factory.openSession()) {
            HealthMapper mapper = session.getMapper(HealthMapper.class);
            int result = mapper.ping();
            if (result != 1) {
                throw new IllegalStateException("Unexpected verification result");
            }
            System.out.println("MyBatis loaded configuration and queried successfully");
        }
    }
}
```

When the program prints the success message, it has passed through several steps: finding the config, parsing XML, loading the Mapper, locating the driver, obtaining a connection, executing `SELECT 1`, and converting the result to `int`.

This query proves the basic path works. It does not yet prove business schemas, multi-step transactions, custom `TypeHandler`s, caching, or complex queries are correct.

## 6. Mapper Paths Are Not Relative to the Config File

Suppose the resource layout is:

```text
src/main/resources/
  mybatis/
    mybatis-config.xml
    mapper/
      HealthMapper.xml
```

The application opens the config with:

```java
Resources.getResourceAsReader("mybatis/mybatis-config.xml");
```

Inside XML, the Mapper path must be:

```xml
<mappers>
  <mapper resource="mybatis/mapper/HealthMapper.xml"/>
</mappers>
```

The Mapper's `resource` attribute is a classpath resource name. `mapper/HealthMapper.xml` is not automatically treated as relative to the folder containing `mybatis-config.xml`.

The same rule applies when using `<properties resource="..."/>`: the name is resolved as a classpath resource, not relative to the current configuration file's location.

This explains a common mistake: the application reads the configuration yet reports a missing Mapper after moving the config file into a subfolder.

## 7. Reader, InputStream, and Encoding

### 7.1. Reader Already Decodes Bytes into Characters

When the builder receives a `Reader`, bytes have already been decoded into characters before the XML parser sees them. `encoding="UTF-8"` inside the XML cannot fix characters already decoded incorrectly beforehand.

`Resources.getResourceAsReader` uses the charset configured on `Resources`, or the Java environment's default charset when unspecified. Do not rely on the default charset accidentally matching between development machines and deployment servers.

If the XML contains only ASCII characters, encoding bugs can stay hidden. Once Vietnamese comments or values are added, the problem surfaces.

### 7.2. Specifying UTF-8 for a Specific Read

You can open a byte stream via `Resources` and wrap it in a `Reader` with an explicit charset:

```java
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;

SqlSessionFactory factory;
try (Reader reader = new InputStreamReader(
        Resources.getResourceAsStream("mybatis-config.xml"),
        StandardCharsets.UTF_8)) {
    factory = new SqlSessionFactoryBuilder().build(reader);
}
```

The outer `Reader` owns the underlying stream; closing the `Reader` closes the stream. This makes explicit that the file is stored as UTF-8 and read as UTF-8, without changing the shared charset of the `Resources` class.

If the resource actually uses another encoding, pick the matching charset or normalize the file first. Adding `UTF_8` in code does not convert legacy data into UTF-8.

### 7.3. Letting the XML Parser Read InputStream Directly

The builder also accepts an `InputStream`:

```java
import java.io.InputStream;

SqlSessionFactory factory;
try (InputStream input =
        Resources.getResourceAsStream("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder().build(input);
}
```

In this approach, the XML parser receives raw bytes and handles encoding according to XML rules, including the XML encoding declaration and related markers.

Ensure the XML declaration matches the file's true encoding. This is a key difference from `Reader`: once given a `Reader`, the parser no longer decides how initial bytes are decoded.

### 7.4. Setting a Shared Charset During Bootstrap

Another option is:

```java
Resources.setCharset(StandardCharsets.UTF_8);
```

Afterward, calls to `getResourceAsReader` use this charset. This is a shared setting on the utility class within the classloader that loaded it, not a per-request option.

If you choose this approach, set it consistently during initialization. Do not toggle the charset back and forth across requests to read files with different encodings; use a `Reader` with an explicit charset for any resource needing a different encoding.

## 8. Loading Properties and Passing Environment Variables to the Builder

### 8.1. Properties Resource on the Classpath

Suppose XML replaces connection settings with placeholders:

```xml
<properties resource="config/database.properties"/>

<!-- Other configuration elements placed in proper order. -->
```

Inside the data source section:

```xml
<property name="driver" value="${jdbc.driver}"/>
<property name="url" value="${jdbc.url}"/>
<property name="username" value="${jdbc.username}"/>
<property name="password" value="${jdbc.password}"/>
```

`config/database.properties` must also exist on the runtime classpath. Finding the main XML does not prove every resource it references exists.

### 8.2. Passing Properties Directly

You can read values from the runtime environment and pass them to the builder:

```java
Properties variables = new Properties();
variables.setProperty("jdbc.driver", "org.postgresql.Driver");
variables.setProperty("jdbc.url", requireEnvironment("APP_JDBC_URL"));
variables.setProperty("jdbc.username", requireEnvironment("APP_JDBC_USERNAME"));
variables.setProperty("jdbc.password", requireEnvironment("APP_JDBC_PASSWORD"));

try (Reader reader = new InputStreamReader(
        Resources.getResourceAsStream("mybatis-config.xml"),
        StandardCharsets.UTF_8)) {
    return new SqlSessionFactoryBuilder()
        .build(reader, "production", variables);
}
```

In this example, the XML needs an environment `id="production"` and matching placeholders; this is a deployment variant and is not used verbatim with the `local` environment of the H2 example.

The helper method can be:

```java
private static String requireEnvironment(String name) {
    String value = System.getenv(name);
    if (value == null) {
        throw new IllegalStateException("Missing environment variable: " + name);
    }
    return value;
}
```

`Properties` belongs to `java.util`. Checking for missing values before calling `setProperty` also gives clearer error messages than letting `null` flow deeper into bootstrap.

With MyBatis's properties mechanism, values inside `<properties>` are applied first, `resource` or `url` resources next, and `Properties` passed to the builder last. Distinguish this precedence order from Spring Boot's configuration mechanism when an external integration layer is present.

### 8.3. Encoding of Properties Files Is a Separate Issue

`Resources.getResourceAsProperties` loads properties via `Properties.load(InputStream)`. That API's character rules differ from reading UTF-8 XML with a `Reader`; characters outside the expected character set must be represented with Unicode escapes according to properties rules.

To explicitly read a UTF-8 properties file, you can use:

```java
Properties variables = new Properties();
try (Reader reader = new InputStreamReader(
        Resources.getResourceAsStream("config/messages.properties"),
        StandardCharsets.UTF_8)) {
    variables.load(reader);
}
```

Calling `Resources.setCharset(UTF_8)` for `Reader` does not mean every properties loading method or every resource referenced in XML changes decoding automatically. Choose the right API for each resource format.

## 9. Classloaders and Resource Name Syntax

### 9.1. Do Not Mechanically Use Another Framework's Prefixes

In some frameworks, the string `classpath:mybatis-config.xml` has special meaning. With `Resources.getResourceAsReader`, pass the resource name directly:

```java
Resources.getResourceAsReader("mybatis-config.xml");
```

Do not assume this utility parses a `classpath:` prefix like a Spring resource loader. Similarly, do not pass `file:` expecting a classpath API to switch to reading a filesystem file.

### 9.2. Use Names from the Classpath Root

For consistency, write `mybatis/mybatis-config.xml` rather than relying on whether a particular loading API accepts a leading `/`.

Java APIs follow different rules: `Class.getResource` has package-relative names, whereas resource names via a classloader are typically interpreted from the root. When using `Resources`, treat resource names as starting from the classpath root and do not assume the caller's package is prepended automatically.

### 9.3. Explicit Classloader When Needed

`Resources` provides overloads accepting a classloader:

```java
ClassLoader loader = App.class.getClassLoader();
try (Reader reader = Resources.getResourceAsReader(
        loader, "mybatis-config.xml")) {
    SqlSessionFactory factory =
        new SqlSessionFactoryBuilder().build(reader);
}
```

This can be useful when the application runs in an environment with multiple classloaders. MyBatis also has mechanisms to pick and try relevant classloaders; do not rely on a guessed lookup order to handle colliding resource names.

Passing a classloader when opening the main XML should not be viewed as explicitly configuring every class and resource lookup across all layers. If the deployment environment has special classloading structures, verify that Mappers, drivers, and referenced resources are all visible at bootstrap.

## 10. JAR Packaging and Why Not to Convert Resources to File

A resource in a classes directory might have a `file:...` URL, whereas the same resource when packaged may have a `jar:...` URL or a URL provided by the runtime environment's classloader.

Therefore, do not use the following as a general solution:

```java
// Not every classpath resource is a standalone file.
URL url = Resources.getResourceURL("mybatis-config.xml");
File file = new File(url.getFile());
```

The path obtained from a URL may also be URL-encoded. More importantly, an entry inside a JAR is not a separate filesystem file you can open that way.

Reading via `Reader` or `InputStream` keeps resource loading working regardless of whether the resource lives in a directory or an archive.

### Resources Must Exist in the Packaged Artifact

If the IDE runs cleanly yet the JAR fails, check:

- Whether the build tool copies `src/main/resources`.
- Whether configuration excludes XML or properties from the artifact.
- Whether filenames and letter casing match.
- Whether the file was mistakenly placed only in `src/test/resources`.
- Whether the artifact being executed is the newly built one.

In executable JARs with custom layouts like Spring Boot apps, resources may live under an internal area such as `BOOT-INF/classes`. The logical name used with the application's classloader remains the resource name from the application root, such as `mybatis-config.xml`; do not prepend that internal path to every `Resources` call.

## 11. Inspecting Resource Locations Before Building the Factory

When diagnosing issues, you can inspect the URL MyBatis locates:

```java
import java.net.URL;

URL location = Resources.getResourceURL("mybatis-config.xml");
System.out.println("Config location: " + location);
```

This helps catch cases where a configuration file is loaded from a test directory or dependency by mistake.

If multiple resources share the same name, an additional check is listing candidates via the chosen classloader:

```java
import java.util.Enumeration;

ClassLoader loader = App.class.getClassLoader();
Enumeration<URL> candidates =
    loader.getResources("mybatis-config.xml");

while (candidates.hasMoreElements()) {
    System.out.println(candidates.nextElement());
}
```

This list reflects the perspective of the classloader used in the snippet and does not replace every framework's resource lookup rules. Seeing multiple matches indicates you should clarify packaging layout rather than relying on whichever copy happens to take precedence.

Do not log the entire XML if the configuration contains sensitive connection details. Normally only the resource path and current stage are needed.

## 12. Categorizing Errors by Stage

| Symptom | Stage to Check First | Verification Direction |
| --- | --- | --- |
| `mybatis-config.xml` not found | Opening classpath resource | Name, copy location, runtime classpath, actual artifact |
| Config read, Mapper XML missing | Loading referenced resource | `resource` from classpath root, filename, packaging |
| XML parsing error | Reading config structure | Valid XML, element order, special characters, encoding |
| Class or alias not found | Loading Java types | FQCN, alias registration, dependency on runtime classpath |
| Mapper method lacks matching statement | Binding Mapper to SQL | XML loaded, namespace and statement ID match |
| JDBC driver not found | Loading driver | Driver dependency at runtime and right class name |
| Connection refused or wrong password | JDBC/database | URL, host, port, credentials |
| Only Vietnamese text garbled | Character decoding | True file encoding and Reader/InputStream API |
| Runs in IDE, fails as JAR | Packaging and classloader | Artifact contents and launch environment |

`Resources` typically signals missing resources via `IOException`. The builder may report configuration errors as runtime exceptions with nested causes. Reading the cause chain distinguishes "file does not exist" from "file exists but contents are invalid."

A pattern for wrapping errors at startup:

```java
public static SqlSessionFactory createFactory() {
    String resource = "mybatis-config.xml";
    try (Reader reader = new InputStreamReader(
            Resources.getResourceAsStream(resource),
            StandardCharsets.UTF_8)) {
        return new SqlSessionFactoryBuilder().build(reader);
    } catch (IOException failure) {
        throw new IllegalStateException(
            "Failed to open or read resource: " + resource,
            failure
        );
    }
}
```

Preserve `failure` as the cause so original diagnostic detail is not lost. Do not catch the error and return `null` as if the factory initialized cleanly, as the real failure will surface somewhere else that is harder to understand.

## 13. What Loading Configuration Does Not Automatically Do

### 13.1. Does Not Reload When Files Are Edited

The factory holds the built configuration. Editing `mybatis-config.xml` in the source tree or a folder does not automatically make a running factory re-read it.

If a new configuration is needed, there must be an initialization or factory replacement workflow. When deployed via JAR, editing files in source code certainly does not alter resources inside the running process.

### 13.2. Does Not Verify All Business SQL

Building the factory successfully does not mean every table, column, and SQL statement has been tested. Many SQL errors appear only when calling Mappers against a live database.

A probe query like `ping` confirms the minimal path. Afterward, you still need to test result mappings, parameters, transactions, and business SQL behavior.

### 13.3. Does Not Replace Spring Integration Configuration

When using MyBatis–Spring or Spring Boot, the framework can handle building the factory and loading resources. Do not manually instantiate a second factory inside a service just because you learned the plain MyBatis `Resources` pattern.

Identify which bootstrap mechanism the application uses. If Spring manages the factory, resource configuration should go through the project's integration mechanism so Mappers and the transaction manager reference the same data source.

## 14. Practice Exercises and Self-Check

### Exercise 1: Move Config into a Subdirectory

Move the illustrative config to `mybatis/mybatis-config.xml` while keeping the Mapper at `mapper/HealthMapper.xml` from the classpath root. Which paths need updating?

**Hint:** Change the call opening the config to `mybatis/mybatis-config.xml`. The Mapper path stays `mapper/HealthMapper.xml` because it is not automatically relative to the config directory.

### Exercise 2: Diagnose a Deployment Error

A program using `new FileReader("src/main/resources/mybatis-config.xml")` works in the IDE but fails when deployed as a JAR. Explain why and replace it with the right pattern.

**Hint:** That path depends on the source tree and working directory. Use `Resources.getResourceAsReader` or `getResourceAsStream` with the classpath resource name.

### Exercise 3: Check Encoding

An XML file contains a Vietnamese value, saved as UTF-8, while the `Reader` is created with another charset. Does adding `encoding="UTF-8"` inside the XML guarantee fixing the result?

**Hint:** No. The `Reader` has already decoded the bytes; choose the right charset when creating the `Reader` or pass an `InputStream` for the XML parser to handle encoding.

### Exercise 4: Classify Bootstrap Success

The factory builds cleanly, yet the Mapper reports a missing table on the first query. Is this necessarily a `Resources` error?

**Hint:** No. The configuration may have opened and parsed properly. Check the schema, actual data source, and executed SQL.

### Exercise 5: Detect Duplicate Resource Names

Both a dependency and the application contain `mybatis-config.xml`. Explain how to observe which resource is found and how to reduce reliance on classloader order.

**Hint:** Inspect `getResourceURL`, enumerate candidates using the appropriate classloader, and organize configuration names or locations clearly rather than relying on accidental precedence.

## 15. Key Takeaways

Names passed to `Resources` are resource names on the runtime classpath. They normally exclude `src/main/resources`, do not depend on the working directory, and use `/` to express logical folders.

Open a `Reader` or `InputStream` in a clear resource scope, build the factory, then close the reader/stream. The factory is reused; data access sessions are opened and closed per task.

When errors occur, pinpoint the stage: locating resources, decoding characters, parsing XML, loading Mappers, loading drivers, or executing SQL. This separation completes MyBatis setup and lays a stable foundation for mapping, transactions, caching, batching, and Java application integration.