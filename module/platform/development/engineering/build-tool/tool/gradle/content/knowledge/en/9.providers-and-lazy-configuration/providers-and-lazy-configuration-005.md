# Transforming Values with `map`, `flatMap`, and Combining Providers in Gradle

## Lesson Objectives

A Gradle configuration value may only be known when reading a Gradle property, an environment variable, or another task's output. Retrieving that value too early with **get()** can break laziness, create configuration-ordering bugs, or prevent Gradle from tracking task relationships. **Provider** represents a value *that might not be ready yet*, while **map**, **flatMap**, and **zip** create derived values without forcing immediate computation.

After this lesson, you will be able to:

1. Distinguish **Provider<T>** (a read-only value source) from **Property<T>** (a configurable value that is also a Provider).
2. Use **map** to transform a value **T → R** while still returning a **Provider<R>**.
3. Use **flatMap** when the transformation function returns a **Provider<R>**, such as selecting a configuration source based on another value or wiring a task output.
4. Use **zip** to combine two Providers and chain multiple combinations.
5. Understand **absent Providers**, **orElse**, **getOrElse**, **isPresent**, and null handling rules.
6. Pass Providers into **Property.set(provider)** or task inputs so Gradle maintains lazy evaluation and task dependencies.
7. Recognize errors such as calling **get()** during the configuration phase, creating **Provider<Provider<T>>**, dropping producer dependencies, or causing side effects inside transformers.

This lesson uses **Gradle Groovy DSL** in **build.gradle** as the primary examples; a **Kotlin DSL** comparison appears near the end. Sample commands are run in a Gradle project with a reliable Wrapper.

## 1. Recap: What Is a Provider and Why Transform Values?

**Provider<T>** describes a value of type `T` that Gradle can compute or supply on demand. Some Providers always have a value; others may be **absent** if the source does not exist. A Provider can also carry **dependency metadata of the task** that produced the value.

Example of a Gradle property passed via **-Pservice=orders**:

~~~groovy
def service = providers.gradleProperty('service')
~~~

On this line, **service** has the semantic type **Provider<String>**. It is not the string **"orders"** yet. Calling **service.get()** requests the value immediately, and that operation will fail if the **service** property is absent.

How to supply a default while keeping it a Provider:

~~~groovy
def service = providers.gradleProperty('service').orElse('orders')
~~~

**orElse('orders')** returns **a new Provider**, taking the original value if present, or using **orders** if absent. It is not an immediate retrieval statement.

There are two common API categories:

| Type/API | Role | Example |
| --- | --- | --- |
| **Provider<T>** | Value to read/transform; has no **set** API to change its value | **providers.gradleProperty('service')** |
| **Property<T>** | Provider configurable via **set**, **convention**, and finalization rules | **objects.property(String)** |
| **RegularFileProperty** | Property for a file path in Gradle's model | **objects.fileProperty()** |
| **DirectoryProperty** | Property for a directory in Gradle's model | **objects.directoryProperty()** |
| **TaskProvider<T>** | Represents a lazily registered Task | **tasks.register('generate')** |

You can set a Provider as a Property's source:

~~~groovy
def endpoint = objects.property(String)
def source = providers.gradleProperty('endpoint').orElse('http://localhost')

endpoint.set(source)
~~~

This is **lazy wiring**: `endpoint` depends on `source`, instead of reading `source` and copying a string immediately during the configuration phase.

### 1.1. A Data Flow Diagram

~~~text
Provider<String>  ── map(T -> R) ──> Provider<R>
       |
       └──────── flatMap(T -> Provider<R>) ──> Provider<R>

Provider<A> ─┐
             ├─ zip((A, B) -> R) ──> Provider<R>
Provider<B> ─┘
~~~

**map** produces a new value; **flatMap** switches to a new Provider; **zip** combines two sources. All three produce a Provider that can be further combined or attached to a task input.

