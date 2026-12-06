# Role of the Module Supporting Constructor Parameter Names

Jackson typically instantiates a JavaBean using a no-argument constructor and then assigns properties through setters or fields. For immutable classes, this approach is unsuitable: fields are usually `final`, there are no setters, and the object must be fully initialized directly in the constructor.

Jackson can use a constructor or a static factory method as a creator. Each creator parameter must then be linked to a JSON property. `@JsonProperty` allows declaring names explicitly; the `jackson-module-parameter-names` module enables Jackson to obtain parameter names from metadata that the Java compiler writes into bytecode.

This module reduces repetitive annotations on constructors, but it only works when Java code is compiled with the `-parameters` option. It cannot recover parameter names if that metadata does not exist, nor does it replace explicitly specifying the creator when a class has multiple constructors or ambiguous instantiation paths.

## 1. The Parameter Name Problem During Deserialization

Consider an immutable class:

~~~java
public final class Customer {
    private final String firstName;
    private final int age;

    public Customer(String firstName, int age) {
        this.firstName = firstName;
        this.age = age;
    }

    public String getFirstName() {
        return firstName;
    }

    public int getAge() {
        return age;
    }
}
~~~

Input JSON:

~~~json
{
  "firstName": "An",
  "age": 28
}
~~~

Jackson needs to know which constructor parameter receives the JSON property `firstName` and which receives `age`.

The traditional explicit approach is annotating each parameter with `@JsonProperty`:

~~~java
@JsonCreator
public Customer(
        @JsonProperty("firstName") String firstName,
        @JsonProperty("age") int age) {
    this.firstName = firstName;
    this.age = age;
}
~~~

This approach is explicit and does not depend on compiler flags. However, with many immutable classes, repeating annotations can make constructors verbose. `ParameterNamesModule` lets Jackson read parameter names from Java metadata instead of declaring every name with annotations.

## 2. Parameter Names in Java Bytecode

Since Java 8, the reflection API can read parameter names through `java.lang.reflect.Parameter`, if the class was compiled with the `-parameters` option.

~~~java
Constructor<?> constructor =
    Customer.class.getConstructor(String.class, int.class);

for (Parameter parameter : constructor.getParameters()) {
    System.out.println(parameter.getName());
    System.out.println(parameter.isNamePresent());
}
~~~

When compiled with `-parameters`, the output can be:

~~~text
firstName
true
age
true
~~~

Without enabling that option, bytecode usually does not contain actual parameter names. Reflection may return synthetic names like `arg0`, `arg1`, and `isNamePresent()` returns `false`.

| Name Source | Example | Requires `-parameters`? |
|---|---|---|
| `@JsonProperty("firstName")` | JSON name declared directly | No |
| Constructor reflection metadata | `firstName` | Yes |
| Variable name in source without saved metadata | May only retain `arg0` | Yes, if Jackson is expected to read the real name |

The compiler option is a build-time step. Registering the module at runtime cannot reconstruct information already omitted from bytecode.

## 3. What Is ParameterNamesModule?

`ParameterNamesModule` belongs to the `jackson-module-parameter-names` artifact. The module adds Java parameter name introspection capability to Jackson Databind.

When the module is registered, Jackson can use parameter names provided by reflection as property names for eligible creator parameters. Consequently, constructors can keep natural Java code without attaching `@JsonProperty` to every parameter.

The module does not automatically make every constructor a creator. It supplies property names; selecting the constructor or factory method still follows Jackson's creator rules and class metadata.

Two responsibilities must be distinguished:

- `@JsonCreator`: indicates which constructor or static factory method is used to instantiate the object.
- `ParameterNamesModule`: helps Jackson learn the names of the creator's parameters from bytecode.

## 4. Adding the Dependency

Artifact to use:

~~~text
com.fasterxml.jackson.module:jackson-module-parameter-names
~~~

### 4.1. Maven

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.module</groupId>
    <artifactId>jackson-module-parameter-names</artifactId>
    <version>${jackson.version}</version>
</dependency>
~~~

### 4.2. Gradle Groovy DSL

~~~groovy
dependencies {
    implementation "com.fasterxml.jackson.module:jackson-module-parameter-names:$jacksonVersion"
}
~~~

### 4.3. Gradle Kotlin DSL

~~~kotlin
dependencies {
    implementation("com.fasterxml.jackson.module:jackson-module-parameter-names:$jacksonVersion")
}
~~~

