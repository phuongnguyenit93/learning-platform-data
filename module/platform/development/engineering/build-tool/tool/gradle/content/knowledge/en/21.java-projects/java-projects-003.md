# Java Library plugin and the boundary between api and implementation in Gradle

## 1. Scenario: which libraries should be "exposed" to consuming projects?

Suppose a team develops a **Java library** named `:library`. The library has a public API returning a `Greeting` object from module `:contracts`, while using a module `:engine` solely for internal execution inside a method. Project `:app` uses `:library` and needs to:

- Compile code that calls `:library`'s public methods and works with `Greeting`.
- Not accidentally import `Engine`, because that is an implementation detail the library wants freedom to change.
- Still have `:engine` on the runtime classpath when running the application so the internal method works.

If the library places all dependencies onto a single public classpath, consumers can end up depending on things that are not part of the API contract. Conversely, if the library hides even dependencies used in **public signatures**, consumers can hit compile errors such as "class file not found".

Gradle solves this with the **Java Library plugin** and two primary dependency scopes:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api(project(":contracts"))
    implementation(project(":engine"))
}
~~~

**Core rule:** `api` is for dependencies that **consumers need when compiling against the library's API**; `implementation` is for dependencies that **the library itself needs**, which consumers do not need in order to compile against its API. An `implementation` dependency **is still normally provided to the consumer at runtime**.

This lesson belongs to the **Java Projects** section of the Gradle Build Tool module, focusing directly on the boundary between `api` and `implementation`, identifying the ABI, classpaths, and project dependencies.

### After this lesson, you will be able to

1. Distinguish the `java` plugin from `java-library` and know when to use each.
2. Apply `api`/`implementation` accurately based on the **public binary interface** (ABI), rather than mechanically checking `import` statements.
3. Understand **producer** and **consumer** classpaths at compile and runtime.
4. Read `apiElements`/`runtimeElements`, `compileClasspath`/`runtimeClasspath`, and `extendsFrom` relationships.
5. Recognize `compileOnlyApi`, `compileOnly`, `runtimeOnly`, `annotationProcessor`, and `testImplementation`.
6. Run a complete **multi-module Java 17** project without downloading libraries from Maven Central to verify compile/runtime boundaries.
7. Perform an intentional misconfiguration experiment and explain the resulting compiler error accurately.
8. Read Gradle reports, compare with Groovy DSL, and inspect metadata when publishing a library.
9. Understand the benefits of a **smaller compile classpath**, incremental compilation/compile avoidance, and architecture that avoids dependency leakage.
10. Distinguish the `api`/`implementation` boundary from **Java access modifiers**, the Java Platform Module System, and security isolation.

## 2. Why is `java-library` different from `java`?

### 2.1. The `java` plugin

In an ordinary Java project:

~~~kotlin
plugins {
    id("java")
}

dependencies {
    implementation("org.example:internal-helper:1.0")
}
~~~

This is a **syntax illustration snippet** with hypothetical coordinates `org.example:internal-helper:1.0`; it is not a runnable project without a real repository and artifact.

The `java` plugin provides source sets, compilation tasks, `jar`, `test`, `build`, and standard configurations such as `implementation`, `compileOnly`, `runtimeOnly`, `compileClasspath`, and `runtimeClasspath`.

The `java` plugin fits many Java projects, but **does not create an `api` dependency bucket out of the box for a main library API**. If you write `api("...")` when only `java` is applied, the build may report that `api` is unrecognized because neither the Java Library plugin nor another plugin providing it is present.

### 2.2. The `java-library` plugin

~~~kotlin
plugins {
    id("java-library")
}
~~~

`java-library` **applies and extends** the capabilities of the `java` plugin. It adds the **API/implementation separation** model for libraries consumed by other projects, both in multi-project builds and when publishing external artifacts.

With `java-library`, you can declare:

~~~kotlin
dependencies {
    api("com.example:public-contract:1.0")
    implementation("com.example:private-engine:1.0")
}
~~~

The two coordinates in this example are purely illustrative and not assumed to exist. What matters is the **purpose of the dependency**:

- `api`: the library exposes certain types/capabilities in its API that the consumer's compiler needs.
- `implementation`: dependency used to build/implement the library, not needed for the consumer's compiler to understand the library's public signatures.

**Do not equate** "`api` = public class" and "`implementation` = private class". Those are **Gradle dependency configurations**; Java `public`/`private` are **access modifiers within Java**. The two layers are related, but they are not the same mechanism.

### 2.3. Which plugin should an application use?

An application project running `main` typically uses:

~~~kotlin
plugins {
    id("application")
}

application {
    mainClass.set("demo.app.Main")
}
~~~

The `application` plugin includes Java support and provides `run` and distribution tasks. An application **does not need** to apply `java-library` merely because it depends on a Java library.

If you create a module that is both a library with a public API and has its own entry point, clarify your goal first; do not add unnecessary plugins just to gain a single task. The runnable example in section 6 has `:library` using `java-library` and `:app` using `application`.

## 3. Rules for choosing `api` vs. `implementation`

A practical rule of thumb:

> A dependency needs `api` if **a type from that dependency appears in the binary API that consumers must compile against**. If it is used solely as an implementation detail, prefer `implementation`.

### 3.1. Cases requiring `api`

Typical cases:

- A type from the dependency is a **superclass** or **interface** that your public class extends/implements.
- A type from the dependency appears in a **public/protected method parameter**.
- A type from the dependency appears in a **public/protected method return type**.
- A type from the dependency appears in a **public field**.
- A type from the dependency is inside a **generic parameter** of a public method, e.g., `List<ExternalType>`.
- An annotation type from the dependency is exposed on the public API and must be understood by the consumer's compiler.
- Certain package-private signatures or compiler-visible metadata may also require the dependency on the compile classpath, depending on how `javac` reads class files.

Public API example:

~~~java
package demo.library;

import demo.contract.Greeting;

public final class PublicGreeter {
    public static Greeting createGreeting(String name) {
        return new Greeting(name);
    }
}
~~~

`Greeting` appears in the return type `public static Greeting ...`. A consumer trying to compile:

~~~java
Greeting value = PublicGreeter.createGreeting("Linh");
~~~

will need the `Greeting` class from `:contracts` on its compile classpath. Therefore, `:library` needs:

~~~kotlin
dependencies {
    api(project(":contracts"))
}
~~~

### 3.2. Cases normally using `implementation`

- A type is used only inside a **method body**.
- A dependency appears only in a **private field**/private method that does not affect the consumer compiler.
- The library is an internal adapter, parser, storage driver, or helper not exposed in API signatures.
- The implementation can be swapped while keeping the API stable.
- A framework is used inside the module, without consumers needing to reference those types when compiling.

Example:

~~~java
package demo.library;

import demo.contract.Greeting;
import demo.engine.Engine;

public final class PublicGreeter {
    public static String render(Greeting value) {
        return Engine.decorate(value.name());
    }
}
~~~

`Engine` is called only inside the **method body**, appearing in neither the public return type nor any parameter type. `:library` needs `Engine` to compile and run, whereas `:app`'s compiler does not necessarily need `Engine`. Proper declaration:

~~~kotlin
dependencies {
    api(project(":contracts"))
    implementation(project(":engine"))
}
~~~

**Practical principle:** Start with `implementation`, and promote to `api` only when there is evidence the consumer compiler needs a class from that dependency as part of the API. This keeps boundaries and classpaths leaner.

