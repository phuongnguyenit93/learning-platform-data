# Variables, Methods, Scope, and Implicit Return Values in Groovy DSL

When reading `build.gradle`, you often see `def`, calls like `repositories { mavenCentral() }`, `tasks.register('hello') { ... }` blocks, and methods **without a `return` keyword**. These are **Groovy** features used by Gradle to form the **Groovy DSL**. Understanding them helps you read configurations accurately, write just enough build logic, and avoid hard-to-spot bugs when mixing local variables with Gradle properties.

Four questions of this lesson:

1. **Variables**: how are values declared, assigned, and passed using `def` or explicit types?
2. **Methods**: how does defining and calling a Groovy function differ from calling a Gradle DSL method?
3. **Scope**: where are variable names visible, and why can a method in a script sometimes not read a `def` variable at the top of the file?
4. **Implicit return values**: why can the last expression of a method or closure become its result without writing `return`?

The primary focus is **`build.gradle` and `settings.gradle` written in Groovy DSL**. Standalone examples run via the Groovy CLI are explicitly noted; full Gradle examples run through the Gradle Wrapper. This is not Java syntax: `.gradle` files are not compiled directly with `javac`, even though your Java build may target JDK 17 or newer.

## 1. Groovy Is the Language; Groovy DSL Is How Gradle Uses It

Groovy runs on the JVM, is dynamically typed, supports Java-like syntax, **closures**, and omitting parentheses in method calls under certain conditions. Gradle uses those features to make configuration concise:

```groovy
// build.gradle — Groovy DSL
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

tasks.register('hello') {
    doLast {
        println 'Hello from Gradle'
    }
}
```

Accurate reading:

- `plugins { ... }`, `repositories { ... }`, and `tasks.register(...)` are method/API calls provided by Gradle; the curly braces pass a **closure** for configuration.
- `id 'java'` and `println '...'` use Groovy method call syntax that permits omitting parentheses in appropriate contexts.
- `doLast { ... }` registers a **task action** to run when the task executes; it does not mean `println` runs immediately when Gradle reads the script.
- Groovy DSL serves to **describe build configuration**, not to hold the bulk of your application's Java business logic.

In Gradle, each script type has its own configured target object: `settings.gradle` primarily works with `Settings`, `build.gradle` with `Project`, and init scripts with `Gradle`. Inside a block, Gradle can set `delegate` to an object such as `Task` or `RepositoryHandler`. That is why the same name can resolve differently depending on position.

## 2. Variable Declarations: `def`, Explicit Types, and `final`

### 2.1. What Does `def` Mean?

In Groovy, `def` is how you declare a variable when you do not want to specify a concrete type at that site:

```groovy
def count = 3
def title = 'Gradle'
def enabled = true

println count
println title
println enabled
```

Output:

```text
3
Gradle
true
```

A `def` variable can be reassigned a value of a different type in dynamic Groovy:

```groovy
def value = 10
value = 'ten'
assert value == 'ten'
```

This **does not mean** every operation is safe: if you call a method that does not exist on the actual runtime object, an error will still occur at execution time. Using `def` in a variable declaration is close to letting Groovy handle the value under a general type; it is not equivalent to making Gradle automatically create a **Project property**.

### 2.2. Explicit Types Can Be Declared

```groovy
int retries = 3
String moduleName = 'app'
boolean active = true
List<String> names = ['core', 'app']
Map<String, Integer> ports = [api: 8080, admin: 8081]
```

Using explicit types helps readers understand the data contract and allows the compiler/Groovy to check or coerce types. Groovy still applies many dynamic conversion rules; do not assume that merely declaring `String` causes the entire script to be statically checked like Java.

You can also lock a **reference variable** with `final`:

```groovy
final String environment = 'dev'
final List<String> modules = ['api', 'core']
```

You cannot reassign `environment` to another value after declaration. However, `final` only prevents **reassigning the reference**; the list held in `modules` itself can still be mutated unless an immutable structure is used.

### 2.3. Single vs. Double Quotes: An Important Difference

```groovy
def name = 'Gradle'
println 'Hello, $name!'
println "Hello, $name!"
```

Output:

```text
Hello, $name!
Hello, Gradle!
```

- Single-quoted strings are literal `String`s and do not interpolate `$name`.
- Double-quoted strings with interpolation create a **GString** upon evaluation; Groovy converts it to a string where required by an API.
- Write `$name` for a simple variable/property, or `${expression}` to evaluate an expression such as `${count * 2}`.

In build scripts, avoid confusing `'version-$number'` with `"version-$number"`. If artifact names, paths, or messages are built from variables, the wrong quote style can cause Gradle to use the literal string containing the dollar sign.

## 3. Groovy Methods: Declaration and Invocation

A method takes parameters, executes logic, and can return a value.

```groovy
String greeting(String name) {
    "Hello, $name!"
}

int square(int number) {
    number * number
}

def describe(String name, int level) {
    "$name / level $level"
}

println greeting('Gradle')
println square(4)
println describe('core', 2)
```

Output:

```text
Hello, Gradle!
16
core / level 2
```

In this example:

- `String greeting(...)` declares return type `String`.
- `int square(...)` declares return type `int`.
- `def describe(...)` omits an explicit return type.
- Parameters `name`, `number`, and `level` are scoped only to their respective methods.
- Groovy allows **omitting `return`** when returning the value of the last expression; this is explained in detail in Section 5.

In many Groovy calls, parentheses can be omitted if the syntax is unambiguous:

```groovy
println greeting('Gradle')
println('done')
```

Both are method calls. In real build scripts, **keep parentheses** for calls with multiple arguments, nested calls, or whenever order needs to be clear; shorter syntax is not a measure of correctness.

### 3.1. Default Parameter Values

```groovy
String welcome(String name, String prefix = 'Hi') {
    "$prefix, $name!"
}

assert welcome('Gradle') == 'Hi, Gradle!'
assert welcome('Gradle', 'Hello') == 'Hello, Gradle!'
```

Groovy supports parameters with default values. In this example, `prefix` receives `'Hi'` when the caller omits the second argument.

### 3.2. "Named Arguments" Are Typically Passed as a Map

```groovy
String label(Map options) {
    options.name + ':' + options.level
}

println label(name: 'api', level: 2)
```

Output:

```text
api:2
```

`name: 'api', level: 2` is collected by Groovy into a Map and passed to `label(Map)`. Do not assume every Groovy method has Kotlin-style "named parameters": named-argument syntax in Groovy is tied to the Map mechanism and how the API accepts arguments.

### 3.3. A Groovy Method Is Different from a Gradle Task

```groovy
String normalizeName(String name) {
    name.trim().toLowerCase()
}
```

This is a Groovy method on the script, called like a helper. It **does not** create a task named `normalizeName` runnable via `./gradlew normalizeName`.

By contrast:

```groovy
tasks.register('showName') {
    doLast {
        println 'demo'
    }
}
```

This snippet **registers a Gradle task**. It can be run with `./gradlew showName`. Task names belong to the Gradle model, whereas method names belong to the Groovy code compiled from the script.

## 4. Variable Scope: Local, Method, and Closure

**Scope** is the region where a variable name exists and can be accessed. In Groovy, distinguish at least these cases:

| Declaration | Where is it accessible? | Key takeaway |
| --- | --- | --- |
| `def value = 1` inside a method | Local scope of that method | Other methods do not automatically see this variable. |
| Method parameter `int n` | Inside the method | Value passed by the caller. |
| `def x = 1` at script top level | Local to the script body, roughly `run()` | Methods declared at top level **do not automatically see** `x`. |
| Local variable outside a closure | Closures defined in that scope can **capture** the variable | Can read and, where appropriate, update the outer variable. |
| `@Field` on a variable in a script | Field of the generated script class | Methods of the same script can access it. |
| Gradle Project extra property | Via the corresponding Project's extra properties API | Not a local variable; project/root scope must be managed explicitly. |

### 4.1. Local Scope Inside a Method

```groovy
int compute(int input) {
    def doubled = input * 2
    doubled + 1
}

assert compute(4) == 9
```

`input` and `doubled` only have meaning inside `compute`; outside code cannot read `doubled`.

