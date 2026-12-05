# Constructor Parameter Names and the -parameters Compiler Option

## Lesson Objectives

Spring Data Neo4j (SDN) can instantiate entity objects by calling a constructor. To pass the right value into each parameter, Spring Data needs to know which entity property each parameter corresponds to. For regular Java classes, parameter names may not be preserved in bytecode if the project does not enable the `-parameters` compiler option.

This lesson explains how constructor binding works, why parameter names must match property names, how to enable `-parameters` in Maven and Gradle, and how to inspect metadata after compilation. You will also learn when `@PersistenceCreator`, `@ConstructorProperties`, or a Java record constructor is needed.

## 1. Why Does SDN Need Constructor Parameter Names?

When SDN reads a Neo4j node and maps it to a Java entity, the framework must create an object and populate its property values. For entities with parameterized constructors, Spring Data uses constructor information to determine which value gets passed to each parameter.

For example, suppose a node has properties `id`, `name`, and `age`. The corresponding Java entity:

```java
@Node("Person")
public class Person {

    @Id
    private final String id;

    private final String name;

    private final int age;

    public Person(String id, String name, int age) {
        this.id = id;
        this.name = name;
        this.age = age;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public int getAge() {
        return age;
    }
}
```

When reading the node, SDN needs to know:

| Constructor Parameter | Entity Property | Value Read from Node |
|---|---|---|
| `id` | `id` | Identifier |
| `name` | `name` | Person's name |
| `age` | `age` | Age |

Spring Data maps constructor parameters by property name. Therefore, parameter names must match the property names that Spring Data recognizes on the entity. If parameter names cannot be discovered, the framework may be unable to determine which value to pass to a parameter and mapping may fail.

This is especially important for immutable entities, where fields are typically `final` and only assigned inside the constructor. The framework cannot rely on setters to populate the object after creation.

## 2. Parameter Names in Java Bytecode

The parameter names you write in source code are not always available when the application runs. By default, the Java compiler may omit constructor parameter names from the metadata accessible via reflection. When that happens, reflection calls like `Parameter.getName()` may return generic names such as `arg0`, `arg1`.

The `-parameters` option instructs `javac` to write parameter names into the class file. As a result, reflection and frameworks like Spring Data can discover the exact names declared in source code.

For example, when compiling a class with:

```bash
javac -parameters Person.java
```

the constructor metadata retains the names `id`, `name`, and `age`. Without this option, the names may no longer be available through Java reflection unless the framework finds them from another supported metadata source.

Note that `-parameters` is a compiler option, not a runtime JVM argument. Adding it to the `java` command or the application's VM options cannot recover names already stripped from class files. When changing compiler settings, you must recompile the classes containing constructors mapped by Spring Data.

## 3. Enabling -parameters with Maven

For a Maven project, configure `maven-compiler-plugin` to store parameter names in bytecode:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <parameters>true</parameters>
            </configuration>
        </plugin>
    </plugins>
</build>
```

You can place this configuration in the `pom.xml` at the module level containing the entities or in shared build configuration so all relevant Java modules receive the option. If entities live in an internal library compiled separately, ensure that library module also retains parameter names.

After changing the configuration, rebuild to generate new class files. Merely editing `pom.xml` while still running old classes in the output directory will not update metadata automatically.

If the project already manages plugin versions and compiler properties in a parent POM, place the configuration in the inherited build section rather than introducing a conflicting plugin declaration.

## 4. Enabling -parameters with Gradle

With Gradle Groovy DSL, configure the Java compilation tasks:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add('-parameters')
}
```

With Gradle Kotlin DSL:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
```

The configuration above applies to `JavaCompile` tasks in the current project. In a multi-project build, if entities reside in another subproject, place the configuration in that subproject or in shared root project configuration so the corresponding compile task receives the option.

After editing the build script, rerun compilation or the build for the module containing the entities. For example:

```bash
./gradlew clean compileJava
```

On Windows, you can use `gradlew.bat clean compileJava`. With Maven, you can use `mvn clean compile`. The clean command removes stale class files so verification results reflect the new configuration accurately.

## 5. Parameter Names Must Match Java Properties

Suppose the property name in Java is `fullName`, while the property name stored in Neo4j is `full_name`. You can use `@Property` to change the stored name:

```java
@Node("Person")
public class Person {

    @Id
    private final String id;

    @Property("full_name")
    private final String fullName;