### 3.3. Do not decide based solely on import lines

A Java file contains:

~~~java
import demo.contract.Greeting;
import demo.engine.Engine;
~~~

**Both are imports**, yet that does not mean both must be `api`. Appearing in an import only proves **the library's own source** uses them. You must examine **public signatures, superclasses/interfaces, fields, generics, and compiler-visible annotations**.

Conversely, a type may be referenced by its fully-qualified name **without an import**:

~~~java
public demo.contract.Greeting greeting() {
    return new demo.contract.Greeting("Linh");
}
~~~

It is still in the public return type and therefore remains an API dependency.

### 3.4. Java visibility alone does not settle every edge case

Official Gradle documentation notes that while the ABI rule is a good guideline, **`javac` in certain cases needs a dependency class even if the type only appears in a private member**, for instance due to type annotations or complex overload resolution.

If the consumer compiler genuinely needs that class:

- Use `api` if the dependency is also needed at runtime.
- Use `compileOnlyApi` if the class is needed only to compile the consumer and should not be pulled into runtime.
- Consider **redesigning the API** to avoid leaking internal types or unwanted compiler metadata.

Do not "insist on keeping" `implementation` by ignoring `class file for ... not found` errors in consumers; be able to explain why the compiler needs that type.

## 4. Quick decision table

| How the dependency is used in `:library` | Usually right scope | Reason |
| --- | --- | --- |
| Public method returns `external.Type` | `api` | Consumer needs return type to compile |
| Public method takes `external.Type` | `api` | Parameter type is part of the API |
| Public class extends external superclass | `api` | Consumer needs to understand binary superclass |
| Public interface extends external interface | `api` | External interface is part of API contract |
| Public field has external type | `api` | Field type is exposed to compiler |
| Public method returns `List<external.Type>` | `api` | External type appears in generic signature |
| External type used only in method body | `implementation` | Not exposed in the ABI |
| Adapter helper used only in private logic | `implementation` | Implementation detail |
| Annotation needed by consumer compiler but provided at runtime elsewhere | `compileOnlyApi` | Needed by consumer compiler, brings no runtime artifact |
| API needs library at compile and runtime | `api` | Propagates to both compile and runtime of consumer |
| Library needed only to compile current module | `compileOnly` | Not exposed to consumers |
| Driver/implementation needed only at runtime, not compile | `runtimeOnly` | Runtime only |
| Annotation processor invoked during compilation | `annotationProcessor` | Separate processor classpath |
| Library used only for module's tests | `testImplementation` | Not a production dependency |

This table is a **selection guideline**; it does not replace test-compiling a real consumer or inspecting plugin-specific metadata/variants.

## 5. On which classpath does the boundary show up?

This is the most important point: `implementation` does **not** mean "the consumer never receives the dependency." It means **not exposed on the consumer compile classpath via the library's API variant**, while **still carried along when the consumer requests the runtime variant**.

### 5.1. Producer `:library` perspective

~~~text
:library

Dependency buckets:
    api                 -> :contracts
    implementation      -> :engine
                              |
                              + extends api

Resolvable configurations:
    compileClasspath    -> :contracts + :engine
    runtimeClasspath    -> :contracts + :engine (+ runtimeOnly if any)

Outgoing variants:
    apiElements         -> API-visible dependencies: :contracts
    runtimeElements     -> Runtime dependencies: :contracts + :engine
~~~

In the Java Library plugin, `implementation` extends `api`. That allows the library itself to compile against both API and implementation dependencies. However, `apiElements` extends only what must be exposed for **consumer compilation** (including `api` and `compileOnlyApi`), without automatically including pure `implementation` dependencies.

`runtimeElements` is wired to `implementation`/`runtimeOnly`, so the runtime graph includes `api` transitively via `implementation` along with the implementation dependencies actually needed at runtime.

### 5.2. Consumer `:app` perspective

`:app` has only **one project dependency declaration**:

~~~kotlin
dependencies {
    implementation(project(":library"))
}
~~~

Yet when Gradle resolves the two different usages, the results differ:

~~~text
:app compileClasspath --(needs java-api)--> :library apiElements
                                               |
                                               +-- :contracts
                                               (NO :engine unless via another path)

:app runtimeClasspath --(needs java-runtime)--> :library runtimeElements
                                                    |
                                                    +-- :contracts
                                                    +-- :engine
~~~

Why does this happen?

1. Consumer `compileClasspath` typically requests `org.gradle.usage=java-api`.
2. Consumer `runtimeClasspath` typically requests `org.gradle.usage=java-runtime`.
3. `:library` publishes `apiElements` and `runtimeElements` with matching attributes/capabilities.
4. Gradle selects a **compatible variant** for each need rather than merely matching configuration names.
5. The dependency declarations inside the selected variant determine the transitive graph branch.

**Important exception:** If the app adds a direct dependency or another path to `:engine`, `:engine` **can still appear** on `compileClasspath`. `:library`'s `implementation` boundary governs only the **dependency path exported by the library**, not a global ban across the entire graph.

### 5.3. Complete classpath table

| Declared scope at library | Library compile | Library runtime | Consumer compile | Consumer runtime |
| --- | --- | --- | --- | --- |
| `api` | Yes | Yes | **Yes** | Yes |
| `implementation` | Yes | Yes | **No via library API variant** | Yes |
| `compileOnly` | Yes | No | No | No |
| `compileOnlyApi` | Yes | No | **Yes** | No |
| `runtimeOnly` | No | Yes | No | Yes |
| `testImplementation` | In library tests | In library tests | No | No |
| `annotationProcessor` | Library processor classpath | Not automatically in runtime | No | No |

"Yes" here indicates the basic **dependency scope** relationship when plugin/metadata are valid; the final version/variant/artifact also depends on resolution and other dependency paths.

## 6. Complete Java 17 Lab: four projects, no Maven Central needed

We create a multi-project build with:

- `:contracts`: defines the `Greeting` type used in the public API.
- `:engine`: defines the `Engine` class used only inside a library method body.
- `:library`: `java-library` plugin; `api(project(":contracts"))`, `implementation(project(":engine"))`.
- `:app`: `application` plugin; only `implementation(project(":library"))`.

The example **has no external module dependencies**, so it can run offline once a suitable Gradle/JDK is installed. This is a self-contained Java 17 lab with no placeholder modules.

### 6.1. Directory tree

~~~text
java-library-boundary-lab/
├── settings.gradle.kts
├── contracts/
│   ├── build.gradle.kts
│   └── src/main/java/demo/contract/Greeting.java
├── engine/
│   ├── build.gradle.kts
│   └── src/main/java/demo/engine/Engine.java
├── library/
│   ├── build.gradle.kts
│   └── src/main/java/demo/library/PublicGreeter.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
~~~

The root project **does not need** a `build.gradle.kts` for this example; `settings.gradle.kts` is enough for Gradle to know the subprojects. If your project convention requires a root build script, you may add an empty file. Without a Wrapper yet, `./gradlew` is not available; see section 6.13.

### 6.2. settings.gradle.kts

~~~kotlin
rootProject.name = "java-library-boundary-lab"

include(":contracts", ":engine", ":library", ":app")
~~~

`include(...)` creates four Gradle project paths, not Java package declarations. Java packages are defined inside the `.java` files.

### 6.3. contracts/build.gradle.kts

