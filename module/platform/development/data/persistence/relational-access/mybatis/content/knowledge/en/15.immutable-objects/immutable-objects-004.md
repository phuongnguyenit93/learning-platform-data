# Impact of Parameter Name Information During Compilation

## 1. Names in Source Code Are Not Guaranteed to Exist in `.class` Files

When writing an immutable read model, we usually name constructor arguments after their domain meaning:

```java
public AccountView(Long accountId, String displayName, String email) {
    // Assign values to corresponding fields.
}
```

MyBatis operates on compiled classes. If the mapping mechanism needs to know the names `accountId`, `displayName`, or `email`, those names must be provided in a way MyBatis can read. Seeing clean names in a `.java` file does not guarantee that Java reflection will return those exact names at runtime.

For a regular Java class compiled with `javac`, the `-parameters` flag stores formal parameter name metadata in the `.class` file. Without this metadata, Java reflection typically returns synthetic names such as `arg0`, `arg1`, `arg2` and reports that the real names are not present.

This directly affects MyBatis when:

- Using `name` in `<idArg>` or `<arg>` elements to identify constructor arguments.
- Using name-based constructor auto-mapping mode.
- Relying on actual parameter names of Mapper methods for SQL expressions.

The mechanisms above all relate to names but belong to different processing paths. This lesson focuses on the result object's constructor and compares Mapper methods only where necessary.

## 2. Separating Three Layers of Information

Consider the constructor:

```java
public AccountView(Long accountId, String displayName, String email)
```

We need to distinguish:

| Information | Example | Role |
| --- | --- | --- |
| Argument types and order | `Long`, `String`, `String` | Defines constructor signature and positional value passing |
| Argument names | `accountId`, `displayName`, `email` | Identifies argument meaning during name-based mapping |
| SQL result column labels | `account_id`, `display_name`, `email` | Source of values fetched from JDBC |

The `-parameters` flag affects argument name metadata. It does not change constructor order, does not change Java types, does not automatically fix SQL, and does not automatically add a `resultMap`.

A complete mapping contract must connect from the column label to the right argument:

```text
Column label account_id
    → declaration column="account_id"
    → argument named accountId
    → Long value passed into constructor
```

If XML maps by name but names in bytecode are lost, having the right SQL columns cannot compensate for the missing metadata.

## 3. Observing Metadata with Java Reflection

Suppose the following class is saved as `AccountView.java` in a practice directory:

```java
public final class AccountView {
    private final Long accountId;
    private final String displayName;
    private final String email;

    public AccountView(Long accountId, String displayName, String email) {
        this.accountId = accountId;
        this.displayName = displayName;
        this.email = email;
    }

    public Long getAccountId() {
        return accountId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }
}
```

The Java snippet below inspects that very constructor:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;

public class InspectConstructor {
    public static void main(String[] args) throws Exception {
        Constructor<AccountView> constructor =
            AccountView.class.getConstructor(
                Long.class, String.class, String.class);

        for (Parameter parameter : constructor.getParameters()) {
            System.out.printf(
                "%s | name=%s | present=%s%n",
                parameter.getType().getSimpleName(),
                parameter.getName(),
                parameter.isNamePresent());
        }
    }
}
```

Compile and run without `-parameters`:

```shell
javac -d out AccountView.java InspectConstructor.java
java -cp out InspectConstructor
```

With a standard Java class and `javac` under these conditions, the typical output is:

```text
Long | name=arg0 | present=false
String | name=arg1 | present=false
String | name=arg2 | present=false
```

Recompile the same classes with `-parameters`:

```shell
javac -parameters -d out AccountView.java InspectConstructor.java
java -cp out InspectConstructor
```

Expected output:

```text
Long | name=accountId | present=true
String | name=displayName | present=true
String | name=email | present=true
```

This is an example for learners to practice on their own. When diagnosing a real application, inspect the class loaded from the running artifact. A fresh `.class` file in a build directory does not help if the application is still loading an older JAR.

### Does Debug Information Replace `-parameters`?

Do not use the presence of debug information as proof that parameter names are ready for Java reflection. Local variable info and formal parameter metadata are different bytecode attributes. Enabling only `-g` is not a substitute for `-parameters` in the mechanism under consideration.

You can inspect the bytecode with:

```shell
javap -v -classpath out AccountView
```

Look for the `MethodParameters` entry of the corresponding constructor. For classes with multiple constructors, examine the exact constructor that the mapping will use.

## 4. Using Argument Names in `resultMap`

In a real application, place `AccountView` in the `example.mybatis.readmodel` package and keep the constructor:

```java
public AccountView(Long accountId, String displayName, String email) {
    this.accountId = accountId;
    this.displayName = displayName;
    this.email = email;
}
```

A name-based `resultMap` can be declared as:

```xml
<resultMap id="accountViewMap"
           type="example.mybatis.readmodel.AccountView"
           autoMapping="false">
    <constructor>
        <idArg name="accountId"
               column="account_id"
               javaType="java.lang.Long"/>
        <arg name="email"
             column="email"
             javaType="java.lang.String"/>
        <arg name="displayName"
             column="display_name"
             javaType="java.lang.String"/>
    </constructor>