### 4.2. Closures Can "Capture" Variables from an Outer Scope

```groovy
def prefix = 'Hello'
def speak = { String person -> "$prefix, $person!" }

println speak.call('Gradle')

prefix = 'Hi'
println speak.call('Gradle')
```

Output:

```text
Hello, Gradle!
Hi, Gradle!
```

The `speak` closure can reference `prefix` from its lexical scope. When `prefix` changes, subsequent calls see the new value. This differs from a **top-level method** in a Groovy script, which does not automatically capture local variables from the script body that way.

For build logic, variable capture makes configuration concise, yet can also cause bugs if a variable is mutated after you thought configuration was "locked in." In particular, avoid relying on external mutable state or undeclared state as task inputs; that can affect reproducibility and the configuration cache.

### 4.3. Variables Declared Inside One Closure Do Not Belong to All Closures

```groovy
def generator = { int n ->
    def doubled = n * 2
    doubled
}

println generator.call(5)
```

Output:

```text
10
```

`doubled` belongs to the closure body; you cannot arbitrarily reference that name at the top of the file after the closure runs. Nor can another closure directly read this local variable unless exposed through nested scope or parameters.

## 5. Implicit Return Values of Methods

Groovy allows a method to return **the value of the last evaluated expression** without writing `return`.

```groovy
int add(int a, int b) {
    a + b
}

String grade(int score) {
    score >= 80 ? 'PASS' : 'RETRY'
}

assert add(2, 3) == 5
assert grade(90) == 'PASS'
assert grade(60) == 'RETRY'
```

Equivalent form written explicitly:

```groovy
int add(int a, int b) {
    return a + b
}

String grade(int score) {
    return score >= 80 ? 'PASS' : 'RETRY'
}
```

In both versions, `add(2, 3)` returns `5` and `grade(90)` returns `'PASS'`. There is no "Java-style mandatory `return`" rule for trailing expressions in Groovy.

### 5.1. With Multiple Statements, Which One Is the Result?

```groovy
int nextValue(int number) {
    def result = number + 1
    println 'Calculating'
    result
}

println nextValue(4)
```

Output:

```text
Calculating
5
```

The returned result is `result` because it is the last expression. If you placed `println` as the last statement, you should not expect it to return `result`; `println` is called for its stdout side effect, not to produce a return value.

### 5.2. Conditional Branches and Explicit `return`

You can write short conditions using the ternary operator as in `grade`. With multiple branches or **early returns**, an explicit `return` makes intent clearer:

```groovy
String classify(int value) {
    if (value < 0) {
        return 'negative'
    }
    if (value == 0) {
        return 'zero'
    }
    'positive'
}

assert classify(-1) == 'negative'
assert classify(0) == 'zero'
assert classify(2) == 'positive'
```

The first two branches return immediately; the final branch uses implicit return. All three are valid. In complex methods, pick the style least likely to mislead readers about the value of an `if` statement or loop.

### 5.3. `void` and When There Is No Useful Return Value

```groovy
void logName(String name) {
    println "Name: $name"
}
```

`void` indicates the method provides no useful return value. Do not use implicit return as a trick to turn a logging call into a data producer.

**Gradle note:** the return value of a **task action** closure such as `doLast { 1 + 2 }` does not become an artifact, a `TaskOutcome`, or an output tracked by Gradle. To produce a task output file, create the file properly and declare appropriate inputs/outputs. Implicit return is a Groovy language feature, not a replacement for Gradle task tracking.

## 6. Closures: Function Values, Parameters, `it`, and Implicit Return

A closure is a `groovy.lang.Closure` object that can hold code, accept parameters, and return a result. Most configuration blocks you see in Groovy DSL are based on closures.

```groovy
def square = { int n -> n * n }
def upper = { it.toString().toUpperCase() }
def constant = { -> 42 }

println square.call(4)
println upper.call('groovy')
println constant.call()
```

Output:

```text
16
GROOVY
42
```

Distinctions:

- `{ int n -> n * n }`: closure with an **explicitly declared parameter** named `n`; the last expression returns the result.
- `{ it.toString().toUpperCase() }`: no parameter list declared, so Groovy provides the implicit parameter **`it`** for this form.
- `{ -> 42 }`: `->` with an empty parameter section declares a closure **taking no parameters**; better when you want to clearly state there is no input.
- `square.call(4)` is equivalent to `square(4)` here; writing `.call` emphasizes that this is a **variable holding a closure**.

### 6.1. Closures Also Return Their Last Expression

```groovy
def discount = { int price ->
    def fee = price / 10
    price - fee
}

assert discount.call(100) == 90
```

The closure's result is the last expression `price - fee`. With `int`, Groovy's `/` division can produce decimal numbers; in this example `100 / 10` equals `10` and numeric comparison succeeds. When handling real money, explicitly design `BigDecimal` types, units, and rounding rules—do not treat this as a real-world financial formula.

### 6.2. `return` Inside a Closure Is Not `break` for an Outer Loop

```groovy
[1, 2, 3].each { int n ->
    if (n == 2) {
        return
    }
    println n
}
```

Output:

```text
1
3
```

`return` exits **the current closure invocation** when `n == 2`; the `each` loop continues with `3`. If you need to stop searching early, consider appropriate collection methods like `find`, `any`, or a `for` loop with `break`. Avoid assuming `return` inside a closure acts like `return` in the enclosing method.

### 6.3. How Do Methods and Closures Differ?

| Feature | Method | Closure |
| --- | --- | --- |
| Declaration | `String greet(String n) { ... }` | `def greet = { String n -> ... }` |
| Nature | Member of the generated class/script | `Closure` object that can be stored in variables and passed around |
| Capturing local variables from declaration site | Not like closure capture | Yes, by lexical scope |
| Parameters and return | Yes, with return type if needed | Yes, result is typically the last expression |
| In Gradle DSL | Script helper or Gradle API method | Configuration blocks and task actions (`doLast`) |
| Invocation | `greet('A')` | `greet.call('A')` or `greet('A')` |

Many "method-looking" calls in Gradle are actually **methods that take a closure**, such as `repositories { ... }` or `tasks.register('name') { ... }`.

## 7. Key Pitfall: Top-Level `def` Variables in a Script Are Not Automatically Visible in Methods

A Groovy script is compiled into a script class. Statements in the file body are placed into the script's execution logic; methods declared in the file become **separate methods of that class**.

The following example is **intentionally wrong**:

```groovy
// WrongScope.groovy — demonstrates the error, NOT a working program
def prefix = 'Hello'

String message(String name) {
    "$prefix, $name!"
}

println message('Gradle')
```

In a plain Groovy script, `def prefix` in the script body is a **local variable of the script execution method**. The `message` method does not automatically see that local variable. When accessing `prefix` inside the method, Groovy can throw `MissingPropertyException` (unable to find a matching property on the script).

There are at least two proper solutions.

### Approach A — pass the value as a parameter (usually clearest)

```groovy
// FixedByParameter.groovy
String message(String prefix, String name) {
    "$prefix, $name!"
}

def prefix = 'Hello'
println message(prefix, 'Gradle')
```

Output:

```text
Hello, Gradle!
```

The method receives all its inputs via parameters, making it easy to test and reuse.

### Approach B — use `@Field` in standalone Groovy scripts

```groovy
// FixedByField.groovy
import groovy.transform.Field

@Field String prefix = 'Hello'

String message(String name) {
    "$prefix, $name!"
}

println message('Gradle')
```

Output:

```text
Hello, Gradle!
```

`@Field` turns the declaration into a **field of the script class**, so script methods can access it. It **does not automatically create a Project property** visible to other projects in Gradle.

Another mechanism in standalone Groovy scripts is the **script Binding**: assigning an undeclared name can store it in the binding and make it resolvable by methods as a dynamic property. However, **do not use undeclared assignments as an implicit way to share configuration in Gradle**, because Gradle adds its own property/delegate resolution rules. Prefer passing parameters, closure capture, or explicit property APIs.

> The `*.groovy` files in the three examples above run via `groovy FixedByParameter.groovy` / `groovy FixedByField.groovy` when a compatible Groovy CLI is installed. **The Gradle Wrapper does not provide a `groovy` command in the terminal**, even though Gradle uses Groovy to process `.gradle` scripts.