~~~kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Module `:contracts` contains only a simple public record. The `java` plugin is enough for this module to be a Java project with outgoing API/runtime variants consumable by other projects. There is no need to add `java-library` if it has no dependencies to classify into API vs. implementation.

### 6.4. contracts/src/main/java/demo/contract/Greeting.java

~~~java
package demo.contract;

public record Greeting(String name) {
}
~~~

`record` is a Java feature matching Java 17. The public type `Greeting` will appear in the **return type and method parameter** of `PublicGreeter`. Hence `:contracts` is an **API dependency** of `:library`.

### 6.5. engine/build.gradle.kts

~~~kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

### 6.6. engine/src/main/java/demo/engine/Engine.java

~~~java
package demo.engine;

public final class Engine {
    private Engine() {
    }

    public static String decorate(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

Class `Engine` is declared `public` so source code in **module `:library`** can call it from another package. That **does not mean** consumer `:app` automatically has `:engine` on its compile classpath.

This is an important demonstration: **Java public access** and **Gradle API dependency exposure** belong to two separate layers.

### 6.7. library/build.gradle.kts — centerpiece of the lesson

~~~kotlin
plugins {
    id("java-library")
}

group = "demo.library"
version = "1.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    api(project(":contracts"))
    implementation(project(":engine"))
}
~~~

Explanation:

1. `java-library` creates the `api` bucket alongside `implementation`, plus API/runtime publication standards.
2. `api(project(":contracts"))` lets the consumer's compiler see the `Greeting` type through its dependency on the library.
3. `implementation(project(":engine"))` lets **the library itself compile and run** with Engine, while also carrying Engine into **consumer runtime** when the library is used.
4. The consumer's compiler **does not automatically receive Engine** via the library's `apiElements`.
5. `group` and `version` give the library's default capability/artifact coordinates recognizable names in reports; they do not affect `api` vs. `implementation` semantics.
6. There is no need to declare `repositories { mavenCentral() }` because dependencies here are **project dependencies within the same build**.

### 6.8. library/src/main/java/demo/library/PublicGreeter.java

~~~java
package demo.library;

import demo.contract.Greeting;
import demo.engine.Engine;

public final class PublicGreeter {
    private PublicGreeter() {
    }

    public static Greeting createGreeting(String name) {
        return new Greeting(name);
    }

    public static String render(Greeting greeting) {
        return Engine.decorate(greeting.name());
    }
}
~~~

Reading the public signatures:

- `public static Greeting createGreeting(String name)`: returns `Greeting` → `:contracts` is an **API dependency**.
- `public static String render(Greeting greeting)`: takes `Greeting` → `:contracts` remains an **API dependency**.
- `Engine.decorate(...)`: only inside the method body; `render`'s signature returns `String` → `:engine` is an **implementation dependency**.

If you remove `implementation(project(":engine"))`, the library itself fails to compile because `Engine` is missing from the library's own `compileClasspath`. If you change `api(project(":contracts"))` to `implementation(project(":contracts"))`, the library still compiles, yet the app loses the ability to compile code using `Greeting` as part of the public API. These two errors have **different root causes**.

### 6.9. app/build.gradle.kts

~~~kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":library"))
}

application {
    mainClass.set("demo.app.Main")
}
~~~

The app does not declare `:contracts` or `:engine` directly. It receives the proper transitive API dependency and runtime dependencies through `:library`'s variants.

### 6.10. app/src/main/java/demo/app/Main.java

~~~java
package demo.app;

import demo.contract.Greeting;
import demo.library.PublicGreeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        Greeting greeting = PublicGreeter.createGreeting("Linh");

        System.out.println(PublicGreeter.render(greeting));
        System.out.println("engine-on-runtime-classpath=" +
                (Main.class.getClassLoader()
                    .getResource("demo/engine/Engine.class") != null));
    }
}
~~~

This is **runnable** Java 17. App source imports `Greeting` and `PublicGreeter`, **without importing Engine**. The `getResource(...)` check uses the runtime classloader to see whether `Engine.class` is present; it does not prove that the app can import Engine at compile time.

### 6.11. Running the application via Gradle

From the root directory:

~~~bash
gradle --quiet :app:run
~~~

**Exact stdout of the Java code**, with the four modules as above:

~~~text
Hello, Linh!
engine-on-runtime-classpath=true
~~~

Explanation:

- The app compiles seeing `Greeting` because `:library` exposes `:contracts` via `apiElements`.
- The app compiles seeing `PublicGreeter` via the `:library` project dependency.
- The library compiles seeing `Engine` via `implementation(project(":engine"))`.
- During `:app:run`, the Java runtime classpath contains `:library`, `:contracts`, and `:engine` via the runtime variant; hence `Engine.class` is present and `render` works.
- There are no external network dependencies in this sample project; if the build does not run, check Gradle/JDK, file/package names, and settings.

Full commands when you do not need only Java stdout:

~~~bash
gradle :app:compileJava
gradle :app:run
gradle :app:build
~~~

These commands may print `UP-TO-DATE`, `NO-SOURCE`, or Gradle logs depending on version/environment. Only the two lines above are **fixed stdout from the program**.

### 6.12. Checking artifacts/distribution

The `application` plugin also provides:

~~~bash
gradle :app:installDist
~~~

The distribution is typically placed at `app/build/install/app` with launch scripts in `bin/`. On macOS/Linux:

~~~bash
./app/build/install/app/bin/app
~~~

On Windows PowerShell/cmd, the corresponding script is `app\build\install\app\bin\app.bat`.

The distribution created by the Application plugin carries the required runtime dependencies, typically in the `lib/` directory. If the app runs correctly via Gradle yet the distribution fails, inspect the distribution/classpath contents and the project's packaging rules; do not assume the app's JAR alone is enough for all dependencies.

### 6.13. Using the Gradle Wrapper properly

If the project has `gradlew`/`gradlew.bat`, prefer:

~~~bash
# macOS/Linux
./gradlew --quiet :app:run
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

Windows:

~~~bat
gradlew.bat --quiet :app:run
gradlew.bat :app:dependencies --configuration compileClasspath
gradlew.bat :app:dependencies --configuration runtimeClasspath
~~~

If a new project does not yet have a Wrapper, use an appropriate installed Gradle to run `gradle wrapper`. The build requires a discoverable JDK 17 toolchain or configured provisioning mechanism; `java { toolchain... }` does not guarantee the machine already has JDK 17 installed.

## 7. Verifying the boundary with dependency graph reports

### 7.1. Consumer compileClasspath

~~~bash
gradle :app:dependencies --configuration compileClasspath
~~~

In the sample project, the tree simplifies conceptually to:

~~~text
compileClasspath
\--- project :library
     \--- project :contracts
~~~

This snippet **is not fixed verbatim stdout**; Gradle may print markers, variant details, or different indentation depending on version. What to verify: `:contracts` is a transitive dependency when compiling the app, while **`:engine` is not on the API path exported by the library**.

### 7.2. Consumer runtimeClasspath

~~~bash
gradle :app:dependencies --configuration runtimeClasspath
~~~

Simplified diagram:

~~~text
runtimeClasspath
\--- project :library
     +--- project :contracts
     \--- project :engine
~~~

At runtime, the library needs `Engine` to execute `render`, so `:engine` appears. At the same time, `:contracts` is still present because the `Greeting` record is referenced at runtime.