Use the same Jackson version for Databind, Core, and the module. If the project manages Jackson with a BOM or framework dependency management, let dependency versions be managed centrally rather than pinning a different module version manually.

## 5. Enabling the -parameters Compiler Option

This is a prerequisite for the module to read real parameter names via reflection.

### 5.1. Maven Compiler Plugin

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

This configuration instructs the compiler to write parameter name metadata into bytecode.

### 5.2. Gradle Groovy DSL

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
~~~

### 5.3. Gradle Kotlin DSL

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
~~~

After changing the compiler option, the relevant classes must be rebuilt. Merely changing runtime configuration or adding the module dependency does not alter previously compiled bytecode.

If an external library was already compiled without parameter metadata, an application using that library cannot retroactively add parameter names to the library's classes.

## 6. Registering ParameterNamesModule with ObjectMapper

In applications that construct mappers directly, you can register the module explicitly:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.module.paramnames.ParameterNamesModule;

ObjectMapper mapper = JsonMapper.builder()
    .addModule(new ParameterNamesModule())
    .build();
~~~

Or:

~~~java
ObjectMapper mapper = new ObjectMapper();
mapper.registerModule(new ParameterNamesModule());
~~~

Once registered, the mapper can use parameter name metadata when introspecting constructors/factory methods.

This example only registers the parameter names support module. If DTOs also use `LocalDate`, `Optional`, or other special types, corresponding modules such as `JavaTimeModule` or `Jdk8Module` are still needed depending on your project's data types and Jackson version.

## 7. Combining @JsonCreator and ParameterNamesModule

This is the common pattern for immutable classes: mark the constructor as the creator, while parameter names are supplied by the module.

~~~java
import com.fasterxml.jackson.annotation.JsonCreator;

public final class Customer {
    private final String firstName;
    private final int age;

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public Customer(String firstName, int age) {
        this.firstName = firstName;
        this.age = age;
    }

    public String getFirstName() {
        return firstName;
    }

    public int getAge() {
        return age;
    }
}
~~~

`@JsonProperty` is not needed on each parameter if:

1. The constructor is selected as the creator.
2. The class is compiled with `-parameters`.
3. The mapper has `ParameterNamesModule` registered.
4. JSON names match the property names Jackson resolves after naming strategy rules.

Reading JSON:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new ParameterNamesModule())
    .build();

Customer customer = mapper.readValue(
    """
    {
      "firstName": "An",
      "age": 28
    }
    """,
    Customer.class
);
~~~

Jackson uses the parameter names `firstName` and `age` to match JSON properties with constructor arguments, then invokes the constructor to create the object.

If any of the conditions above is missing, the result may be a mapping error, missing creator property, or failure to instantiate the object depending on configuration and version.

## 8. The Module Does Not Replace @JsonCreator

A class may have multiple constructors:

~~~java
public final class Customer {
    public Customer(String firstName, int age) {
        // ...
    }

    public Customer(String firstName) {
        // ...
    }

    public Customer() {
        // ...
    }
}
~~~

Having parameter names available is not necessarily enough for Jackson to know which constructor to use. The module only supplies names for parameters; it does not decide the business meaning of each instantiation path.

Mark the creator explicitly:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Customer(String firstName, int age) {
    // ...
}
~~~

If multiple creators are annotated or multiple constructors can be inferred, Jackson may report an ambiguous creator error or fail to pick a way to construct the object. Keep a suitable single creator per data type and check factory methods carefully.

## 9. Property-Based and Delegating Creators with Single-Parameter Constructors

A constructor with only one parameter can carry two different meanings.

### 9.1. Property-Based Creator

To receive a JSON object with a property named `customerId`:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public CustomerId(String customerId) {
    this.value = customerId;
}
~~~

JSON:

~~~json
{
  "customerId": "cus-42"
}
~~~

The parameter name can be obtained from `-parameters` through the module.

### 9.2. Delegating Creator

To receive a JSON string directly:

~~~java
@JsonCreator(mode = JsonCreator.Mode.DELEGATING)
public CustomerId(String value) {
    this.value = value;
}
~~~

JSON:

~~~json
"cus-42"
~~~

In the delegating case, the entire JSON value is passed to the creator parameter. The parameter name is not used to look up a property inside an object.

For single-parameter constructors, explicitly declare `JsonCreator.Mode.PROPERTIES` or `DELEGATING` according to the JSON shape required by the API. Do not rely on default inference when the two interpretations can differ.