## 8. Scope in Gradle: Local Variables vs. Project Properties

Consider these two lines in `build.gradle`:

```groovy
def localVersion = '1.2.0'
version = localVersion
```

The first line creates a **local variable** of the script; the second line assigns to the **`version` property of the Project** via the Gradle DSL. You can use `project.version` to read the project value:

```groovy
tasks.register('showVersion') {
    doLast {
        println project.version
    }
}
```

Writing only `def localVersion = '1.2.0'` **does not mean** `project.version` has been changed. This is a common design mistake when treating every variable at the top of a script as a "project-wide variable."

### 8.1. Extra Properties When You Truly Need a Project Property

Gradle provides **ExtraPropertiesExtension**, usually accessed via `ext` in Groovy DSL:

```groovy
// build.gradle
ext.releaseChannel = 'dev'

tasks.register('printChannel') {
    doLast {
        println project.extensions.extraProperties.get('releaseChannel')
    }
}
```

`./gradlew -q printChannel` prints:

```text
dev
```

Unlike `def releaseChannel = 'dev'`, `ext.releaseChannel` is an extra property attached to the **Project**. In a multi-project design, you must clarify whether the property belongs to the root or to a specific subproject. `rootProject.ext` explicitly targets a different scope from `project.ext`; they do not sync automatically.

For large projects, use `gradle.properties`, convention plugins, or appropriate typed extensions/Provider APIs for configuration that needs to be shared, validated, and tracked; extra properties are not a replacement for all typed configuration mechanisms.

### 8.2. Accidental Assignment Can Create or Modify an Unintended Property

```groovy
// Do not assume this is a local variable:
someName = 'value'
```

In a standalone Groovy script, assigning an undeclared name can interact with `Binding`. In a Gradle build script, script and `Project` property resolution also participate. A statement without `def` or an explicit type **does not mean** "create a new local variable"; depending on the object and scope depth, it can modify a project property, leading to property errors or unpredictable behavior.

Declare local variables explicitly:

```groovy
def reportTitle = 'Summary'
```

And when configuring the Project, access the API explicitly:

```groovy
project.version = '1.2.0'
project.ext.reportTitle = 'Summary'
```

This convention prevents collisions with built-in Gradle properties like `version`, `group`, `name`, and `description`.

## 9. `this`, `owner`, `delegate`: Why Do Gradle Blocks Recognize Special Names?

A Groovy closure has three important references:

- **`this`**: the object of the enclosing class where the closure is declared, usually the script instance if declared directly in the script.
- **`owner`**: the immediately enclosing object or closure based on lexical nesting. For nested closures, `owner` can be the outer closure.
- **`delegate`**: another object the closure can use to resolve properties/methods; by default it points to `owner`, but Gradle **reconfigures `delegate`** for DSL blocks.

That is why Groovy DSL lets you write:

```groovy
tasks.register('printProject') {
    group = 'learning'
    description = 'Print project name'

    doLast {
        println project.name
    }
}
```

In the task configuration block, `group` and `description` resolve to Task properties. Inside `doLast`, `project.name` explicitly accesses the project owning the task. Running `./gradlew -q printProject` prints the current project name.

**Do not treat `delegate` as a global variable.** Each DSL closure type has its own target object; in `repositories { mavenCentral() }`, `mavenCentral()` belongs to the repository handler API, whereas in `dependencies { implementation '...' }`, Gradle resolves `implementation` against the project's configurations/dependency handler. You cannot arbitrarily place any statement inside any block.

Groovy has `resolveStrategy` affecting name lookup across `owner` and `delegate`; Gradle and plugins can set suitable strategies for individual blocks. When names collide or DSL snippets grow complex, use explicit references like `project.version`, `tasks.named('...')`, and concrete APIs instead of relying on implicit resolution.

### 9.1. Task Configuration and Task Execution Happen at Different Times

```groovy
def message = 'Hello'

tasks.register('sayHello') {
    doLast {
        println message
    }
}
```