**Do not infer** that all `implementation` dependencies of a library are completely removed from consumers. That is the single most common misconception in this lesson.

### 7.3. Producer outgoingVariants

~~~bash
gradle :library:outgoingVariants --variant apiElements
gradle :library:outgoingVariants --variant runtimeElements
~~~

You will see attributes/capabilities/artifacts of the published variants, for example:

~~~text
Variant apiElements:
  org.gradle.usage = java-api

Variant runtimeElements:
  org.gradle.usage = java-runtime
~~~

This is an **illustrative excerpt**. The actual report may show category, JVM version, library elements, artifacts, and secondary variants (classes/resources). It is not a simple listing of every dependency if you read only the `Attributes` lines.

### 7.4. Consumer resolvableConfigurations

~~~bash
gradle :app:resolvableConfigurations --configuration compileClasspath
gradle :app:resolvableConfigurations --configuration runtimeClasspath
~~~

Look for:

- `compileClasspath`: requests Usage `java-api`; extends `compileOnly` and `implementation` of **app**.
- `runtimeClasspath`: requests Usage `java-runtime`; extends `runtimeOnly` and `implementation` of **app**.

**Note:** `app:implementation` is a declaration for `project(":library")`. It **is not** `library:implementation`. The two projects have separate configurations; Gradle selects a producer variant across the project dependency.

### 7.5. dependencyInsight to see the actual selection

~~~bash
gradle :app:dependencyInsight --dependency library --configuration compileClasspath
gradle :app:dependencyInsight --dependency library --configuration runtimeClasspath
~~~

Depending on Gradle version, `dependencyInsight` can display the selected variant and a table of requested/provided attributes; `--all-variants` provides additional information when supported:

~~~bash
gradle :app:dependencyInsight --dependency library --configuration compileClasspath --all-variants
~~~

Compare `java-api` vs. `java-runtime` and the other attributes. These reports explain **which variant was chosen**, not merely which modules exist in the graph.

## 8. Intentional experiment: changing `api` to `implementation` and observing the error

This experiment **deliberately breaks compilation**; it is not the final state to keep.

In `library/build.gradle.kts`, change:

~~~kotlin
dependencies {
    api(project(":contracts"))
    implementation(project(":engine"))
}
~~~

to:

~~~kotlin
dependencies {
    implementation(project(":contracts"))
    implementation(project(":engine"))
}
~~~

`:library` itself can still compile: it has both `Greeting` and `Engine` on its `compileClasspath`. However, `:app` uses `Greeting` in its source and via `PublicGreeter`'s API.

Run a clean build of the app:

~~~bash
gradle :app:clean :app:compileJava
~~~

Under the condition that the app depends only on `:library` as in the sample project, the compiler may report errors like:

~~~text
package demo.contract does not exist
cannot find symbol: class Greeting
class file for demo.contract.Greeting not found
~~~

**These are representative error messages, not the complete fixed stdout** of `javac`. The root issue is that `:contracts` is no longer exposed via `:library`'s compile variant, even though the library by itself still compiles cleanly.

### 8.1. The right fix

Restore:

~~~kotlin
dependencies {
    api(project(":contracts"))
    implementation(project(":engine"))
}
~~~

Then re-run:

~~~bash
gradle :app:compileJava
gradle --quiet :app:run
~~~

The app returns to a valid state. Do not "patch" it by mechanically adding `implementation(project(":contracts"))` to every consumer when `Greeting` genuinely belongs to **the library's public API**.

### 8.2. When is adding directly to the consumer appropriate?

If the application has a **direct business relationship** with `:contracts` independent of the library, declaring `implementation(project(":contracts"))` in the app makes sense. But if every consumer of the library needs `Greeting` just to call public methods, the responsibility to **expose the dependency in the API** belongs to the library.

Design principle: **Producers accurately describe their API contract; consumers declare their own genuine dependencies.** Do not turn a missing `api` declaration into technical debt scattered across dozens of projects.

## 9. Reverse experiment: is putting Engine into `api` good?

Suppose you switch to:

~~~kotlin
dependencies {
    api(project(":contracts"))
    api(project(":engine"))
}
~~~

This may still be valid Gradle configuration, yet it **places `:engine` on the app's compile classpath**, allowing consumers to import:

~~~java
import demo.engine.Engine;
~~~

and compile code using `Engine` even though the library **does not define Engine as part of its public API contract**.

Consequences:

- Consumers easily come to depend on implementation details.
- Replacing Engine with a different implementation becomes a breaking change for consumers that happened to use it.
- Compile classpaths bloat, increasing the likelihood of dependency conflicts.
- Every ABI change in Engine can increase the number of downstream projects needing recompilation consideration.
- It may not break functionality today, yet architectural boundaries deteriorate.

**Do not** throw every internal library into `api` "just to avoid compile errors." Promote to `api` only when the public contract or consumer compiler **genuinely requires it**.

### 9.1. Intentionally importing Engine from the app while it stays `implementation`

If you keep the **correct** configuration from section 6, then add to `app/src/main/java/demo/app/Main.java`:

~~~java
// Deliberately erroneous snippet; DO NOT put into the runnable project in section 6.
import demo.engine.Engine;
~~~

and call `Engine.decorate(...)` in `main`, `:app:compileJava` may report:

~~~text
package demo.engine does not exist
cannot find symbol: variable Engine
~~~

When running via `:app:run`, the original code still finds `Engine.class` **at runtime**. There is no contradiction between these two facts: **compile classpath differs from runtime classpath**.

If the app **intentionally needs** to use Engine directly, it can declare `implementation(project(":engine"))` itself. Engine will then be on the compile classpath via **a separate direct path**, not because `:library` changed its API exposure policy.

### 9.2. `implementation` is not a security sandbox

Engine can still exist on the app's runtime classpath. An app author can intentionally add a direct dependency, reflection, or class-loading mechanisms to access the class. Thus `implementation` **is not an access-control security boundary**, does not prevent users from reading JARs, and does not replace Java visibility, JPMS exports, code signing, or system permissions.

It is a **compile-time/variant-metadata dependency management contract**, preventing accidental coupling and aiding maintainability.

## 10. Standalone testing with `javac`/`java`, without Gradle

This is a good way to see the **two distinct classpaths** clearly. All Java files are fully defined in section 6.

### 10.1. macOS/Linux

~~~bash
mkdir -p out/contracts out/engine out/library out/app

javac -d out/contracts \
  contracts/src/main/java/demo/contract/Greeting.java

javac -d out/engine \
  engine/src/main/java/demo/engine/Engine.java

javac -cp "out/contracts:out/engine" -d out/library \
  library/src/main/java/demo/library/PublicGreeter.java

# The consumer compiler does NOT receive out/engine.
javac -cp "out/contracts:out/library" -d out/app \
  app/src/main/java/demo/app/Main.java

# The consumer runtime DOES receive out/engine.
java -cp "out/app:out/library:out/contracts:out/engine" demo.app.Main
~~~

Stdout:

~~~text
Hello, Linh!
engine-on-runtime-classpath=true
~~~

Key takeaway: the app compiler does not need `out/engine` to compile `Main`, yet running `PublicGreeter.render(...)` needs `Engine` on the runtime classpath.

### 10.2. Windows PowerShell/cmd

~~~bat
mkdir out\contracts
mkdir out\engine
mkdir out\library
mkdir out\app