**Lazy does not mean a transformer is guaranteed to run strictly once.** Gradle may query a Provider multiple times, or the configuration cache may materialize part of the computation chain. Transformers should be **pure** functions—no file writes, external process launches, or global state mutations.

## 2. `map`: Transforming a Plain Value Without Reading Immediately

**Conceptual signature:**

~~~text
Provider<T>.map(T -> R) : Provider<R>
~~~

Example turning **service** into uppercase:

~~~groovy
def service = providers.gradleProperty('service').orElse('orders')
def upperService = service.map { value ->
    value.toUpperCase()
}
~~~

Here:

- **service**: **Provider<String>**.
- Closure receives a **String** when the source is queried.
- **value.toUpperCase()** returns a **String**, not a Provider.
- **upperService**: **Provider<String>**, expected to yield **ORDERS** if **-Pservice** is not passed.

You can chain **map** for multi-step transformations:

~~~groovy
def cleanService = service
    .map { it.trim() }
    .map { it.toLowerCase() }
    .map { it.replace(' ', '-') }
~~~

With **-Pservice="Order API"**, the logical computation is:

~~~text
"Order API" -> "Order API" -> "order api" -> "order-api"
~~~

These closures are evaluated only when Gradle needs a value from the derived Provider; constructing the **map** chain does not compute the string at the declaration line.

**Note on types:** **Provider.map** does not mutate the static type of the original source; it returns a **new Provider**. To obtain an `Integer` from a `String`:

~~~groovy
def portText = providers.gradleProperty('port').orElse('8080')
def portNumber = portText.map { it.toInteger() }
~~~

**portNumber** is a Provider of the integer **8080** when the source is valid. If **-Pport=abc** is passed, **toInteger()** fails **when the Provider is evaluated**, not necessarily on the `map` definition line. Provide clear validation messages when input data can be invalid.

### 2.1. Do Not Use `map` to Create Nested Providers

Suppose configuration includes **service** plus extra property names **endpoint.orders**, **endpoint.billing**, etc.:

~~~groovy
def service = providers.gradleProperty('service').orElse('orders')
~~~

If you write:

~~~groovy
def nested = service.map { name ->
    providers.gradleProperty("endpoint.${name}")
}
~~~

The closure returns **Provider<String>**. Semantically, you get **Provider<Provider<String>>**, not the desired `Provider<String>`. **map** only transforms values; it does not automatically flatten a Provider returned by the callback.

Whenever a transformer returns a Provider, switch to **flatMap**.

## 3. `flatMap`: Selecting or Connecting Another Provider

**Conceptual signature:**

~~~text
Provider<T>.flatMap(T -> Provider<R>) : Provider<R>
~~~

Example selecting an endpoint based on `service`:

~~~groovy
def service = providers.gradleProperty('service').orElse('orders')

def endpoint = service.flatMap { name ->
    providers.gradleProperty("endpoint.${name}")
        .orElse("http://${name}.internal")
}
~~~

Mechanism:

1. **service** is not evaluated when declared.
2. When **endpoint** is queried, Gradle obtains the value from **service**.
3. If `service` is **orders**, the callback creates a Provider for the property **endpoint.orders**.
4. **flatMap** unwraps the value from the returned Provider, keeping the final `endpoint` as **Provider<String>** with no nested Provider.
5. If **endpoint.orders** is not declared, **orElse** supplies **http://orders.internal**.
6. With **-Pservice=billing -Pendpoint.billing=https://billing.example.invalid**, `endpoint` yields the passed URL string.

This code is an **example of selecting a configuration string**, not performing an actual HTTP request. The **.invalid** domain in the sample command is not a live endpoint.

### 3.1. Difference in Transformer Return Types

| Operation | Closure Returns | Output Provider Type | Use Case |
| --- | --- | --- | --- |
| **map** | Plain value **R** | **Provider<R>** | Uppercasing, parsing numbers, constructing filenames |
| **flatMap** | **Provider<R>** | **Provider<R>** | Selecting another Gradle property, retrieving a Task output Property |
| **map** returning a Provider | **Provider<R>** | Semantically nested Provider | Usually the wrong model |
| **flatMap** returning a plain string | **String** | Breaks transformer contract | Switch to **map** |