`message` is local to the script and is used by the action closure via lexical capture. Registering `sayHello` creates the task in the Gradle model; `println message` inside `doLast` only runs when the task action is executed, such as via `./gradlew sayHello`.

Gradle uses **task configuration avoidance**, so the `tasks.register(...){...}` configuration block itself may only execute when the task is realized, not necessarily immediately on every build run. Avoid placing side effects in configuration, and do not use mutable variables not declared as inputs to pass state between tasks.

## 10. Complete, Runnable Gradle Groovy DSL Example

Set up a small project:

```text
groovy-dsl-scope/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

**`settings.gradle`:**

```groovy
rootProject.name = 'groovy-dsl-scope'
```

**`build.gradle`:**

```groovy
// Script local variables; closures can capture them.
def prefix = 'Hello'
def greet = { String name -> "$prefix, $name!" }
def twice = { int n -> n * 2 }

// Top-level script method; uses parameters only.
String uppercaseName(String name) {
    name.toUpperCase(java.util.Locale.ROOT)
}

// Project extra property, not a local variable.
ext.course = 'Groovy DSL'

tasks.register('groovyBasics') {
    group = 'learning'
    description = 'Show variables, methods, scopes, and returns'

    doLast {
        def count = 3
        println greet.call('Gradle')
        println 'twice=' + twice.call(count)
        println 'uppercase=' + this.uppercaseName('gradle')
        println 'project=' + project.name
        println 'course=' + project.extensions.extraProperties.get('course')
    }
}
```

The script above uses **methods**, **closures**, and **local variables**:

- `prefix` is local to the script; `greet` is a closure that can capture it.
- `twice` is a closure that implicitly returns `n * 2`.
- `uppercaseName` is a Groovy method on the script, receiving input via a parameter and implicitly returning a `String`.
- `ext.course` is a Project extra property, read via an explicit API.
- `count` is local to the `doLast` action, not a Project property.
- `group`/`description` in `tasks.register`'s block are associated with the Task by Gradle.

If the machine does not yet have the Wrapper, generate it with a compatible Gradle version and commit the Wrapper files:

```bash
gradle wrapper --gradle-version 8.5
```

Gradle 8.5 can run on a compatible JDK 17; the example project requires no external plugins or Java source files. In the root directory on Linux/macOS, run:

```bash
./gradlew -q groovyBasics
```

On Windows, run `gradlew.bat -q groovyBasics`. When the build runs in a proper environment, the lines printed by the task action are:

```text
Hello, Gradle!
twice=6
uppercase=GRADLE
project=groovy-dsl-scope
course=Groovy DSL
```

`-q` reduces Gradle messages so the action's output is easy to read; it does not make the task run in another language. This exercise illustrates Groovy **embedded inside Gradle to process `.gradle` scripts**, so you do not need to install a separate `groovy` command to run tasks through the Wrapper.

### 10.1. Controlled Modifications

Change:

```groovy
def prefix = 'Hi'
```

Re-running `./gradlew -q groovyBasics` turns the first line into:

```text
Hi, Gradle!
```

Because `greet` captures `prefix`. You do not need to modify `uppercaseName` because that method only takes `name` and does not depend on local `prefix`.

Next, change:

```groovy
ext.course = 'Gradle Groovy'
```

The last line becomes:

```text
course=Gradle Groovy
```

This is a change to a **Project extra property**, not a change to local `prefix`.

### 10.2. Why Not Use the Return Value of `doLast`?

Suppose an action says:

```groovy
tasks.register('calculate') {
    doLast {
        1 + 2
    }
}
```

The closure evaluates its last expression to `3`, but Gradle **does not display `3` just because the closure returns it**, nor does it turn `3` into a task artifact. To see results, use an explicit side effect like `println 1 + 2`; to have Gradle track outputs, use files/task properties and declare outputs with the proper APIs. Distinguish **a Groovy snippet's return value** from **the work output of a Gradle task**.

## 11. Variable Scope Across Script and Gradle Phases

A typical Gradle build has three phases: initialization, configuration, execution.

```mermaid
flowchart TD
    A["gradlew groovyBasics"] --> B["Initialization: read settings.gradle"]
    B --> C["Configuration: evaluate build.gradle"]
    C --> D["Declare locals, methods, and register tasks"]
    D --> E["Determine tasks to execute"]
    E --> F["Execution: run doLast action of groovyBasics"]
    F --> G["Print task output"]