javac -d out\contracts contracts\src\main\java\demo\contract\Greeting.java
javac -d out\engine engine\src\main\java\demo\engine\Engine.java

javac -cp "out\contracts;out\engine" -d out\library library\src\main\java\demo\library\PublicGreeter.java
javac -cp "out\contracts;out\library" -d out\app app\src\main\java\demo\app\Main.java

java -cp "out\app;out\library;out\contracts;out\engine" demo.app.Main
~~~

On Windows, classpath entries use `;`; on Unix they use `:`. If the `out` directory already holds stale files from another run, start in a clean workspace or clean up only the output directory created by this experiment.

### 10.3. What do these `javac`/`java` commands prove?

- They prove the Java files have valid packages/classes and the Java 17 code runs.
- They prove the consumer compiler **does not need** Engine in this example.
- They prove runtime **does need** Engine because the library implementation calls it.

However, they **do not by themselves prove** that Gradle configured `apiElements`/`runtimeElements` correctly. To verify Gradle variant selection, run `:app:dependencies`/`dependencyInsight` together with `:app:run` as in section 7.

## 11. Groovy DSL equivalent

If you use `build.gradle` instead of `build.gradle.kts`, the `api`/`implementation` logic is unchanged. These are **replacement versions** of the scripts in section 6; do not keep both DSL scripts for the same purpose in a project.

### 11.1. settings.gradle

~~~groovy
rootProject.name = 'java-library-boundary-lab'
include ':contracts', ':engine', ':library', ':app'
~~~

### 11.2. contracts/build.gradle and engine/build.gradle

Both modules can use:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

### 11.3. library/build.gradle

~~~groovy
plugins {
    id 'java-library'
}

group = 'demo.library'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    api project(':contracts')
    implementation project(':engine')
}
~~~

### 11.4. app/build.gradle

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':library')
}

application {
    mainClass = 'demo.app.Main'
}
~~~

Keep the same four Java files from section 6. The result of `gradle --quiet :app:run` remains:

~~~text
Hello, Linh!
engine-on-runtime-classpath=true
~~~

Kotlin DSL requires `api(project(":contracts"))`, whereas Groovy allows `api project(':contracts')`. Both call into the same dependency configurations created by the Java Library plugin.

## 12. `apiElements`, `runtimeElements`, and `extendsFrom`

### 12.1. Why not resolve `api` directly?

`api` and `implementation` are **declarable dependency scopes**. They are places to put dependency declarations, not configurations meant for fetching classpath files. Gradle separates roles:

| Role | Examples | Purpose |
| --- | --- | --- |
| Declarable | `api`, `implementation`, `runtimeOnly` | Declare dependencies |
| Resolvable | `compileClasspath`, `runtimeClasspath` | Resolve artifacts/variants for tasks |
| Consumable | `apiElements`, `runtimeElements` | Expose variants to consumers |

Do not call `configurations.getByName("api").files` to "inspect dependencies": a modern declarable scope is not a valid configuration for direct resolution.

### 12.2. Typical Java Library inheritance relationships

~~~text
api
  |
  v
implementation ----------> compileClasspath
  |                             ^
  |                             |
  +--------------------> runtimeClasspath <--- runtimeOnly

api ---------------------> apiElements
compileOnlyApi ----------> apiElements

implementation ----------> runtimeElements
runtimeOnly -------------> runtimeElements
~~~

Read accurately:

- `implementation` **extends** dependency declarations from `api`.
- `compileClasspath` extends `compileOnly` and `implementation`.
- `runtimeClasspath` extends `runtimeOnly` and `implementation`.
- `apiElements` extends `api` and `compileOnlyApi`.
- `runtimeElements` extends `runtimeOnly` and `implementation`.
- `compileOnly` extends `compileOnlyApi`, so the library itself compiles with these types.

This diagram shows declaration inheritance relationships, **not a task execution DAG**. `extendsFrom` does not automatically copy attributes or declarable/resolvable/consumable roles.

### 12.3. Why use variants instead of depending on configuration names?

A compiling consumer typically requests Usage `java-api`; when running, it requests `java-runtime`. Producer `:library` publishes two variants with distinct attributes. Gradle selects via **variant-aware dependency resolution**, not by matching configuration names like `"compileClasspath"` against `"apiElements"`.

You also need to inspect `org.gradle.category`, `org.gradle.libraryelements`, `org.gradle.jvm.version`, and capabilities when resolving complex project dependencies. In basic examples, the Java ecosystem plugin configures these attributes so selection works naturally.

## 13. `compileOnlyApi`: API needed at compile time but not at runtime

The Java Library plugin provides `compileOnlyApi` for dependencies that **the consumer compiler needs**, yet **the consumer runtime does not need by contract**.

Typical examples:

- Annotation types needed by the compiler to read a public API, but supplied by the runtime environment or meaningful only at compile time.
- A type required by `javac` when analyzing class files where the dependency should not be supplied as a runtime dependency.
- Contracts already supplied by a platform/container under a clear policy.

Kotlin DSL:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    compileOnlyApi("org.example:provided-annotations:1.0")
}
~~~

This is an **illustrative snippet**; module `org.example:provided-annotations:1.0` is not guaranteed to exist and requires a suitable repository if using external dependencies.

Differences:

| Scope | Library compile | Consumer compile | Consumer runtime |
| --- | --- | --- | --- |
| `compileOnly` | Yes | No via API variant | No |
| `compileOnlyApi` | Yes | Yes | No |
| `api` | Yes | Yes | Yes |
| `implementation` | Yes | No via API variant | Yes |

### 13.1. Why not use `compileOnlyApi` for every API type?

If a public API genuinely uses a type required at runtime (such as `Greeting` in the example), `compileOnlyApi` is the **wrong** choice unless the runtime environment has a guaranteed provider. The app may compile yet fail at runtime with `NoClassDefFoundError`/`ClassNotFoundException`.

For `:contracts` containing `Greeting` and the app using the record, `api(project(":contracts"))` is the right choice in the sample project. Do not switch to `compileOnlyApi` merely to shrink the runtime graph.

### 13.2. Compilers may require seemingly private dependencies

Certain type annotation or overload resolution cases cause the compiler to require a class from a dependency you thought appeared only in private implementation. Gradle documentation acknowledges these cases.

Workflow:

1. Compile a **real consumer module** instead of compiling only the library.
2. Read the `class file for ... not found` error.
3. Identify where that class appears in the binary ABI/annotations/compiler metadata.
4. If runtime needs the class, use `api`; if compile-only and runtime is provided separately, consider `compileOnlyApi`.
5. If it is an unwanted leak, **redesign** the public API/annotations.
6. Test both compile and runtime to ensure no missing dependency is introduced.

## 14. `runtimeOnly`, `compileOnly`, `testImplementation`, and `annotationProcessor`

### 14.1. runtimeOnly

~~~kotlin
dependencies {
    runtimeOnly("org.example:database-driver:1.0")
}
~~~

This is illustrative syntax. Used for libraries needed only during execution (e.g., drivers loaded via `ServiceLoader`/reflection). It is **not automatically** on the module's `compileClasspath`, but participates in the runtime graph and can be published by the library through its runtime variant.

Do not use `runtimeOnly` for a type appearing in a method signature that the consumer compiler must know about.

### 14.2. compileOnly

~~~kotlin
dependencies {
    compileOnly("org.example:provided-api:1.0")
}
~~~