**Quick rule of thumb:** ask “does this closure return a string/file/number, or a Provider?” Returning plain data uses **map**; returning a Provider uses **flatMap**.

### 3.2. `flatMap` and Environment-Based Configuration Selection

~~~groovy
def env = providers.gradleProperty('environment').orElse('local')

def apiUrl = env.flatMap { selected ->
    providers.gradleProperty("apiUrl.${selected}")
        .orElse("http://${selected}.example.invalid")
}
~~~

When run with **-Penvironment=staging -PapiUrl.staging=https://staging.example.invalid**, **apiUrl** reflects the matching source. There is no need for `if/else` blocks reading different properties eagerly during the configuration phase.

## 4. `zip`: Combining Two Independent Providers

**Conceptual signature:**

~~~text
Provider<A>.zip(Provider<B>, (A, B) -> R) : Provider<R>
~~~

Example combining `service` and `environment`:

~~~groovy
def service = providers.gradleProperty('service').orElse('orders')
def env = providers.gradleProperty('environment').orElse('local')

def target = service.zip(env) { name, environment ->
    "${name}@${environment}"
}
~~~

**target** is a **Provider<String>**. With defaults, it carries **orders@local** when queried. The callback receives two arguments—the values obtained from the two Providers—and the callback returns a `String` here.

Calling via **ProviderFactory** is also valid in modern Gradle:

~~~groovy
def target = providers.zip(service, env) { name, environment ->
    "${name}@${environment}"
}
~~~

Both forms combine Providers. The first is convenient for chaining on a source Provider; the second calls **ProviderFactory.zip** directly. Do not confuse it with **Groovy List.zip** or zip utilities from other libraries.

### 4.1. Combining More Than Two Providers

With three sources, you can zip step by step:

~~~groovy
def service = providers.gradleProperty('service').orElse('orders')
def env = providers.gradleProperty('environment').orElse('local')
def region = providers.gradleProperty('region').orElse('ap-southeast-1')

def serviceEnv = service.zip(env) { name, environment ->
    [name: name, environment: environment]  // A plain Map
}

def summary = serviceEnv.zip(region) { left, rightRegion ->
    "${left.name}@${left.environment}/${rightRegion}"
}
~~~

**summary** is a `Provider<String>`. With default values, the result is:

~~~text
orders@local/ap-southeast-1
~~~

Or you can combine **map** and **zip**:

~~~groovy
def upper = service.map { it.toUpperCase() }
def result = upper.zip(region) { name, code ->
    "${name}-${code}"
}
~~~

Whether there are three or more steps, **do not call `get()` in the middle**: keep the Provider chain intact and only request the value at the true consumption point.

### 4.2. When One Source Has No Value

With:

~~~groovy
def service = providers.gradleProperty('service')
def env = providers.gradleProperty('environment')
def target = service.zip(env) { name, environment ->
    "${name}@${environment}"
}
~~~

If either **service** or **environment** is not provided, **target** also **has no value**. The combiner function is not invoked when a source is missing.

If both are optional, add fallbacks before zipping:

~~~groovy
def safeService = providers.gradleProperty('service').orElse('orders')
def safeEnv = providers.gradleProperty('environment').orElse('local')

def safeTarget = safeService.zip(safeEnv) { a, b -> "${a}@${b}" }
~~~

Or add a fallback after combining:

~~~groovy
def targetOrFallback = target.orElse('unknown-target')
~~~

The two approaches have different semantics: **per-source fallbacks** preserve whichever sources are present; **a fallback on the zipped result** replaces the entire result if any source is missing. Choose based on actual requirements.

## 5. Complete `build.gradle` Example Practicing `map` + `flatMap` + `zip`