    @PersistenceCreator
    public Person(String id, String fullName) {
        this.id = id;
        this.fullName = fullName;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
```

In this case, the constructor parameter must be named `fullName`, matching the Java property `fullName`. `@Property("full_name")` specifies the property name in the graph. It does not change the constructor parameter name to `full_name`.

Therefore, distinguish the three names that may appear:

- The constructor parameter name, e.g. `fullName`.
- The Java entity's persistent property name, e.g. `fullName`.
- The property name in Neo4j, e.g. `full_name`.

Normally, the constructor parameter name matches the Java persistent property; mapping annotations determine the stored name in the graph.

## 6. Choosing a Constructor When an Entity Has Multiple Constructors

If an entity has only one constructor, Spring Data can usually pick that constructor to instantiate the object. When a class has multiple constructors, mark the constructor the framework should use with `@PersistenceCreator`:

```java
@Node("Person")
public class Person {

    @Id
    private final String id;

    private final String name;

    private final int age;

    public Person(String id, String name) {
        this(id, name, 0);
    }

    @PersistenceCreator
    public Person(String id, String name, int age) {
        this.id = id;
        this.name = name;
        this.age = age;
    }

    // Getters omitted.
}
```

Import the annotation:

```java
import org.springframework.data.annotation.PersistenceCreator;
```

The annotated constructor is the one Spring Data prefers for persistence mapping. Its parameters still need names that the framework can discover and match to the corresponding properties. `@PersistenceCreator` solves **constructor selection**; it does not write or supply parameter names on its own.

If a class needs to specify parameter names explicitly without relying on metadata generated by `-parameters`, Java provides the `@ConstructorProperties` annotation:

```java
import java.beans.ConstructorProperties;

@ConstructorProperties({"id", "name", "age"})
public Person(String id, String name, int age) {
    this.id = id;
    this.name = name;
    this.age = age;
}
```

The list of names in `@ConstructorProperties` must follow the exact order of the constructor parameters and match the Java properties. This annotation provides explicit metadata for the constructor; it does not replace constructor selection when a class has multiple candidates. In typical Java projects, enabling `-parameters` is usually simpler and more consistent.

## 7. Java Records and Constructor Binding

A Java record retains component names in the record's metadata. Spring Data can use the canonical constructor to instantiate the record without declaring another constructor:

```java
@Node("Person")
public record Person(
        @Id String id,
        String name,
        int age
) {
}
```

The `id`, `name`, and `age` components both define the record's state and serve as parameters of the canonical constructor. Thus, component names can be used for constructor binding. For regular Java classes, configure `-parameters` or provide appropriate parameter name metadata.

Records suit immutable models and clearly structured data. When an entity needs mutable state transitions, updatable relationship collections, or complex initialization rules, a regular class with an explicit constructor may fit better. Whether using a record or a class, data types and property names still need to align with SDN mapping.

## 8. Inspecting Constructor Metadata

You can check parameter names via Java reflection to confirm that the class file retained the metadata:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;

public class ConstructorMetadataCheck {

    public static void main(String[] args) throws Exception {
        Constructor<Person> constructor =
                Person.class.getDeclaredConstructor(
                        String.class, String.class, int.class);

        for (Parameter parameter : constructor.getParameters()) {
            System.out.println(
                    parameter.getName() + ": " + parameter.isNamePresent());
        }
    }
}
```

When the class is compiled with `-parameters`, the expected output shows the actual parameter names along with `true`, for example:

```text
id: true
name: true
age: true
```

If the output shows `arg0: false`, `arg1: false`, etc., check:

1. Whether the compiler configuration applies to the module compiling the entity.
2. Whether the IDE uses its own build settings and bypasses Maven/Gradle.
3. Whether the running class file is actually the newly recompiled class file.
4. Whether the inspected constructor is the same constructor Spring Data selects.
5. If using `@ConstructorProperties`, whether the name list matches the exact parameter order and property names.

You can run `javap -v` on the class file to view `MethodParameters` metadata. For example:

```bash
javap -v target/classes/com/example/Person.class
```

Look for the constructor description and the `MethodParameters` section. With Gradle, class files are usually under `build/classes/java/main`; with Maven, usually under `target/classes`.

## 9. Testing Entity Mapping with Neo4j

Reflection checks confirm class metadata, but do not prove the entire mapping pipeline works. You should have an integration test that reads a node via a repository to confirm Spring Data instantiates the entity with the right values:

```java
@DataNeo4jTest
class PersonRepositoryTest {

    @Autowired
    private PersonRepository personRepository;

    @Test
    void shouldInstantiatePersonFromNodeProperties() {
        // Create a Person node with id, name, and age in Neo4j.
        // Read it back via personRepository.findById(...).
        // Verify that the properties are passed correctly into the constructor.
    }
}
```

Data setup can use Neo4j Testcontainers, a test database, or a test mechanism appropriate for your project. What matters is that the test exercises actual repository mapping rather than calling the constructor directly.

When a test fails, trace the cause in order: which constructor was selected, whether parameter names were discovered, whether those names match persistent properties, and whether Neo4j data types can be converted to the parameter types. A type conversion error is a different issue from missing parameter names.

## 10. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| Reflection parameters named `arg0`, `arg1` | Class was compiled without retaining parameter names | Enable `-parameters` and recompile |
| Unable to instantiate immutable entity | Spring Data cannot match constructor parameters to properties | Check parameter names and persistent properties |
| Framework selects the wrong constructor | Entity has multiple constructors without marking the persistence constructor | Use `@PersistenceCreator` on the intended constructor |
| Renamed graph property and also renamed constructor parameter | Confused Neo4j stored property name with Java property name | Keep parameter named after Java property; use `@Property` for storage name |
| Added `@PersistenceCreator` but parameter name error persists | The annotation only selects the constructor | Enable `-parameters` or provide `@ConstructorProperties` |
| Build configured but runtime still reports missing names | Application is running stale class files or IDE uses separate compiler settings | Clean and rebuild the right module, check `isNamePresent()` |
| Constructor receives wrong data type | Property value cannot be converted to parameter type | Check property type, converters, and parameter type |

## 11. Self-Check

1. Why does Spring Data need constructor parameter names when instantiating entities?
2. What metadata does the `-parameters` option change in a class file?
3. With Maven, what compiler configuration is needed to retain parameter names?
4. With Gradle, how is the `JavaCompile` task configured?
5. What problem does `@PersistenceCreator` solve, and what does it not solve?
6. If the Java property is `fullName` but Neo4j stores it as `full_name`, what should the constructor parameter be named?
7. How can reflection be used to check whether parameter names have been preserved?
8. Why is an integration test through a repository needed in addition to metadata inspection?

Create a `Person` entity with a constructor accepting `id`, `name`, and `age`. Disable `-parameters`, inspect metadata using reflection, then enable the option and recompile. Finally, read a node via a repository to confirm constructor binding works properly.