## 10. Using JSON Names Different from Java Parameter Names

Parameter names obtained from bytecode are typically Java names. However, an API may use another naming convention, such as snake_case.

Java:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Customer(String firstName, int age) {
    // ...
}
~~~

JSON:

~~~json
{
  "first_name": "An",
  "age": 28
}
~~~

If the mapper uses a matching naming strategy, Jackson can translate property names according to that rule:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new ParameterNamesModule())
    .propertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE)
    .build();
~~~

If wire names must stay fixed or do not follow a general conversion rule, use explicit `@JsonProperty`:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Customer(
        @JsonProperty("first_name") String firstName,
        @JsonProperty("age") int age) {
    // ...
}
~~~

`@JsonProperty` can override the inferred name for the corresponding parameter. This is the right choice when the JSON name is a stable part of the API contract and should be visible directly in source code.

`@JsonAlias` can be used if additional legacy names need to be accepted during deserialization:

~~~java
@JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
public Customer(
        @JsonProperty("first_name")
        @JsonAlias("firstName")
        String firstName,
        @JsonProperty("age")
        int age) {
    // ...
}
~~~

Aliases support reading varied input names; the canonical name used for serialization is still controlled by property metadata.

## 11. Using ParameterNamesModule with Static Factory Methods

A creator can be a static factory method, not only a constructor.

~~~java
public final class Customer {
    private final String firstName;
    private final int age;

    private Customer(String firstName, int age) {
        this.firstName = firstName;
        this.age = age;
    }

    @JsonCreator(mode = JsonCreator.Mode.PROPERTIES)
    public static Customer create(String firstName, int age) {
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }

        return new Customer(firstName, age);
    }

    public String getFirstName() {
        return firstName;
    }

    public int getAge() {
        return age;
    }
}
~~~

If the factory method is compiled with `-parameters` and the module is registered, Jackson can obtain the method's parameter names to map properties.

Factory methods are useful when input validation, value normalization, or private constructor encapsulation is needed. Whether using a constructor or a factory, parameter names must still be present or declared via `@JsonProperty`.

## 12. Role of ParameterNamesModule in the Jackson Module System

Jackson Databind provides a module mechanism to extend introspection, serializers, deserializers, and mapping rules.

`ParameterNamesModule` adds an annotation introspector that can look up parameter names via reflection. When the mapper builds metadata for a creator, that information is used alongside other Jackson annotations and rules.

Sources of information that can participate in determining creator properties include:

- `@JsonProperty`: explicitly declared name.
- `ParameterNamesModule`: parameter name from reflection metadata.
- Other annotations or metadata supported by Jackson.
- The mapper's naming strategy.
- Creator discovery and visibility settings.

If multiple sources provide information, explicit metadata should generally be preferred so the JSON contract remains easy to understand and stable. Avoid relying on inferred names for fields whose wire names differ from Java names or have special compatibility requirements.

The parameter names module is not a mix-in. Mix-ins add annotations to a type without editing the source class; `ParameterNamesModule` reads parameter name metadata already present in bytecode. Both mechanisms can be used together if needed, but they solve two different problems.

## 13. Creator Binding Options of the Module

`ParameterNamesModule` has a constructor accepting a `JsonCreator.Mode`:

~~~java
new ParameterNamesModule(JsonCreator.Mode.PROPERTIES)
~~~

This option allows configuring the default creator mode when the module supplies parameter metadata. It can be useful if a project wants to interpret creator parameters as property-based consistently.

However, for single-parameter creators, distinguishing property-based objects from delegating scalars directly impacts the JSON shape. Declaring `@JsonCreator(mode = ...)` right on the creator is the clearest approach when individual classes have different semantics.

Do not change the module-wide mode without testing existing types, especially when the mapper is shared across multiple DTOs or libraries.

## 14. Verifying Whether Bytecode Contains Parameter Names

You can verify via reflection instead of guessing from source code:

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;

Constructor<?> constructor =
    Customer.class.getConstructor(String.class, int.class);

for (Parameter parameter : constructor.getParameters()) {
    if (!parameter.isNamePresent()) {
        throw new IllegalStateException(
            "Constructor parameter names are missing"
        );
    }

    System.out.println(parameter.getName());
}
~~~

If `isNamePresent()` returns false:

- Check the `-parameters` compiler option.
- Confirm the class was rebuilt after changing the configuration.
- Verify the running class comes from the updated artifact.
- If the class comes from an external dependency, check how that dependency was compiled.

This reflection check verifies class metadata. It does not prove Jackson registered the module or selected the right constructor; deserialization must be tested through the actual mapper.

## 15. Testing Constructor Parameter Names

JUnit example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.module.paramnames.ParameterNamesModule;
import org.junit.jupiter.api.Test;

class CustomerParameterNamesTest {
    private final ObjectMapper mapper = JsonMapper.builder()
        .addModule(new ParameterNamesModule())
        .build();

    @Test
    void createsImmutableObjectUsingConstructorParameterNames()
            throws Exception {

        Customer customer = mapper.readValue(
            """
            {
              "firstName": "An",
              "age": 28
            }
            """,
            Customer.class
        );

        assertEquals("An", customer.getFirstName());
        assertEquals(28, customer.getAge());
    }
}
~~~

Tests must run against classes compiled with `-parameters`. If tests only run in an IDE whose compiler settings differ from Maven/Gradle, results may not match the CI pipeline.

Also verify:

- The constructor is annotated with `@JsonCreator`.
- Parameter names are present in bytecode.
- The module is registered on the right `ObjectMapper`.
- JSON property names match inferred names or the naming strategy.
- Missing or wrong-typed properties produce appropriate errors.
- Serialization output has property names matching the contract.

## 16. When Should You Use ParameterNamesModule?

| Situation | Appropriate Choice |
|---|---|
| Many immutable classes with clear constructors | `ParameterNamesModule` + `-parameters` |
| A constructor needing JSON names different from Java names | Explicit `@JsonProperty` |
| Multiple constructors or factory methods | Mark the creator explicitly with `@JsonCreator` |
| Single-parameter constructor that could be scalar or object | Explicitly specify `PROPERTIES` or `DELEGATING` |
| No control over how a dependency is compiled | Use `@JsonProperty` or a DTO adapter |
| Using Java records with record-supporting Jackson | Typically use built-in record support; module is not needed just for component names |
| Needing to add annotations to a library class | Consider mix-ins; this is a different need from the parameter-name module |

Java records have dedicated component metadata, and modern Jackson versions support canonical record constructors directly. Do not treat `ParameterNamesModule` as a strict prerequisite for deserializing records; check your Jackson version if your project uses records.

## 17. Common Mistakes

**Adding only the dependency and forgetting to register the module.** With manually created mappers, having the dependency on the classpath does not guarantee the mapper uses the module. Register the module explicitly or verify the framework configured it.

**Registering the module but forgetting -parameters.** The module cannot read real names if the compiler did not emit metadata. Check `Parameter.isNamePresent()`.

**Annotating @JsonCreator without property names.** Jackson knows which constructor is selected, yet still needs parameter names or `@JsonProperty` to bind data.

**Assuming the module automatically picks the right constructor.** The module provides names; it does not replace creator selection. Use `@JsonCreator` when explicit selection is needed.

**Using parameter names as a wire contract without controlling the build.** If classes are built by multiple pipelines or external dependencies, metadata can be inconsistent. Use `@JsonProperty` for JSON names requiring strict stability.

**Confusing ParameterNamesModule with mix-ins.** One module reads reflection metadata; mix-ins add annotations from outside the class. Choose the mechanism matching the actual problem.

**Not testing the production mapper.** A custom mapper in tests may register different modules than the application's mapper. Test the actual configuration used at runtime.

## 18. Key Takeaways

- `ParameterNamesModule` helps Jackson obtain constructor/static factory parameter names from Java reflection.
- Requires the `jackson-module-parameter-names` dependency, module registration, and compiling classes with `-parameters`.
- The module provides creator property names; `@JsonCreator` still identifies the constructor or factory method to use.
- `@JsonProperty` remains necessary when wire names differ from Java names or an explicit JSON contract is needed.
- Without `-parameters`, reflection typically sees only synthetic names like `arg0`; the module cannot recover source names.
- For single-parameter constructors, explicitly specify `PROPERTIES` or `DELEGATING`.
- Parameter names are build-time metadata; classes must be rebuilt after enabling the compiler option.
- Keep module versions compatible with Jackson Core/Databind and test the actual mapper.
- Java records are supported via dedicated mechanisms in modern Jackson; this module is not a mandatory requirement for canonical record constructors.