Intended for dependencies the library needs **only at compile time**, without exposing them to consumer compile/runtime via the API variant. Examples include APIs supplied by the environment/container by contract.

If consumers must also see the type in the library's public API, `compileOnly` may not suffice; see `compileOnlyApi`.

### 14.3. testImplementation

~~~kotlin
dependencies {
    testImplementation("org.example:test-tool:1.0")
}
~~~

This is strictly for testing this module, not part of the API or production runtime for consumers. Even though `:library` unit tests see `Engine` via main/test classpaths, that **does not prove** `:app` has Engine at compile time.

### 14.4. annotationProcessor

~~~kotlin
dependencies {
    annotationProcessor("org.example:code-generator:1.0")
}
~~~

Uses a separate processor classpath for build-time Java annotation processing. An annotation processor should not be put into `api` just because it helps generate source, unless a type from it **genuinely belongs to the API contract** — which is a separate concern.

The `org.example` coordinates in section 14 are all hypothetical and are not dependencies of the runnable project in section 6.

## 15. Performance impact: smaller compile classpath and compile avoidance

### 15.1. Why not put everything in `api`?

Every `api` dependency of a library can be pulled onto the compile classpath of many downstream consumers. A large project will:

- Compile with more JARs on the classpath.
- Increase the risk of coupling to types outside the public contract.
- Encounter more version conflicts/ambiguous APIs.
- Trigger extra recompilation when an API dependency changes.
- Make it harder for library users to know which dependencies are actually supported.

With `implementation`, the consumer compile classpath **does not have to** carry the library's implementation-only dependencies, reducing exposure to internal changes.

### 15.2. Incremental compilation / compile avoidance

Gradle can avoid recompiling consumers when an **implementation-only** dependency changes without changing the **binary ABI**, thanks to classpath snapshotting and compile avoidance in the Java ecosystem. This is a major advantage of `java-library` when a library is consumed by many projects.

Example:

~~~text
:app -> :library -> :engine

Change code inside Engine.decorate():
    "Hello, " + name + "!"
to:
    "Hi, " + name + "!"
~~~

Because **`:library`'s public signature has not changed**, `:app`'s compiler does not see a new API. Gradle **can** skip recompiling `:app` under suitable conditions. However, runtime outputs must reflect the new implementation, so `:engine` and runtime-related tasks are still built/packaged per the task graph.

**Do not claim recompilation will always be skipped:** Annotation processors, real ABI changes, custom task plugins, generated code, incremental state, or other project configurations may still require recompilation.

### 15.3. Changing the API has a different impact

If you change the signature:

~~~java
public static Greeting createGreeting(String name)
~~~

to an incompatible signature, downstream consumers calling the method may need source updates and recompilation. Promoting a dependency from `implementation` to `api` also alters consumer compile graphs/metadata. That is a library contract change requiring explicit testing and review.

## 16. Public API "leaking" implementation: bad example and how to handle it

Suppose in `:library` you add a public method:

~~~java
// Snippet illustrating a PublicGreeter edit; intentionally NOT kept in the runnable example.
public static demo.engine.Engine currentEngine() {
    return null;
}
~~~

Now `Engine` **appears in the public return type**, so from the compiler/ABI standpoint, `:engine` is no longer purely implementation-only.

You have three choices:

1. If library policy **intentionally exposes Engine as API**, switch the dependency to `api(project(":engine"))` and treat it as part of the compatibility contract.
2. If you want to keep Engine internal, **change the public API** to return a stable interface/DTO/contract belonging to the library or contracts module.
3. If the consumer compiler needs the type while runtime is provided by a container, consider `compileOnlyApi` **only if** runtime provisioning is guaranteed; this is not the default choice for an Engine that the library calls at runtime.

Refactoring direction example:

~~~java
// Conceptual Java API: expose only stable data/contracts.
public interface MessageRenderer {
    String render(String value);
}
~~~

The library can use Engine inside its implementation to implement `MessageRenderer`, while consumers know only the contract. This is a cleaner, more durable API design than exposing every internal helper of the library.

### 16.1. Generic signatures are also API

~~~java
// API signature demo; requires full type declarations and class context.
public java.util.List<demo.contract.Greeting> getGreetings();
~~~

`Greeting` appears in the generic return type, so `:contracts` remains an API dependency. Even though JVM type erasure makes the runtime descriptor contain only `List`, `javac` reads the generic `Signature` attribute from the class file for type checking.

### 16.2. Public annotations can leak dependencies

If an annotation from an external module appears on a public class/method or the compiler must inspect type annotations, consumers may need the annotation class. Choose `api` or `compileOnlyApi` depending on the **runtime contract**, rather than assuming all annotations are naturally implementation-only details.

## 17. Publishing a library: Gradle Module Metadata and Maven POM

### 17.1. In a multi-project build

When `:app` uses:

~~~kotlin
implementation(project(":library"))
~~~

Gradle knows producer `:library` and selects `apiElements`/`runtimeElements` via variant-aware resolution. This is the clearest showcase of `api` vs. `implementation`.

### 17.2. When publishing to a Maven repository

If the library uses `java-library` with `maven-publish`, Gradle can generate Gradle Module Metadata and a Maven POM describing the proper separation.

Example **illustrative publishing snippet**, not the complete configuration of the sample project:

~~~kotlin
import org.gradle.api.publish.maven.MavenPublication

plugins {
    id("java-library")
    id("maven-publish")
}

group = "demo.library"
version = "1.0"

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
~~~

Do not run `publish` in the main example because no publishing repository or credentials are configured. `from(components["java"])` uses the Java component with the proper variants.

In a Maven POM generated by the Gradle Java Library plugin, typically:

- `api` dependencies are represented in Maven **compile** scope.
- `implementation` dependencies are represented in Maven **runtime** scope.
- Gradle Module Metadata can express richer variant attributes/dependencies than a POM.

This helps Gradle or Maven consumers receive a more accurate compile/runtime graph, within the limits of the metadata format and how each tool interprets scopes.

### 17.3. Not every Maven POM keeps a clean boundary

Many Maven libraries do not separate dependencies used **to build the library itself** from dependencies needed **when compiling consumers**, putting too many libraries into Maven compile scope. If you depend on such an artifact, downstream compile classpaths may grow larger than desired even when **your own project** uses `java-library` correctly.

When upstream metadata is wrong, you may need component metadata rules or to switch to a version/library with accurate metadata. Do not expect `java-library` to automatically fix metadata of all external libraries.

### 17.4. Do not misuse `api` to "shorten the POM"

Scope separation must follow public ABI and runtime semantics, not a desire to shrink the POM. A public API using an external type declared only as `implementation` is wrong metadata; consumers may fail to compile. A library placing every implementation dependency into `api` might compile "easily", yet exposes an overly broad contract.

### 17.5. Version compatibility when upgrading dependencies

If a public API uses a type from dependency X, upgrading X's major version can alter **consumer source/binary compatibility**. With an implementation-only dependency, you generally have greater freedom to upgrade or swap it, provided the library preserves functionality and its ABI.

You must also watch for runtime transitive conflicts: a consumer may have another dependency on the same module, and Gradle resolves versions/variants across the entire graph. `implementation` does not automatically prevent runtime conflicts.

## 18. Java Platform Module System (JPMS) does not replace `api`/`implementation`

If you create `module-info.java` and use Java modules:

~~~java
// Conceptual example; requires actual modules with matching module names.
module demo.library {
    requires transitive demo.contracts;
    requires demo.engine;
    exports demo.library;
}
~~~

In JPMS:

- `exports` determines which packages are exposed by the Java module.
- `requires transitive` makes the dependency module transitively readable by consumers according to module relationships.
- `requires` expresses a direct module dependency; it does not automatically become `requires transitive`.

These directives are **Java module system metadata**, not Gradle `api`/`implementation` syntax. When using the module-path, you must keep **both model layers consistent**:

- A public dependency in the Java module graph may need `requires transitive`.
- The same dependency in Gradle may need `api`.
- Internal dependencies typically use `requires` and `implementation`.

The `module-info.java` snippet above is illustrative only; the runnable project in section 6 runs on the **classpath**, does not create JPMS modules, and needs no module descriptors. Do not add it to the lab project without also creating module names for `:contracts`/`:engine`.

## 19. Testing and verifying the library boundary

### 19.1. Test compilation from a real consumer

`testImplementation` of **:library** can see the library's implementation dependencies due to the Java plugin configuration hierarchy. Therefore, writing unit tests only inside the library can **fail to catch** a misdeclared API dependency.

A consumer test module like `:app` is far more valuable for detecting this issue:

1. Declare only `implementation(project(":library"))`.
2. Write source exercising the **public API**.
3. Compile `:app:compileJava`.
4. Ensure you do not declare `:contracts` directly just as a "patch".
5. Run `:app:run`/smoke tests to observe full runtime dependencies.
6. Compare `compileClasspath`/`runtimeClasspath` across scopes.

### 19.2. Testing published/consumer metadata

For published libraries, adding an integration test that consumes the artifact **as an external module** from a staging/local repository (not just a project dependency) can catch invalid POM/Module Metadata. Verify:

- Consumers can compile public signatures.
- Consumer runtime has the required implementation dependencies.
- Group/name/version coordinates and artifacts are correct.
- Unneeded internal dependencies are not automatically exposed at compile time.
- The public ABI does not accidentally contain missing types.

### 19.3. Inspecting packages and binary API

JDK `javap` helps inspect compiled signatures:

~~~bash
gradle :library:classes

# macOS/Linux (after compilation completes)
javap -public -classpath "library/build/classes/java/main:contracts/build/classes/java/main" demo.library.PublicGreeter
~~~

On Windows:

~~~bat
javap -public -classpath "library\build\classes\java\main;contracts\build\classes\java\main" demo.library.PublicGreeter
~~~

The output will show the library's two public methods using `Greeting` and `String`, with **no** `Engine` in the sample project's public signatures. This checks the **actual ABI**, unlike merely reading `import` lines in Java source.

Do not assume a fixed verbatim `javap` stdout because `javap` versions/formats vary. What to confirm is that methods creating/returning `Greeting` and `render` taking `Greeting` appear, and no public signature contains `Engine`.

