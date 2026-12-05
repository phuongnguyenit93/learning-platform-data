# Parameter Names, @ConstructorProperties, and the -parameters Flag

A constructor with the right parameter types does not necessarily carry enough information for Spring Data to instantiate an object. If two parameters both have type `String`, the infrastructure cannot tell from types alone which value belongs to `sku` and which belongs to `displayName`. When the mapping mechanism binds constructor arguments to properties by name, parameter names are part of the mapping contract.

This lesson belongs to the **Object Instantiation and Properties** chapter of **Spring Data Commons**. The focus is on parameter name information in Java classes, supplying names via `@ConstructorProperties`, and retaining names via the `-parameters` compiler option. These principles explain Spring Data's object creation behavior, but do not replace the specific rules of JPA, JDBC, MongoDB, or other store modules.

## 1. Three Distinct Steps in Object Creation

To understand the role of parameter names accurately, separate materialization—turning read data into a Java object—into three questions:

1. **Which creator should be used?** The infrastructure chooses a constructor or factory method according to supported rules.
2. **Which value goes into each argument?** When using property-based constructor binding, the infrastructure must match each parameter to its corresponding persistent property.
3. **How are remaining properties populated?** After creating the object, the infrastructure may handle properties not received by the constructor, depending on the mapping model and module.

Parameter names primarily solve the second question. A properly selected constructor still cannot be used if the infrastructure does not know which property an argument represents.

Conversely, having parameter names does not solve every problem: the property might not exist, the data type might not be convertible, the value might violate a domain object invariant, or the store module might use a different object creation mechanism.

## 2. Example: Two Parameters of the Same Type Cannot Be Distinguished by Type

Consider an immutable class:

```java
public final class StockItem {

    private final String sku;
    private final String displayName;
    private final int quantity;

    public StockItem(String sku, String displayName, int quantity) {
        this.sku = sku;
        this.displayName = displayName;
        this.quantity = quantity;
    }

    public String getSku() {
        return sku;
    }

    public String getDisplayName() {
        return displayName;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

Suppose this class is recognized by an appropriate module as a mapped object, and the logical data after conversion consists of:

```text
sku         = "BOOK-42"
displayName = "Spring Data Fundamentals"
quantity    = 8
```

The infrastructure aims to construct an object equivalent to:

```java
new StockItem("BOOK-42", "Spring Data Fundamentals", 8);
```

Looking only at the types `(String, String, int)`, the first two values could still be swapped without Java raising a type error. The necessary information is the mapping:

```text
parameter sku         -> property sku
parameter displayName -> property displayName
parameter quantity    -> property quantity
```

This is property-name mapping, not a promise that the first column of a query result is always the first argument. Reading column names, field names, and converting data belong to the store module's mapping layer.

## 3. Names in Source Code Are Not Guaranteed to Survive in Class Files

When writing a constructor, the developer sees the names `sku`, `displayName`, and `quantity`. However, the runtime tool inspecting metadata does not re-read Java source files. It works with compiled classes and their accompanying metadata.

For a regular Java class compiled without retaining parameter name metadata, Java reflection may return synthetic names such as:

```text
arg0
arg1
arg2
```

These names are not the persistent property names of `StockItem`. You should not rename domain properties to `arg0` and `arg1` just to make mapping run.

Two main approaches are covered in this lesson:

| Way to provide names | Where is the information stored? | Scope of effect |
| --- | --- | --- |
| `javac -parameters` | Parameter metadata in the class file | Constructors and methods compiled by that compiler invocation |
| `@ConstructorProperties` | Annotation on a constructor | The constructor described by the annotation |

Both provide name information, but operate at different layers. In particular, having `@ConstructorProperties` does not make Java reflection's `Parameter.isNamePresent()` return `true`.

## 4. Retaining Parameter Names with -parameters

`-parameters` is a Java compiler option that stores formal parameter names in the class file. When this metadata is retained, Java reflection can read the declared names instead of synthetic ones.

For the `StockItem` class above, the expected result when compiled with this option is:

```text
sku         namePresent=true
 displayName namePresent=true