```

The difference is critical:

| Component | Typical timing | Example |
| --- | --- | --- |
| Top-level assignment in `build.gradle` | When the script is evaluated during configuration | `def prefix = 'Hello'` |
| Method declared in script | Definition available once script compiles; body only runs when called | `String uppercaseName(...) { ... }` |
| Task configuration closure | When Gradle configures/realizes the task per its mechanism | `tasks.register('name') { group = '...' }` |
| Task action closure | When Gradle executes the task action | `doLast { println '...' }` |
| Return value of method/closure | When the corresponding call finishes | `twice.call(3)` returns `6` |

If your log contains a top-level `println`, that line may appear during configuration even when running a different task. If `println` is inside `doLast`, it only runs when that action executes. This tells you where to place simple configuration calculations versus real work such as generating files.

## 12. Common Errors and Fixes

### Error 1 — Confusing `def` with a Gradle Project Property

```groovy
def currentVersion = '2.0'
```

This creates a local variable; it does not change `project.version`. To set the version:

```groovy
version = '2.0'
```

Or write explicitly `project.version = '2.0'`. Do not infer a project property from a local variable name.

### Error 2 — A Method Reading a Top-Level Local Variable in the Script

```groovy
def greeting = 'Hello'

String message(String who) {
    "$greeting $who"
}
```

A method does not capture `greeting` like a closure and may throw `MissingPropertyException`. Fix by passing `greeting` as a parameter; in standalone Groovy scripts you can also consider `@Field` per Section 7. Do not try to fix this by randomly removing `def` in a Gradle script.

### Error 3 — Assuming Closures and Methods Have the Same Semantics

```groovy
def greeting = 'Hello'
def message = { String who -> "$greeting $who" }
```

The closure can capture `greeting`. Replacing the closure with a top-level method without turning `greeting` into a parameter changes the scope and can cause errors.

### Error 4 — Assuming the Last Expression of `doLast` Is a Gradle Output

```groovy
tasks.register('foo') {
    doLast {
        'result'
    }
}
```

The value `'result'` does not become a task output that Gradle automatically publishes, caches, or prints. For file outputs, write files and declare outputs properly; to display text, use `println`.

### Error 5 — Colliding with Task or Project Property Names

```groovy
tasks.register('example') {
    group = 'demo'
}
```

`group` configures the Task. If you try to use a local variable also named `group`, readers will struggle to tell bindings apart. Use a specific name like `groupLabel`, and access `project.group` or `task.group` explicitly when needed.

### Error 6 — Calling a Gradle API on the Wrong Object

```groovy
repositories {
    mavenCentral()
}
```

`mavenCentral()` is a DSL call suited to the repository handler. You cannot move this call as-is into an arbitrary closure and assume the same delegate. You must know **which object** Gradle is configuring, not just look for Groovy curly-brace syntax.

### Error 7 — Confusing `return` Inside `each` with Exiting the Whole Loop

In `list.each { ... }`, `return` only ends the current closure invocation. If you want to stop the entire search, use `find`, `any`, or a regular loop with `break`.

### Error 8 — Renaming `.gradle` to `.gradle.kts` While Keeping `def`

`def`, Groovy closures, `println 'text'`, and `id 'java'` syntax belong to Groovy DSL. `build.gradle.kts` uses **Kotlin DSL**, which typically declares locals with `val` or `var` and calls `id("java")`. They are different languages; scripts cannot be converted simply by changing the file extension.

## 13. Practical Rules for Writing Maintainable Groovy DSL

1. **Prefer clear declarative configuration.** Use `plugins`, `dependencies`, `tasks.register`, and Gradle APIs for build work; only add helper methods/closures when they genuinely reduce duplication or express a rule.
2. **Use meaningful local variable names.** `def targetDir` is clearer than `def x`; avoid colliding with `version`, `name`, `group` if you really intend a local variable.
3. **Pass inputs explicitly to methods.** Pure methods taking all required parameters are easy to understand and depend less on script binding.
4. **Use closures when you need callbacks or local capture.** Do not abuse capturing mutable state instead of declaring task inputs/outputs.
5. **Write `return` explicitly when there are multiple branches or early exits.** Use implicit return for short, single-expression helpers.
6. **Make property scope explicit.** When configuring Gradle, use `project`, `rootProject`, `ext`, providers, or appropriate extensions; do not treat `def` as a way to share configuration across projects.
7. **Know the delegate before moving code between blocks.** A call valid in `repositories` is not necessarily valid in `tasks` or `dependencies`.
8. **Let actions do work during execution.** Do not create files, delete files, or push releases at top level just because "configuration allows running code"; keep builds predictable and let Gradle manage tasks.
9. **Read errors at the right layer.** `MissingPropertyException` often points to scope/property/delegate issues; `MissingMethodException` may mean the method does not exist on the resolved object; syntax errors may come from mixing Kotlin/Groovy DSL.
10. **Verify against the project's Gradle Wrapper.** Gradle embeds a Groovy version matched to that Gradle release; inspect details with `./gradlew --version` instead of assuming an externally installed Groovy CLI version.

## 14. Comprehension Check

**Question 1.** Do `def answer = 42` and `project.version = '1.0'` have the same scope?

**Answer:** No. `answer` is a local variable (in its declaration scope), while `project.version` is a property of the Gradle `Project` object.

**Question 2.** Why can a top-level method `say()` not see `def title` at the top of a Groovy script, whereas a closure `def show = { title }` can?

**Answer:** A method is a member of the script class and does not automatically capture local variables in the script body. A closure captures lexical variables from where it is created.

**Question 3.** What is the result of `def twice = { int n -> n * 2 }; twice.call(7)`?

**Answer:** `14`, because the closure returns its last expression without needing `return`.

**Question 4.** In `String label(String x) { x.toUpperCase() }`, does Groovy require writing `return`?

**Answer:** No. The final expression `x.toUpperCase()` is the implicit return value. If you want to emphasize the contract, you may write `return x.toUpperCase()`.

**Question 5.** In `tasks.register('hello') { group = 'learning' }`, which object does `group` belong to?

**Answer:** Per the task configuration DSL, it is a `Task` property that Gradle exposes via the block's configuration target, not automatically a local script variable.

**Question 6.** Does `doLast { 5 * 2 }` make the task print `10` or produce an artifact `10`?

**Answer:** No. A closure's implicit return is not automatically treated by Gradle as output. You must explicitly print or produce artifacts via the appropriate task APIs.

**Question 7.** Are `println 'Hello, $name'` and `println "Hello, $name"` the same?

**Answer:** No. Single quotes preserve `$name` literally; double quotes interpolate the variable.

**Question 8.** To share a configuration property across multiple projects, should you just declare `def sharedValue` in the root build script?

**Answer:** No. A root script local variable does not automatically become a property of every subproject. You need an explicit Gradle mechanism such as a convention plugin, properly scoped properties, or an extension; for simple configs, an explicitly accessed extra property can be used.

## 15. References for Deeper Study

- [Groovy Language Documentation](https://docs.groovy-lang.org/latest/html/documentation/) — variable definitions, methods, script binding, `@Field`, closures, `it`, `this`/`owner`/`delegate`.
- [Groovy Language Semantics](https://www.groovy-lang.org/semantics.html) — scope, variables, and language semantics.
- [Gradle — A Groovy Build Script Primer](https://docs.gradle.org/current/userguide/groovy_build_script_primer.html) — how Groovy becomes a DSL for `Project`, methods/properties, locals, and closures.
- [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts_intermediate.html) — script structure, local variables, extra properties, receivers/delegates, and configuration phases.

**Key takeaway:** `def` declares local variables, methods accept parameters and can return results via their final expression, closures can capture outer variables and also have implicit returns. In Gradle, property or method names also depend on **the DSL object being configured**. Knowing scopes and the boundary between **Groovy values** and **Gradle tasks/outputs** enables you to explain and fix most common errors in `.gradle` scripts.