Create a practice directory with a valid **Gradle Wrapper** and create the following two files. The example uses **Groovy DSL**.

**settings.gradle**:

~~~groovy
rootProject.name = 'provider-transform-demo'
~~~

**build.gradle**:

~~~groovy
plugins {
    id 'base'
}

def service = providers.gradleProperty('service').orElse('orders')
def environment = providers.gradleProperty('environment').orElse('local')

def upperService = service.map { it.toUpperCase() }

def port = service.flatMap { name ->
    providers.gradleProperty("port.${name}").orElse('8080')
}

def target = service.zip(environment) { name, env ->
    "${name}@${env}"
}

tasks.register('showProviders') {
    group = 'help'
    description = 'Demonstrate map, flatMap, and zip'

    doLast {
        println "service=${service.get()}"
        println "environment=${environment.get()}"
        println "upper=${upperService.get()}"
        println "port=${port.get()}"
        println "target=${target.get()}"
    }
}
~~~

Open a terminal at the **build root**:

~~~bash
# Linux/macOS
./gradlew showProviders
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat showProviders
~~~

With default values, the **five lines printed by the task**:

~~~text
service=orders
environment=local
upper=ORDERS
port=8080
target=orders@local
~~~

Gradle's log also includes task headers and build status; above is only the stdout from **doLast**.

Try passing explicit properties:

~~~bash
./gradlew showProviders -Pservice=billing -Penvironment=staging -Pport.billing=9090
~~~

On Windows, replace **./gradlew** with **.\gradlew.bat**. The task stdout:

~~~text
service=billing
environment=staging
upper=BILLING
port=9090
target=billing@staging
~~~

**Data-flow explanation:**

1. **providers.gradleProperty('service')** lazily reads the Gradle property source; **orElse('orders')** gives the Provider a default.
2. **map** creates `upperService`, converting the string to uppercase.
3. **flatMap** uses `service` to look up the matching **port.billing** or **port.orders** property.
4. **zip** combines `service` and `environment` into the `target` label.
5. The **get()** calls sit inside **doLast**, i.e., in the task action, letting the example observe values after all Providers have been wired.
6. For long-lived build logic, declare task inputs with appropriately annotated **Property<T>** properties and assign Provider sources to them, enabling Gradle to manage incremental builds and configuration caching accurately. A **doLast** closure example is a practice exercise for inspecting values, not a full production plugin/typed-task design.

**Do not precompute every value with `get()`**. The core of this lesson is wiring Providers near the top of the script and resolving them only when the task actually uses them.

## 6. Turning a Provider into a Task Input

In Gradle, **Property<T>** is a Provider subtype with a setter. You can configure an input using a Provider:

~~~groovy
def mode = providers.gradleProperty('mode').orElse('debug')
def normalizedMode = mode.map { it.toUpperCase() }

def inputProperty = objects.property(String)
inputProperty.set(normalizedMode)
~~~

**inputProperty** stays a `Property<String>`, taking its source from `normalizedMode`; **set(...)** does not require calling **normalizedMode.get()** immediately.

With a custom task, the typical pattern:

~~~groovy
abstract class PrintLabel extends DefaultTask {
    @Input
    abstract Property<String> getLabel()

    @TaskAction
    void printLabel() {
        println label.get()
    }
}

def rawLabel = providers.gradleProperty('label').orElse('hello')
def normalized = rawLabel.map { it.toUpperCase() }

tasks.register('printLabel', PrintLabel) {
    label.set(normalized)
}
~~~

This snippet can be placed in a Groovy DSL **build.gradle**. Gradle provides default script imports for core types like **DefaultTask**, **Property**, **Input**, and **TaskAction**; when writing a standalone Java/Groovy plugin, declare imports per the source structure.

When running:

~~~bash
./gradlew printLabel
~~~

Line printed by the task:

~~~text
HELLO
~~~

Benefits:

- **@Input** describes the task input value so Gradle can track it.
- **label.set(normalized)** wires the Provider to the Property without forcing early value retrieval.
- **@TaskAction** reads **label.get()** when the task executes.
- With **-Plabel=world**, the action prints **WORLD**.

Note: custom tasks should be defined in **buildSrc/convention plugins** when reused across multiple places; inline classes in scripts are convenient for learning, whereas large build logic needs proper structure and testing.

## 7. `flatMap` with `TaskProvider`: Connecting Producer and Consumer Properly

An especially important use of **flatMap** is connecting **task A's output** to **task B's input**.

Suppose one task creates a file and another task reads it. Each task declares annotated properties so Gradle knows **what is output and what is input**.

Standalone example for Groovy DSL **build.gradle**:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class WriteMessage extends DefaultTask {
    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void writeMessage() {
        def destination = outputFile.get().asFile
        destination.parentFile.mkdirs()
        destination.setText('Hello from producer!\n', 'UTF-8')
    }
}

abstract class ReadMessage extends DefaultTask {
    @InputFile
    abstract RegularFileProperty getInputFile()

    @TaskAction
    void readMessage() {
        println inputFile.get().asFile.getText('UTF-8').trim()
    }
}

def producer = tasks.register('writeMessage', WriteMessage) {
    outputFile.set(layout.buildDirectory.file('generated/message.txt'))
}

tasks.register('readMessage', ReadMessage) {
    inputFile.set(producer.flatMap { task ->
        task.outputFile
    })
}
~~~

**Explanation:**

1. **tasks.register('writeMessage', WriteMessage)** returns **TaskProvider<WriteMessage>**.
2. **producer.flatMap { task -> task.outputFile }** retrieves **RegularFileProperty**, which is a Provider for the produced file.
3. **inputFile.set(...)** connects this Provider to `ReadMessage`'s **@InputFile**.
4. Gradle can recognize the producer from the output → input link, scheduling execution order automatically when **readMessage** is requested without guessing paths or forcing manual **dependsOn** just because filenames match.
5. The producer's **@TaskAction** calls **outputFile.get()** in the execution phase; the file is created when the task runs.
6. The consumer reads the producer's file through its wired input property.

With a Wrapper and compatible Gradle/JDK, run:

~~~bash
./gradlew readMessage
~~~

Stdout from the reader action:

~~~text
Hello from producer!
~~~

Gradle may print **> Task :writeMessage** and **> Task :readMessage**, build status, and other logs. Subsequent runs may show `UP-TO-DATE` depending on inputs/outputs and environment conditions.

**Important:** It is **directly wiring an annotated output Property** into an input Property that tells Gradle about the task dependency. Do not assume two tasks are related just because they mention the same file path.

### 7.1. Mistakes That Break Dependencies

The snippet below is an **incorrect example**, not recommended usage:

~~~groovy
// WRONG: creates a standalone Provider that does not preserve producer metadata properly.
def file = providers.provider {
    layout.buildDirectory.file('generated/message.txt').get().asFile
}
~~~

An independent Provider created via **providers.provider { ... }** does not guarantee carrying the dependency of the task that produced the file; it can cause the consumer to look for the file before the producer runs.

Also avoid:

~~~groovy
// CONCEPTUALLY WRONG: forcing file retrieval during configuration/improper transformation.
def rawFile = producer.get().outputFile.get().asFile
~~~

This forces task realization and early value retrieval, losing the benefits of lazy task configuration. The right approach is **producer.flatMap { it.outputFile }** passed to an input property.

**Careful note:** with **TaskProvider.flatMap**, the transformer must return the properly annotated **output Provider/Property**; **map** is for converting an available value into a plain value. Do not read an output file during the configuration phase before the producer has run. Advanced task output/input patterns must also satisfy Gradle configuration-cache requirements.

## 8. Combining `flatMap` and `map` on an Output

When you need the filename from an output property, you can chain them:

~~~groovy
def producedFile = producer.flatMap { task ->
    task.outputFile
}

def fileName = producedFile.map { regularFile ->
    regularFile.asFile.name
}
~~~

- **flatMap** obtains **Provider<RegularFile>** from the producer task and carries proper output dependency metadata.
- **map** turns **RegularFile** into a **String** (the filename), so **map** is used instead of `flatMap` in this step.
- **fileName** remains a `Provider<String>`.

If reading file contents:

~~~groovy
def text = producedFile.map { regularFile ->
    regularFile.asFile.getText('UTF-8')
}
~~~

**Do not read text during configuration.** Moreover, when wiring an input representing file content for another task, declare the proper input type and make sure Gradle knows the producer. Whether the file exists is a runtime condition when the Provider is queried; having `map` alone does not mean Gradle automatically executes the producer in every context. That is why passing the Provider through a **task input** is preferred over calling **text.get()** during configuration.

## 9. Absent Values: `absent`, `null`, `getOrElse`, and `orElse`

A Provider may have no value, such as **providers.gradleProperty('optionalFlag')** when that property is not supplied.

| API | Effect | Preserves Provider? |
| --- | --- | --- |
| **get()** | Retrieves value; fails if absent | No, returns value `T` |
| **getOrNull()** | Retrieves `T` or `null` if absent | No |
| **getOrElse(default)** | Retrieves `T` if present, else returns default `T` | No |
| **isPresent()** | Queries whether a value exists | No, returns boolean |
| **orElse(default)** | Creates Provider with fallback `T` | Yes |
| **orElse(otherProvider)** | Creates Provider using fallback source when primary is absent | Yes |

Example:

~~~groovy
def primary = providers.gradleProperty('buildLabel')
def withFallback = primary.orElse('local')

tasks.register('showLabel') {
    doLast {
        println withFallback.get()
    }
}
~~~

If **buildLabel** is absent, the task prints **local**. **primary.get()** would fail in this case, while **primary.getOrElse('local')** retrieves a `String` immediately rather than returning a Provider—clearly distinct from **orElse**.

### 9.1. `map`/`flatMap`/`zip` When a Source Is Absent

- **map:** if the source is absent, the derived Provider is also absent; the closure is not called.
- **flatMap:** if the source is absent, the resulting Provider is absent. If the callback returns an absent Provider, the result is also absent.
- **zip:** if **either** source is absent, the resulting Provider is absent; the combiner is not called.
- **map/flatMap/zip:** callbacks may return **null** per their API contracts; the result is treated as **absent**. Do not use `null` as a stable sentinel value in this workflow.

**Absent is not the same as an empty string.** With a property declared as **-Pservice=**, the Provider can have value **""** (empty String). **orElse('orders')** will not replace an empty string with **orders** because a value *is* present. If you want to replace blank values too, use `map` or intentional filtering logic paired with an appropriate fallback.

Example normalizing blank contents:

~~~groovy
def service = providers.gradleProperty('service')
    .map { value -> value.trim() }
    .map { value -> value.isEmpty() ? 'orders' : value }
    .orElse('orders')
~~~

This chain keeps the Provider lazy and handles both **absent** (`orElse`) and **blank** (`map`). Avoid mixing up “value does not exist” with “value exists but is invalid.”

### 9.2. Calling `isPresent` Can Trigger Evaluation

**isPresent()** is an API querying Provider status and may cause Gradle to evaluate the source/chain needed to determine presence. Avoid calling it wholesale during configuration just to “debug laziness” and then wondering why configuration became eager.

Similarly, printing a Provider object directly will not print its String content like **get()**. To inspect results in an exercise, print inside a task action once the Provider has a value or fallback.

## 10. Provider Transformers Should Have No Side Effects

A **map/flatMap/zip** transformer can be invoked by Gradle whenever a value is needed, and may run multiple times depending on usage, cache configuration, and data sources. Therefore, avoid:

~~~groovy
// DO NOT DO THIS: side effect inside a transformer.
def label = providers.gradleProperty('service').map { name ->
    new File('label.txt').text = name
    name.toUpperCase()
}
~~~

Conceptual error: **map** is for **describing a value transformation**, not writing files. File creation belongs in a **Task** with **@OutputFile** and **@TaskAction**, with inputs managed by Gradle.

Similarly, avoid reading environment variables via **System.getenv(...)** or performing arbitrary file reads inside a transformer when Gradle already offers a dedicated Provider API:

~~~groovy
// Prefer Gradle-managed Provider sources:
def branch = providers.environmentVariable('BUILD_BRANCH')
def normalized = branch.map { it.trim() }
~~~

This allows Gradle to observe configuration inputs and lowers the risk of the configuration cache missing external state. If you need a process or file result, look at **providers.exec**, **providers.fileContents**, **ValueSource**, or task input/output APIs; do not place unconditional I/O in transformation closures.

### 10.1. Configuration Cache and Captured State

Gradle may store a Provider chain either by value or by computation. If a transformer closure captures references to configuration-cache-incompatible objects (such as `Project`/`Task` where disallowed at execution), the build can fail under **--configuration-cache**.

Avoid letting transformers unnecessarily capture the entire **project**, **Gradle**, or external mutable objects. Obtain data through Gradle-provided Providers, organize custom tasks into typed properties, and keep transformations as pure and explicit as possible.

For example, instead of:

~~~groovy
// Avoid arbitrarily capturing project.version inside a task input transformer.
def label = providers.gradleProperty('prefix').map { p ->
    "${p}-${project.version}"
}
~~~

You can expose version through an appropriate input Provider and **zip** it with `prefix`, once the source and evaluation timing are clearly defined. Understand that Project-level values are only meaningful during the configuration phase; choosing how to pass/convert them into Providers depends on the build model you are writing.

## 11. Kotlin DSL: Same Ideas, Different Syntax

These operations are shared Gradle APIs. The corresponding example in **build.gradle.kts**:

~~~kotlin
val service = providers.gradleProperty("service").orElse("orders")
val environment = providers.gradleProperty("environment").orElse("local")

val uppercase = service.map { it.uppercase() }

val port = service.flatMap { name ->
    providers.gradleProperty("port.$name").orElse("8080")
}

val target = service.zip(environment) { name, env ->
    "$name@$env"
}

tasks.register("showProviders") {
    doLast {
        println("service=${service.get()}")
        println("upper=${uppercase.get()}")
        println("port=${port.get()}")
        println("target=${target.get()}")
    }
}
~~~

Groovy DSL uses closures **{ name -> ... }** and optional parentheses; Kotlin DSL uses lambdas, type-safe accessors, and Kotlin syntax. Do not mix syntax from both DSLs in the same file. For custom tasks in Kotlin, use **`abstract val input: Property<String>`** with proper annotations or Kotlin typed plugin code so Gradle manages inputs.

## 12. Self-Check Exercises

### Exercise 1: Choose `map` or `flatMap`?

Given two transformations:

~~~groovy
def a = providers.gradleProperty('port').map { it.toInteger() }
def b = providers.gradleProperty('service').flatMap { name ->
    providers.gradleProperty("port.${name}")
}
~~~

**Answer:** **a** uses `map` because the closure returns an `Integer`; **b** uses `flatMap` because the closure returns a `Provider<String>`. If you want **b**'s port value as an `Integer`, append **.map { it.toInteger() }**.

### Exercise 2: Predict Absent `zip`

~~~groovy
def left = providers.gradleProperty('left')
def right = providers.gradleProperty('right')
def together = left.zip(right) { a, b -> "${a}:${b}" }
~~~

Only **-Pleft=one** is passed; `right` is omitted. **Answer:** `together` is **absent**; **together.get()** will fail. To produce a default result, use **right.orElse('two')** before `zip`, or a fallback after `zip` depending on your desired semantics.