quantity    namePresent=true
```

Formatting whitespace has no significance; the readable names must be `sku`, `displayName`, and `quantity`.

### 4.1. Maven Configuration

In a Maven project, you can configure the Maven Compiler Plugin to enable storing parameter names:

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

The snippet above illustrates the configuration block to merge into an existing build. Plugin version and Java toolchain remain managed by the project; do not create a duplicate plugin declaration solely to enable this property.

Some parent POMs or build conventions enable this option by default. What must be verified is whether the task actually compiling the domain classes receives the option, not merely whether an XML snippet containing the word `parameters` appears somewhere in the repository.

### 4.2. Gradle Configuration for Java Code

With Groovy DSL:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add("-parameters")
}
```

With Kotlin DSL for configuring Java compilation tasks:

```kotlin
import org.gradle.api.tasks.compile.JavaCompile

tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("-parameters")
}
```

Writing the build file in Kotlin DSL does not make the configuration above a compiler setting for Kotlin source code. It still targets `JavaCompile`.

These configuration snippets are examples for learning projects. They do not imply using Maven and Gradle at the same time.

### 4.3. Enable Where the Class Is Built, Not Only in the Consuming Application

Suppose the domain object lives in an `inventory-domain` library while the repository lives in an `inventory-service` application. Enabling `-parameters` when compiling `inventory-service` does not add metadata to a previously compiled `inventory-domain` JAR.

Similarly:

- Adding the option while continuing to run stale class files will not make metadata appear.
- Configuring only test compilation does not guarantee production classes retain names.
- IDE compilation and CI compilation may follow different configurations.
- Bytecode processing or packaging tools may affect metadata in the final artifact.

The artifact to inspect is the actual class loaded by the application at runtime.

### 4.4. -parameters Is Not Equivalent to Debug Information

Do not treat `-g` or an IDE displaying variable names during debugging as equivalent proof to `-parameters` parameter metadata.

Some combinations of frameworks and tools may read other metadata sources, but you should not rely on inference from debug information as a stable contract for constructor binding. If you choose the strategy of retaining Java parameter names, configure and verify that metadata directly.

## 5. Providing Names with @ConstructorProperties

`@ConstructorProperties` is a Java annotation in package `java.beans`, not a Spring Data annotation:

```java
import java.beans.ConstructorProperties;
```

The annotation describes a constructor with an array of property names in the exact order of the arguments. A variant of the example class is:

```java
import java.beans.ConstructorProperties;

public final class StockItem {

    private final String sku;
    private final String displayName;
    private final int quantity;

    @ConstructorProperties({"sku", "displayName", "quantity"})
    public StockItem(String sku, String displayName, int quantity) {
        this.sku = sku;
        this.displayName = displayName;
        this.quantity = quantity;
    }

    public String getSku() {
        return sku;
    }

    public String getDisplayName() {
        return displayName;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

In constructor mapping mechanisms that support this annotation, the name list enables the association:

```text
argument 0 -> sku
argument 1 -> displayName
argument 2 -> quantity
```

Thus, the annotation can supply names for mapping even when formal parameter names are reported by reflection as absent in the class file.

### 5.1. Count and Order Are Both Part of the Contract

For a three-parameter constructor, the name list must describe exactly three parameters in the exact order.

Incorrect example when using the annotation as the name source:

```java
@ConstructorProperties({"sku", "displayName", "quantity"})
public StockItem(String displayName, String sku, int quantity) {
    this.sku = sku;
    this.displayName = displayName;
    this.quantity = quantity;
}
```

Here, the first argument is described by the annotation as `sku`, while the constructor body uses it as `displayName`. Both first arguments have type `String`, so the bug can turn into silently swapped data instead of an obvious type conversion failure.

The correct annotation for this parameter order must be:

```java
@ConstructorProperties({"displayName", "sku", "quantity"})
```

That does not mean you should reorder constructor parameters arbitrarily. When changing a constructor, update the metadata contract and all call sites together.

### 5.2. The Annotation Does Not Select the Constructor by Itself

`@ConstructorProperties` answers "which property does this argument correspond to?". Do not use it as a general substitute for selecting the persistence creator.

If a class has multiple constructors and needs to specify which one is used for persistence, you can use `@PersistenceCreator` according to the rules of the mapping mechanism in use:

```java
import java.beans.ConstructorProperties;