## 20. Interpreting common errors

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Unresolved reference: api` or `Could not find method api()` | Project applies only `java` or a plugin that does not create `api` | Apply `java-library` on the **producer library** |
| `class file for ... not found` during consumer compile | Producer public ABI uses type, yet dependency is only `implementation` | Switch to `api`/`compileOnlyApi` or adjust API |
| Consumer compile sees Engine even though library uses `implementation` | Consumer has **another path** to Engine, direct dependency, or different metadata | Use `dependencies --configuration compileClasspath` to trace |
| Library compile cannot find Engine | Library did not declare `implementation(project(":engine"))` or wrong source/package | Declare the proper dependency and project path |
| App compile passes, runtime throws `NoClassDefFoundError` | Library needs dependency at runtime, but scope is wrong, excluded, or distribution lacks it | Inspect `runtimeClasspath`, use `implementation`/`runtimeOnly`, and check distribution |
| `No matching variant of project ...` | Wrong attributes/capabilities/JVM target or producer plugin | Inspect `outgoingVariants`/`resolvableConfigurations` and toolchains |
| `Cannot choose between variants` | Multiple compatible producer variants lack disambiguation | Inspect attributes/capabilities and matching rules |
| Downstream compiles run repeatedly | API/ABI changed, `api` overly broad, processors or classpath differences | Compare ABI, narrow `api`, check compile avoidance |
| Library tests pass yet app compile fails | Library tests see impl dependencies, not simulating consumer compile | Add a consumer integration build |
| Published consumer fails while project dependency works | Maven POM/Gradle Module Metadata differs from expectations | Test publication from a local/test repository |
| App compile lacks Engine, runtime sees Engine | **Correct behavior** of `implementation` | Do not "fix" if Engine is an implementation detail |
| External library exposes more compile dependencies than expected | Upstream Maven POM lists impl dependencies in compile scope | Inspect actual metadata; use constraints/rules/upstream fix |

### 20.1. Do not "fix" with arbitrary classpath hacks

When hitting a missing public type error during consumer compilation, do not manually add `files("path/to/internal.jar")` to compiler args or disable compile checks. Those mask the fact that **the library published an incorrect API contract**. Fix it properly at the producer and inspect the graph.

### 20.2. Do not use `api` to fix runtime-only errors

If a driver does not appear in public signatures and is only needed at runtime, `runtimeOnly` or `implementation` is the right direction. Putting it into `api` only inflates the compile graph without accurately representing the dependency.

### 20.3. Do not confuse module dependencies with source visibility

`api(project(":contracts"))` does not automatically turn every class in `:contracts` into a "guaranteed stable API." You still need package policies, public surface design, compatibility rules, and documentation. Gradle can make an artifact visible to the consumer compiler; **which types should be used** remains a library design responsibility.

## 21. Ten steps to design a Java library with a clean API boundary

1. **Identify real consumers.** Which Java modules use the library, what JVM target, and is it published to Maven?
2. **List public/protected signatures.** Superclasses, interfaces, method params/returns, fields, generics, annotations.
3. **Mark dependencies with types in the ABI.** These likely need `api` or `compileOnlyApi`.
4. **Mark dependencies used only in implementation.** Prefer `implementation`.
5. **Separate compile-only and runtime-only** when purposes genuinely differ; do not dump everything into `api`.
6. **Use `java-library` in producers**, and `application`/`java` in consumers as appropriate.
7. **Write a consumer test module depending solely on the library.** Let the compiler catch public API leaks.
8. **Inspect dependency graphs for both compile and runtime.** Use `:app:dependencies` and `dependencyInsight`.
9. **Test runtime/distribution and publication.** Do not merely compile the library.
10. **Review API changes and performance.** Avoid expanding `api` unnecessarily; document breaking/semver changes per project policy.

## 22. Exercises and answers

### Exercise 1. Choosing a scope for a public return type

A library has:

~~~java
public demo.contract.Greeting createGreeting(String name);
~~~

`Greeting` belongs to `:contracts`. Which scope in the producer?

**Answer:** `api(project(":contracts"))`, because the consumer compiler needs `Greeting` in the public return type and the module is also needed at runtime in the example.

### Exercise 2. Choosing a scope for an internal helper

A library calls:

~~~java
String result = demo.engine.Engine.decorate(name);
~~~

but only inside the body of a method returning `String`. Which scope?

**Answer:** `implementation(project(":engine"))`, because Engine is an implementation detail; the library needs it to compile/run, while consumer compilation does not need it exposed through the library API.

### Exercise 3. `java` or `java-library`?

A producer wants to write `api(project(":contracts"))` yet has only:

~~~kotlin
plugins {
    id("java")
}
~~~

**Answer:** Apply `id("java-library")` on the producer. The `java-library` plugin extends `java` and creates the `api` bucket for this purpose. The app does not need `java-library`.

### Exercise 4. Does the consumer see `implementation` at compile time?

`:app` has only `implementation(project(":library"))`. The library declares `implementation(project(":engine"))`. Can the app import Engine automatically?

**Answer:** Not through the library's API variant, assuming no other dependency path reaches Engine. If the app has its own direct `implementation(project(":engine"))`, the app compiler can see Engine via that path.

### Exercise 5. Does the consumer see Engine at runtime?

App code **does not import Engine**, yet calls `PublicGreeter.render(...)`, which uses Engine internally. Does Gradle include Engine on the runtime graph?

**Answer:** Yes, in the sample project, because the library's `runtimeElements` contains the implementation dependencies needed at runtime. That is why stdout shows `engine-on-runtime-classpath=true`.

### Exercise 6. Public generic type

A public method has signature:

~~~java
public java.util.List<demo.contract.Greeting> listGreetings();
~~~

Is `Greeting` inside the generic type an API dependency?

**Answer:** Yes. The generic `Signature` can be inspected by the consumer compiler, so `:contracts` is an API dependency.

### Exercise 7. Is looking at imports enough?

A file imports both `Greeting` and `Engine`. Must both use `api`?

**Answer:** No. Check types appearing in the compiler-visible ABI, not just import lines. Engine may appear only inside a method body and belong in `implementation`.

### Exercise 8. Replacing `api` with `implementation` in the producer

In the lab, change `api(project(":contracts"))` to `implementation(project(":contracts"))`. The library still compiles. Why can the app fail?

**Answer:** The consumer compile graph selects the library's `apiElements`, which does not receive `:contracts` if it is only declared as `implementation`. The app uses `Greeting` from the public API, so `javac` lacks the type.

### Exercise 9. Inspection commands

You want to compare the app's classpaths. Which commands do you run?

**Answer:**

~~~bash
gradle :app:dependencies --configuration compileClasspath
gradle :app:dependencies --configuration runtimeClasspath
~~~

To inspect producer variants, also run `gradle :library:outgoingVariants --variant apiElements` and `--variant runtimeElements`.

### Exercise 10. Runtime error after using `compileOnlyApi`

A library API returns `Greeting`; consumer compilation passes thanks to `compileOnlyApi(project(":contracts"))`, yet `:contracts` is absent at runtime. How do you fix it?

**Answer:** If runtime genuinely needs `Greeting`, runtime provisioning is required; in an ordinary project, use `api(project(":contracts"))`. `compileOnlyApi` is only appropriate when the dependency is guaranteed not to need its runtime artifact delivered via the library.

### Exercise 11. Why aren't library unit tests enough?

Producer tests can import Engine even though Engine is declared `implementation`. Does that verify the consumer compile boundary?

**Answer:** No. Producer tests normally see the producer's implementation classpath. You must compile a consumer module depending solely on the library and inspect its `compileClasspath`.

### Exercise 12. Benefit of `implementation`

You change the body of an Engine method without altering the library's public ABI. What benefit is possible?

**Answer:** Gradle can avoid downstream recompilation under suitable conditions because the consumer compile classpath does not require Engine. However, results depend on ABI, processors, task state, and build logic; not every change guarantees zero recompilation.

### Exercise 13. Public annotation

An annotation class from an external dependency is used on a public API and the consumer's `javac` needs to read it. Which scope?

**Answer:** `api` if needed at runtime, or `compileOnlyApi` if needed only at compile time with proper runtime provisioning. Do not insist on keeping `implementation` if consumer compilation fails.

### Exercise 14. App output

With the four projects kept as in section 6, what will `gradle --quiet :app:run` print?

**Answer:**

~~~text
Hello, Linh!
engine-on-runtime-classpath=true
~~~

### Exercise 15. Does `implementation` secure Engine?

The app can locate Engine via the runtime classloader. Does `implementation` block all app code from accessing Engine?

**Answer:** No. It is a compile dependency exposure policy of the library, not a sandbox or security boundary. Java access modifiers, JPMS, and security practices are separate layers.

### Exercise 16. Maven publish

A `java-library` is published using `maven-publish`. How are `api` and `implementation` typically represented in the generated Maven POM?

**Answer:** `api` goes into Maven `compile` scope and `implementation` into `runtime` scope, subject to metadata/variant limits and specific publishing setup. Gradle Module Metadata captures richer variant-aware information.

## 23. End-of-lesson cheat sheet

| What you want to know | Rule/action |
| --- | --- |
| Library needs to expose a type to consumer compilers | `api` |
| Library uses dependency only inside method bodies | `implementation` |
| Consumer needs type at compile time, not carried at runtime | Consider `compileOnlyApi` |
| Dependency needed only while current module compiles | `compileOnly` |
| Dependency needed only at runtime | `runtimeOnly` |
| Which plugin lets a library declare `api`? | `java-library` |
| Does an app need `java-library`? | No; `application`/`java` is normally enough |
| What does library compile see? | Both `api` and `implementation` |
| What does app compile receive via library? | `apiElements` and API-related dependency graph |
| What does app runtime receive via library? | `runtimeElements` with matching `api` + `implementation` + `runtimeOnly` |
| Can another path pull an impl dependency into app compile? | Yes; inspect the full graph |
| Does `implementation` hide Engine from JVM runtime? | No |
| What are `apiElements`/`runtimeElements`? | Consumable variants of Java Library |
| What are `compileClasspath`/`runtimeClasspath`? | Resolvable configurations |
| What are `api`/`implementation`? | Declarable dependency scopes |
| Public API uses `ExternalType` in generic/signature | Check ABI; usually needs `api` |
| Why avoid indiscriminate `api`? | Smaller compile classpath, fewer leaks, better compile avoidance |
| Diagnosing consumer missing a public type | Compile a real consumer; inspect `dependencies`/`dependencyInsight` |
| Diagnosing no matching variant | Check attributes, JVM version, and outgoing/consumer configurations |

**Conclusion:** With the **Java Library plugin**, the boundary between `api` and `implementation` is a **dependency contract for consumer compilation**, not merely a way of organizing build scripts. Use `api` for dependencies appearing in the public binary API and `implementation` for internal dependencies. The library itself needs both to compile, whereas consumers normally receive only `api` on their compile classpath while receiving both `api` and `implementation` on their runtime classpath. Verify this with **a real consumer module**, inspect configuration/variant reports, and run the Java 17 application.

## 24. Official References

- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — `api`/`implementation` separation, ABI, `compileOnlyApi`, configuration hierarchy, and publishing.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — source sets, `compileClasspath`, `runtimeClasspath`, and basic Java tasks.
- [Gradle — Variant Selection and Attribute Matching](https://docs.gradle.org/current/userguide/variant_aware_resolution.html) — `java-api`, `java-runtime`, variants, and artifact selection.
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html) — declarable/resolvable/consumable roles and `extendsFrom`.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — `dependencies` and `dependencyInsight`.
- [Gradle — Building Java and JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html) — Java project structure and compile/testing workflow.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html) — Java component publishing and metadata.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html) — `include(":library", ":app")` and project dependencies.