</resultMap>

<select id="findAccountView" resultMap="accountViewMap">
    SELECT id AS account_id,
           display_name,
           email
    FROM account
    WHERE id = #{id}
</select>
```

Here, the two `<arg>` elements are written in the order `email` then `displayName`, while the constructor takes `displayName` then `email`. Declaring `name` allows MyBatis to match them to the corresponding argument names when name information can be validly resolved.

To rely on actual names preserved from source code, you need to:

1. Compile the class containing the constructor with `-parameters`.
2. Allow MyBatis to use actual parameter names via `useActualParamName`.
3. Keep the names in XML matching the constructor names exactly.
4. Keep the argument types and list matching the constructor to be selected.

The MyBatis configuration can state this explicitly:

```xml
<settings>
    <setting name="useActualParamName" value="true"/>
</settings>
```

`useActualParamName` does not generate metadata in bytecode. If a class has already been compiled without retaining names, enabling this setting at runtime cannot recover `displayName` from source code.

Likewise, enabling `-parameters` does not fix a misspelled XML name, such as `name="display_name"` when the constructor takes an argument named `displayName`. In explicit mapping, `name` is the Java argument name; `column` is the SQL column label. The two attributes have separate purposes.

## 5. Providing Names via `@Param` on Constructor Arguments

Another approach is declaring names directly with MyBatis's annotation:

```java
package example.mybatis.readmodel;

import org.apache.ibatis.annotations.Param;

public final class AccountView {
    private final Long accountId;
    private final String displayName;
    private final String email;

    public AccountView(
            @Param("accountId") Long accountId,
            @Param("displayName") String displayName,
            @Param("email") String email) {
        this.accountId = accountId;
        this.displayName = displayName;
        this.email = email;
    }

    public Long getAccountId() {
        return accountId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }
}
```

With constructor mapping that uses `name`, MyBatis can use the names declared via `@Param`. These names establish a clear contract with XML and do not depend on whether Java reflection retains source argument names.

However, `@Param` does not change the result of `Parameter.getName()`. Without actual-name metadata, reflection can still return `arg0`. MyBatis reads the annotation value through its own mechanism.

This also creates a design dependency: the model class imports a MyBatis annotation. If you want the model class to depend only on plain Java, you can prefer `-parameters` with a controlled build configuration, or use positional mapping when appropriate.

When using `@Param`, keep the annotation name and `name` in XML consistent. Renaming a Java variable while keeping `@Param("displayName")` can preserve the mapping contract; changing the annotation value requires reviewing the XML.

## 6. Distinguishing Explicit Mapping from Name-Based Auto-Mapping

These two situations are easy to lump together:

| Situation | How columns are matched to arguments |
| --- | --- |
| `<constructor>` with `<arg name="...">` | XML explicitly specifies `name`, `column`, and type for each argument |
| Name-based constructor auto-mapping | MyBatis automatically matches argument names to result columns according to settings |

MyBatis has the `argNameBasedConstructorAutoMapping` setting for the second situation. When this mode is enabled, argument names become key data during constructor auto-mapping:

```xml
<settings>
    <setting name="useActualParamName" value="true"/>
    <setting name="argNameBasedConstructorAutoMapping" value="true"/>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

For example, an argument `displayName` can be matched to the `display_name` column thanks to underscore-to-camel-case configuration in auto-mapping. The remaining conditions must still match, including the selected constructor and the columns it requires.

Enabling `argNameBasedConstructorAutoMapping` is not a requirement for an explicit `<constructor>` with `name` to work. With a `resultMap` already specifying `column="display_name"`, the column name no longer needs to be inferred from the argument.

If the application uses multiple constructors, add appropriate selection rules rather than assuming `-parameters` resolves ambiguity on its own. Name metadata supplies information; it does not replace the entire constructor selection contract.

## 7. Adding `-parameters` to the Build Pipeline

### 7.1. Gradle