### Exercise 3: Fill in the Output

~~~groovy
def code = providers.gradleProperty('code').orElse('core')
def upper = code.map { it.toUpperCase() }
def key = code.zip(upper) { a, b -> "${a}-${b}" }
~~~

When `code` is not passed, **key** evaluates to **core-CORE** when read.

### Exercise 4: Why Not Call `get` During Configuration?

~~~groovy
// Poor approach:
def name = providers.gradleProperty('name').get()
def upper = name.toUpperCase()
~~~

**Answer:** **get()** demands the value immediately during configuration, fails if the property is missing, and loses the benefits of Provider wiring. Use:

~~~groovy
def upper = providers.gradleProperty('name')
    .orElse('sample')
    .map { it.toUpperCase() }
~~~

### Exercise 5: Wiring `TaskProvider`

Producer is **TaskProvider<WriteMessage>** with **@OutputFile RegularFileProperty outputFile**. To pass this file into **@InputFile RegularFileProperty inputFile** on the consumer, which line should you pick?

~~~groovy
// (A)
inputFile.set(producer.flatMap { it.outputFile })

// (B) AVOID
inputFile.set(producersFilePath)
~~~

**Answer:** **(A)** because a Provider from the output property lets Gradle preserve task dependency metadata. With **(B)**, passing just a path as an independent value prevents Gradle from automatically knowing which task produces that file.

### Exercise 6: Where Should the Fallback Go?

Suppose you need both **service** and **env**; if `env` is missing, you still want to keep the present `service` and default `env` to **local**. Place **env.orElse('local')** before zipping. If you put **zip(...).orElse('unknown')** at the end, you discard `service` even when it is present.

## 13. Checklist and Common Errors

| Symptom | Cause | Solution |
| --- | --- | --- |
| Provider becomes nested Provider | Used **map** when closure returned a Provider | Switch to **flatMap** |
| **flatMap** reports type mismatch | Closure returned string/number instead of Provider | Use **map** for plain data |
| **get()** fails due to missing value | Absent source | Add intentional fallback via **orElse**, or validate/declare required input |
| **zip** does not invoke combiner | One of the two Providers is absent | Inspect sources, choose pre- or post-zip fallback |
| Empty string does not trigger `orElse` | Empty string is still a present value | Normalize blank strings first with `map` |
| Consumer runs before producer | Passed static path/file, losing output-input link | Use **producer.flatMap { it.outputFile }** with proper annotations |
| Output file retrieved too early | Called **producer.get()** and **outputFile.get()** during configuration | Keep TaskProvider/Property, wire with `flatMap` |
| Unstable build because `map` writes files/runs processes | Transformer has side effects and may run multiple times | Move I/O logic into a task action or Gradle-managed API |
| Configuration cache reports captured object | Closure captures `Project`/`Task` or invalid mutable state | Use explicit Providers, typed tasks, pure transformers |
| **println(provider)** prints object description | Value was not retrieved or Provider object was printed | Print inside task action with **get()**, after fallback or source validation |
| Assuming Provider computes strictly once | Providers can be live, re-evaluating when queried | Never rely on side effects or transformer invocation counts |

## Official Gradle Documentation

- [Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html): **map**, **flatMap**, **zip**, **orElse**, wiring Providers and Properties.
- [Provider API](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/Provider.html): signatures, absent values, query methods, transformer semantics.
- [ProviderFactory API](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ProviderFactory.html): Gradle/environment property sources and **ProviderFactory.zip**.
- [Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): wiring producer/consumer with **flatMap** and risks of early `get`.
- [Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html): lazy task/property/provider model.
- [Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): creating tasks via **register**, avoiding unnecessary realization.

**Key takeaway:** **map** transforms a value, **flatMap** chains or selects another Provider, and **zip** combines two Providers. The best practice is to keep the chain lazy, wire it into a task's **Property/Input**, and retrieve the value only when the task executes or Gradle needs to resolve it.