import org.springframework.data.annotation.PersistenceCreator;

public final class StockItem {

    private final String sku;
    private final String displayName;
    private final int quantity;

    public StockItem(String sku) {
        this(sku, sku, 0);
    }

    @PersistenceCreator
    @ConstructorProperties({"sku", "displayName", "quantity"})
    public StockItem(String sku, String displayName, int quantity) {
        this.sku = sku;
        this.displayName = displayName;
        this.quantity = quantity;
    }

    public String getSku() {
        return sku;
    }

    public String getDisplayName() {
        return displayName;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

The two annotations play two independent roles:

| Annotation | Role in the example |
| --- | --- |
| `@PersistenceCreator` | Marks the creator used to instantiate the object by infrastructure that supports it |
| `@ConstructorProperties` | Provides the property names corresponding to the constructor's arguments |

A constructor selected via `@PersistenceCreator` still needs a way to supply names when its binding path relies on names. Conversely, placing `@ConstructorProperties` does not resolve all ambiguities between creators.

### 5.3. Do Not Apply This Annotation to a Static Factory Method

`@ConstructorProperties` is meant for constructors. Do not move it onto a static factory method and expect the same effect.

If you select a static factory as the persistence creator, use a supported mechanism to provide metadata for the factory's parameters, such as retaining Java parameter names with `-parameters`, along with the creator rules of the version and module in use.

### 5.4. Note on the Java Module System

In a JDK with the module system, `java.beans.ConstructorProperties` belongs to the `java.desktop` module. If a project declares a named module and needs this annotation, the module configuration must allow access to that package; declaring `requires java.desktop;` is the usual approach in that case.

This point relates to Java module compilation and distribution; it does not mean the application must have a graphical user interface.

## 6. Java Property Names Differing from Storage Names

Suppose an object has the Java property:

```java
private final String displayName;
```

while the store module maps it to the name `display_name` in a table or document. The conceptual flow is:

```text
Storage name display_name
        |
        | store module mapping and conversion
        v
Persistent property displayName
        |
        | property-name-based constructor binding
        v
Constructor argument displayName
```

Therefore, a typical annotation list still uses the Java property name:

```java
@ConstructorProperties({"sku", "displayName", "quantity"})
```

Do not change it to `"display_name"` just because the external column or field name contains an underscore. Names in the annotation must correspond to the persistent property the infrastructure uses to supply values, rather than automatically adopting every physical datastore name.

Storage name mapping annotations are module-dependent. For example, Spring Data MongoDB's `@Field` annotation and Spring Data Relational's `@Column` annotation belong to different mapping systems. Do not confuse them with an identically named annotation in JPA and expect every module to interpret them the same way.

This relationship also explains why renaming a Java field or getter can break constructor binding even when the external schema has not changed. The storage name mapping is still right, yet the property-name and argument-name contract no longer matches.

## 7. Inspecting Metadata Yourself with Java Reflection

You can inspect constructor metadata with a short Java snippet. The following example looks up `StockItem`'s three-parameter constructor:

```java
import java.beans.ConstructorProperties;
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;
import java.util.Arrays;

public class ConstructorMetadataExample {

    public static void main(String[] args) throws Exception {
        Constructor<StockItem> constructor = StockItem.class.getDeclaredConstructor(
                String.class,
                String.class,
                int.class
        );

        for (Parameter parameter : constructor.getParameters()) {
            System.out.printf(
                    "%s namePresent=%s%n",
                    parameter.getName(),
                    parameter.isNamePresent()
            );
        }

        ConstructorProperties properties = constructor.getAnnotation(
                ConstructorProperties.class
        );

        System.out.println(
                properties == null
                        ? "ConstructorProperties: absent"
                        : "ConstructorProperties: " + Arrays.toString(properties.value())
        );
    }
}
```

For a regular Java class and the constructor in the example, you can compare:

| Configuration or metadata | `Parameter.getName()` | `isNamePresent()` | `@ConstructorProperties` |
| --- | --- | --- | --- |
| No retained names, no annotation | Typically `arg0`, `arg1`, `arg2` | `false` | Absent |
| With `-parameters`, no annotation | `sku`, `displayName`, `quantity` | `true` | Absent |
| No retained names, with annotation | May still be `arg0`, `arg1`, `arg2` | `false` | Has list of property names |
| Both present, consistent names | Declared parameter names | `true` | Has list of property names |

The key observation is that the two metadata channels are independent. If the annotation exists while `isNamePresent()` is `false`, do not conclude the annotation has no effect. Reflection still reads the annotation; frameworks that support it leverage that source of information.

Conversely, seeing `isNamePresent()` equal `true` only proves formal parameter names exist—it does not prove those names match persistent properties. A constructor with parameters `a`, `b`, `c` compiled with `-parameters` faithfully retains those meaningless mapping names.

## 8. Common Parameter Name Mistakes

### 8.1. Names Exist but Do Not Match Properties

```java
public StockItem(String productCode, String label, int amount) {
    this.sku = productCode;
    this.displayName = label;
    this.quantity = amount;
}
```

Enabling `-parameters` preserves `productCode`, `label`, and `amount`. It does not analyze the constructor body to infer that these three names are assigned to `sku`, `displayName`, and `quantity`.

If name-based binding is used and no other declaration mechanism exists, this is still a mismatched contract. You can rename the parameters consistently, or supply a matching `@ConstructorProperties` list for the constructor.

### 8.2. Conflicting Metadata After Refactoring

If a class has both retained parameter names and `@ConstructorProperties`, keep them consistent with the properties. Do not design assuming the framework "will probably prioritize the source I want" when the two sources give different names.

Renaming a property requires checking at least:

- The actual field or property of the domain.
- Parameters of the creator used for persistence.
- Name strings inside `@ConstructorProperties`, if present.
- Storage name mappings and related projection or query contracts.

Strings inside annotations are not always updated by IDEs the way typed Java references are. Testing object rehydration helps catch missed spots.

### 8.3. Thinking Correct Names Solve Null Data

Correct parameter names only identify the source of each value. If `quantity` is primitive `int` while source data is `null`, conversion and the module's default-value policy still apply.

Similarly, if the constructor rejects `quantity < 0`, reading legacy data with a negative value can still fail even when names and types are declared accurately. Do not try to fix data errors by editing parameter name annotations.

### 8.4. Generated Constructors Without Expected Metadata

For code generated by tools or annotation processors, do not assume an annotation in source code makes the generated constructor carry all desired metadata.

Inspect the actual generated constructor and compiled artifact. If choosing the `-parameters` strategy, the flag must apply to the compilation task producing that class file. If choosing `@ConstructorProperties`, confirm the annotation is actually present on the constructor being used.

## 9. Records, Kotlin, and Projections Must Be Distinguished

### 9.1. Java Records

Java records have record components and a corresponding canonical constructor. For a canonical constructor generated or compiled by `javac`, parameter names correspond to record component names; do not mechanically conclude that every record compiled without `-parameters` loses its names like an ordinary POJO.

Example:

```java
public record StockItem(String sku, String displayName, int quantity) {
}
```

Even so, the infrastructure in use must support records and appropriate creator selection. If a record adds extra constructors or validation logic, examine those rules instead of treating records as a way to bypass all mapping issues.

### 9.2. Kotlin Source Code

Kotlin has its own metadata and support mechanisms in Spring Data. The Java compiler's `-parameters` flag does not replace full Kotlin compiler configuration or the dependencies needed for the framework's Kotlin support.

When an application mixes Java and Kotlin, identify which language produces each domain class and which metadata source the framework reads. Do not generalize from a Java POJO result to every Kotlin data class.

### 9.3. Class-Based Projections and DTOs

Constructor parameter names may also be involved in creating DTOs or determining properties to fetch for class-based projections. Yet the DTO creation path also depends on query type and module: derived queries, JPQL constructor expressions, native queries, and document mappings do not share a single contract.

Enabling `-parameters` does not automatically fix alias names, argument order in a constructor expression, or an incorrect result mapping. First identify which API creates the DTO and whether it requires name-based or positional mapping.

## 10. Commons Scope and Store Boundaries

The examples in this article describe principles of mapping mechanisms that support constructor binding in Spring Data. Do not use them to claim every repository creates entities through the exact same pipeline.

| Context | Accurate reading of parameter names' role |
| --- | --- |
| Store using mapping supporting Spring Data persistence creators | Parameter names or constructor metadata can be direct inputs for binding |
| Entity created and managed by a JPA provider | Must follow entity rules and the JPA provider's instantiation mechanism; do not treat `@ConstructorProperties` as replacing JPA requirements |
| Class-based projection or DTO from a query | Check the specific contract of the query API and module |
| Custom fragment calling `new StockItem(...)` | Application code supplies arguments directly; reflection metadata does not reorder written arguments |

For example, if a repository fragment directly calls:

```java
return new StockItem(sku, displayName, quantity);
```

Java passes arguments according to the written call. `@ConstructorProperties` does not intercept this `new` expression to swap arguments.

Also do not confuse domain object constructor parameter names with repository method parameter names. `@Param` used in certain query mechanisms is not an annotation placed on constructors to solve the materialization process discussed here.

## 11. Choosing a Strategy and Verifying at the Right Level

For Java code controlled by your project, retaining parameter names with `-parameters` is often convenient because the naming contract sits directly in the constructor declaration. When explicit names are needed for a constructor, `@ConstructorProperties` is an option leveraged by supporting mapping mechanisms.

Using both simultaneously on every class is not necessary. What matters is ensuring the chosen creator has a valid metadata source, aligns with persistent properties, and remains present in the deployed artifact.

Two complementary verification levels exist:

1. **Class metadata check:** reflection shows whether parameter names are retained and whether the annotation is present.
2. **Actual mapping check:** read data through the module's converter or repository and confirm the object is restored accurately.

The first level does not prove the entire mapping is correct. The second level catches wrong property names, wrong store configuration, wrong conversions, or a constructor that was not the chosen creator.

A meaningful test case uses two distinct strings:

```text
sku         = "SKU-ALPHA"
displayName = "Display Name BETA"
quantity    = 7
```

After reading the object through the real mapping path, assert:

```java
assertEquals("SKU-ALPHA", item.getSku());
assertEquals("Display Name BETA", item.getDisplayName());
assertEquals(7, item.getQuantity());
```

This is an assertion idea for use with the project's test framework. If the two string values were identical, an argument-swap bug would be hard to detect. Calling `new StockItem(...)` directly would not verify framework constructor binding.

## 12. Diagnosing Object Creation Failures

Follow this sequence of questions:

1. **Who is creating the object?** Commons mapping, a store converter, a JPA provider, a query DTO mechanism, or `new` code in a fragment?
2. **Which creator is selected?** Is it using the expected constructor? Does it need to be specified via a supported creator mechanism?
3. **Where do names come from?** `-parameters` metadata, `@ConstructorProperties`, record metadata, or another language mechanism?
4. **Do names match persistent properties?** Distinguish `displayName` from storage name `display_name` and from a parameter name like `label`.
5. **Are the count and order correct?** Pay special attention to same-typed parameters that can be misassigned without a type error.
6. **Is the artifact right?** Is the running class actually compiled with the intended configuration?
7. **Are values and types valid?** Once metadata is resolved, nulls, conversions, and constructor invariants still matter.

Specific error messages may vary across versions and modules. You do not have to wait for one fixed error string before inspecting metadata; directly observing the creator and loaded class usually narrows the issue down faster.

## 13. Hands-On Exercise

In a project using a module that supports constructor mapping:

1. Create the immutable `StockItem` class with two `String` properties and one `int` property as in the example.
2. Observe constructor metadata in a variant built without parameter name retention and without `@ConstructorProperties`.
3. Enable parameter name retention for the specific module compiling the class, rebuild the artifact, and compare `getName()` and `isNamePresent()`.
4. Create a variant using only `@ConstructorProperties`; confirm the annotation supplies the name list even when reflection reports formal parameter names as absent.
5. Swap the order of the two `String` parameters while keeping the old annotation, then use distinct data values to spot the binding error; afterward, align the metadata consistently.
6. If the store uses storage name `display_name`, keep the logical property name `displayName` in the constructor contract and verify the full read cycle.

The expected outcome is being able to distinguish **creator selection**, **parameter name provision**, and **store value mapping**. `-parameters` and `@ConstructorProperties` solve the naming part; correctness of the final object still depends on the domain contract and the actual object creation path.