In a Gradle project using the Java plugin, you can configure Java compilation tasks:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add('-parameters')
}
```

The configuration must apply to the module that actually contains `AccountView`. If the model resides in a separate library, configuring only the Spring Boot module that calls the Mapper will not alter that library's bytecode.

For multi-module projects, manage compiler conventions in a shared place and verify that modules apply them. Do not infer from a parent-level setting that every artifact has been recompiled.

### 7.2. Maven

With a Maven Compiler Plugin supporting this option, the relevant configuration can be written as:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

The plugin version should be explicitly managed in the project's build configuration. The snippet above only shows enabling parameter name retention.

### 7.3. Recompile Classes and Use the Right Artifact

After adding the flag, existing `.class` files do not automatically gain the new metadata. The troubleshooting procedure must ensure:

- The class containing the constructor is recompiled.
- The packaged JAR contains the newly produced `.class` version.
- The deployed application uses that exact JAR.
- No other version of the class shadows it on the classpath.

If the IDE and CI use two different build setups, one side may retain names while the other does not. Therefore, inspecting the artifact produced by the deployment pipeline is more valuable than only looking at IDE settings.

## 8. Renaming Parameters Can Be a Contract Change

Consider the original constructor:

```java
public AccountView(Long accountId, String displayName, String email)
```

After refactoring:

```java
public AccountView(Long id, String name, String email)
```

The signature by types is still `(Long, String, String)`. Many Java call sites invoking the constructor positionally continue to compile normally. Yet XML using `name="accountId"` and `name="displayName"` no longer matches the new source names if the application relies on actual-name metadata.

Thus, a change treated by the IDE as an internal variable rename can still affect mapped data. When using argument names as a contract, include them within the scope of refactoring review.

Conversely, if mapping is purely positional, renaming usually has no direct impact on argument matching. The risk of that approach lies in changing order, especially when two arguments share the same type.

| How arguments are identified | Changes to watch out for |
| --- | --- |
| Actual names from `-parameters` | Renaming constructor parameters, build changes, or bytecode processing |
| `@Param` values | Changing annotation values or corresponding XML |
| Position and type in explicit mapping | Changing argument order, types, or count |

Pick one clear approach and govern its contract. Avoid mixing assumptions without knowing which names are used at runtime.

## 9. Distinguishing from `@Param` on Mapper Methods

Example Mapper method:

```java
AccountView findById(@Param("id") Long accountId);
```

This annotation provides the name `id` for the input parameter of the SQL statement, such as `WHERE id = #{id}`. It does not provide names for the three constructor arguments of `AccountView`.

Conversely, `@Param("displayName")` on the constructor tells MyBatis how to identify the argument building the result object. It does not name the `#{id}` parameter in the query.

Within the same Mapper call flow, both may be present:

```text
Mapper method parameter
    → name used in #{...}
    → SQL and JDBC
    → result columns
    → constructor argument name
    → immutable Java object
```

When encountering an error, determine whether the failure is on the input path or the result-construction path before changing annotations.

## 10. Diagnostic Workflow When It Works on One Machine and Fails on Another

If the same source code works for name-based constructor mapping in only one environment, check in order:

1. Identify the class and constructor the application is actually using.
2. Inspect names via reflection, especially `isNamePresent()`.
3. Compare against the `.class` metadata inside the deployed artifact.
4. Check whether the build compiling that class enables `-parameters` or has appropriate `@Param` annotations.
5. Check `useActualParamName`, auto-mapping settings, and the actual XML.
6. Check whether packaging, obfuscation, or bytecode transformation steps preserve required metadata and annotations.
7. Compare names and types in XML against the current constructor.

| Symptom | Possibilities to check |
| --- | --- |
| Reflection returns `arg0`, `arg1` | Class was likely not compiled with name metadata, or metadata was stripped |
| Names are right yet XML still errors | `name`, argument types, or constructor selection does not match |
| Works in IDE, deployed JAR fails | Compiler config or artifacts differ between the two environments |
| Renaming a constructor variable breaks query | Source names are part of the mapping contract |
| Adding `@Param` on Mapper does not fix object creation | Annotation was placed on query parameter path while the error is in the result constructor |
| Auto-mapping enabled yet columns fail to match | Column names, argument names, and camel-case rules are inconsistent |

Do not bulk-fix by changing all XML names to `arg0`, `arg1`. Those synthetic names express no domain meaning and easily tie configuration to unstable compilation details. Explicitly choose a source of names or deliberately use positional mapping.

## 11. Pre-Use Self-Check

- Through which constructor does the result class receive data?
- Does the mapping identify arguments by position, actual-name metadata, or `@Param`?
- Which build pipeline compiles that class, and does it preserve the required information?
- Are `name` values in XML Java names, while `column` matches SQL column labels?
- If names are refactored or the build tool changes, which mapping parts need review?
- Has the deployed artifact been verified, or only the source code?

Parameter name information is part of the data a framework can use at runtime. When MyBatis relies on that information to create immutable objects, build compilation settings must be managed alongside constructors and SQL mappings.
