# Groovy DSL: Property Access, Method Calls, and Shorthand Syntax Forms

## Lesson Objectives

When reading **build.gradle** or **settings.gradle**, you often encounter **version = '1.0'**, **id 'java'**, **implementation 'g:m:v'**, and **repositories { mavenCentral() }**. These statements combine **Groovy language** syntax with methods, properties, and conventions provided by **the Gradle API**. Understanding that combination helps you read scripts, identify the object being configured, and troubleshoot errors faster.

After this lesson, you will be able to:

1. Distinguish **property access**, **method calls**, and **field access**.
2. Understand the relationship between **obj.name**, **getName()**, **setName(...)**, and **obj.name = ...**.
3. Accurately read **Map**, **named arguments**, **closures**, and Gradle configuration blocks.
4. Appropriately use omitted parentheses, omitted semicolons, implicit return, **GString**, **?.**, **?:**, **[]**, ***.**, and the implicit parameter **it**.
5. Identify the target object in nested closures and recognize the difference between project configuration code and **task actions**.
6. Expand a concise Groovy DSL line into an explicit API call when diagnosing errors.

This lesson covers **Groovy DSL** (**.gradle** files). **.gradle.kts** files use **Kotlin DSL**: even though the Gradle API is related, language syntax cannot be swapped merely by renaming the file extension.

## 1. Looking at a build.gradle from a Groovy Perspective

~~~groovy
plugins {
    id 'java-library'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.16'
}
~~~

It can be read in terms of operations:

- **plugins { ... }** is a special Gradle block. **id 'java-library'** takes the form of a single-argument method call without parentheses.
- **group = ...** and **version = ...** are **property assignments** on the Project at this build script level.
- **repositories { ... }** is a method call receiving a **closure** to configure where dependencies are looked up.
- **mavenCentral()** is a **zero-argument method** call on the repository configuration object.
- **dependencies { ... }** is a dependency configuration closure.
- **implementation '...'** adds a dependency to the **implementation** configuration once the corresponding plugin has created that configuration.

The library version here is only a syntax example, not an upgrade recommendation.

| Component | Groovy handles | Gradle handles |
| --- | --- | --- |
| **version = '1.0'** | Property assignment syntax | Project has the **version** property |
| **id 'java'** | Call syntax allowing omitted parentheses | Plugins DSL processes the **java** plugin request |
| **repositories { }** | Passing a closure | Configuring the repository handler |
| **implementation 'g:m:v'** | Short method call form | Adding a dependency to an existing configuration |

**Principle:** Groovy determines **how** a statement is written; Gradle/plugins determine **which object it operates on and whether it is allowed**.

## 2. Properties: Dot Notation, Getters, and Setters

### 2.1. Regular Groovy Properties

An object with a **name** property typically supports reading via **object.name** and assigning via **object.name = value**. For JavaBeans-style properties, reading/writing corresponds to **getName()** and **setName(value)**.

**Standalone Groovy** example, file **PersonDemo.groovy**:

~~~groovy
class Person {
    String name
}

def person = new Person(name: 'Lan')

println person.name
println person.getName()

person.name = 'Minh'
println person.getName()
~~~

Output:

~~~text
Lan
Lan
Minh
~~~

Explanation:

- **String name** in a Groovy class generates a standard property with getter/setter.
- **new Person(name: 'Lan')** uses property-name initialization supported by compatible Groovy classes.
- **person.name** is shorthand property reading; **person.getName()** invokes the getter explicitly.
- **person.name = 'Minh'** assigns the property, yielding the updated value when read back.

**Do not assume object.name always reads a physical field**: a getter can compute a result or apply logic. Groovy provides the **object.@name** operator for direct field access if the field exists and is accessible. The **.@** form is mainly for specialized code, not the normal way to read Gradle properties.

### 2.2. Gradle Project Properties

In **build.gradle**:

~~~groovy
version = '1.2.0'
println project.version
~~~

At the project script level, **version** is a property of Project. Explicit API form:

~~~groovy
project.setVersion('1.2.0')
println project.getVersion()
~~~

Both forms express the same intent of setting and reading version in this example.

| Property | Common meaning |
| --- | --- |
| **project.name** | Project name |
| **project.path** | Project path, e.g., **:app** |
| **project.version** | Project version |
| **project.group** | Project group |
| **project.description** | Project description |
| **project.projectDir** | Physical directory of the Project |
| **task.name** | Name of the Task when **task** actually references a Task |

**Be careful:** properties with the same name can exist on different objects. For instance, **Project.group** is for metadata, whereas **Task.group** categorizes tasks. Dot qualification specifies the intended object.

### 2.3. Local Variables and Gradle Properties Are Different

~~~groovy
def label = 'demo'                // Groovy variable
ext.releaseChannel = 'dev'       // Project extra property

println label
println project.ext.releaseChannel
~~~

- **def** declares a variable in the appropriate Groovy scope.
- **ext.releaseChannel** creates/updates an extra property via Gradle's mechanism.
- **project.findProperty('releaseChannel')** looks up a property via Project's resolution rules; it does not automatically read a **def** variable of the same name.
- Do not assign arbitrary names anywhere and expect Gradle to automatically create properties.

For configuration values from **gradle.properties**, Gradle provides the Provider API:

~~~groovy
def labelProvider = providers.gradleProperty('courseLabel')
~~~

When a default value is needed, you can use **labelProvider.getOrElse('Gradle')**. Do not call **get()** too early if the build needs to preserve lazy configuration.

## 3. Map: Dot Notation Can Read Keys

Groovy supports Map literals and concise key-access syntax:

~~~groovy
def options = [host: 'localhost', port: 8080, enabled: true]

println options.host
println options['port']
println options.missing
~~~

Output:

~~~text
localhost
8080
null
~~~

- **options.host** reads the entry with key **host**.
- **options['port']** reads the entry by subscript.
- **options.missing** returns null when the Map has no such entry; other Groovy objects may throw **MissingPropertyException** if no property exists.

One pitfall is a key sharing a name with a method:

~~~groovy
def config = [size: 99, module: 'api']

assert config.size == 99
assert config.size() == 2
assert config['module'] == 'api'
~~~

**config.size** reads key **size**; **config.size()** invokes Map's method, returning **2** entries. For keys like **size** or **class**, write **config['size']** / **config.get('size')** to avoid confusion.

Many plugin DSLs accept option Maps, while others have blocks configuring specific objects. Do not infer that every dot inside Gradle is a Map lookup.

## 4. Method Calls with Parentheses

Explicit calls in Groovy:

~~~groovy
println('Hello')
def highest = Math.max(4, 9)
def upper = 'gradle'.toUpperCase()
~~~

- **obj.method(a, b)** invokes a method on an object.
- **method(a)** invokes a method resolvable in the current scope.
- **method()** is an explicit call to a **zero-argument** method.
- Methods can have multiple overloads; the actual signature (argument count/types) still matters.

Standalone Groovy example:

~~~groovy
String greeting(String who) {
    "Hello, ${who}!"
}

println greeting('An')
println Math.max(4, 9)
~~~

Output:

~~~text
Hello, An!
9
~~~

Here the **greeting** method returns the value of its final expression because Groovy allows **implicit return**. Writing an explicit **return** is also valid.

## 5. Omitting Parentheses in Method Calls: Command Expressions

Groovy can omit **(...)** in many method calls with arguments when the statement is unambiguous:

~~~groovy
println('Hi')
println 'Hi'
~~~

Both lines print **Hi**.

Another example:

~~~groovy
def a = Math.max(4, 9)
def b = Math.max 4, 9

assert a == 9
assert b == 9
~~~

In Gradle, this capability leads to concise syntax:

| Explicit form | Shorthand form | Things to remember |
| --- | --- | --- |
| **println('Ready')** | **println 'Ready'** | Groovy single-argument form |
| **id('java')** | **id 'java'** | Follows special rules of **plugins { }** |
| **implementation('g:m:v')** | **implementation 'g:m:v'** | The configuration must exist |
| **from('src')** | **from 'src'** | The current object must have a **from** method |
| **mavenCentral()** | **do not drop parentheses** | Zero-parameter method |
| **project.getVersion()** | **project.version** | This is **property syntax**, not just dropped parentheses |

**Zero-argument methods:** if you write **mavenCentral** instead of **mavenCentral()**, Groovy may treat it as a variable/property rather than invoking the method. Keep **()** when a method takes no arguments.

**Nested expressions:** with multiple methods, operators, or chained calls, omitting parentheses can make parsing ambiguous. When debugging, return to **object.method(arg1, arg2)**. Groovy also supports complex **command chains**; that does not mean Gradle scripts should be written in hard-to-read styles.

Example keeping parentheses for clear precedence:

~~~groovy
println(Math.max(4, 9))
println(config.size())
~~~

## 6. Named Arguments Are Usually a Map

The following call looks like passing parameters by name:

~~~groovy
def describe(Map settings) {
    "${settings.language}/${settings.level}"
}

println describe(language: 'groovy', level: 'basic')
println describe([language: 'groovy', level: 'basic'])
~~~

Output:

~~~text
groovy/basic
groovy/basic
~~~

In the example, both calls pass a Map to the **describe** method.

Distinguish:

1. **[language: 'groovy', level: 'basic']** is a Map literal.
2. **describe(language: 'groovy', level: 'basic')** is Groovy **named-arguments** syntax; typically bundled into a **Map as the first argument**.
3. This is not a feature allowing any Java method to be called by parameter name like Kotlin. The method must have a Map signature or appropriate handling.
4. **new Person(name: 'Lan')** is property-based initialization for compatible Groovy classes; it does not prove that every Java constructor accepts named arguments.
5. When reading Gradle/plugin DSLs, check the specific method's documentation to see whether it takes a **Map**, **Closure**, **Action**, or other arguments.

Named arguments and closures both make configuration concise, but they are **two distinct mechanisms**.

## 7. Closures: Passing a Code Block as an Argument

A **Closure** is a Groovy block of code that can be passed to a method and invoked when needed:

~~~groovy
def doubleValue = { int x ->
    x * 2
}

println doubleValue(5)
~~~

Output:

~~~text
10
~~~

### 7.1. Passing a Closure at the End of a Call

Two notations with the same meaning:

~~~groovy
def a = [1, 2, 3].collect({ number ->
    number * 2
})

def b = [1, 2, 3].collect { number ->
    number * 2
}

assert a == b
assert b == [2, 4, 6]
~~~

Groovy allows placing a trailing closure outside the parentheses, so Gradle configuration commonly takes the form **method { ... }**.

### 7.2. `it` as the Implicit Parameter

~~~groovy
def doubled = [1, 2, 3].collect { it * 2 }
println doubled
~~~

Output:

~~~text
[2, 4, 6]
~~~

**{ it * 2 }** serves the same role as **{ number -> number * 2 }** in the example. Use **it** for short closures, but declare named parameters **{ item -> ... }** when closures are long or nested so you do not confuse **it** across nesting levels.

### 7.3. `this`, `owner`, `delegate`, and Gradle DSL

Closures have components that affect name resolution:

- **this**: the object in the lexical context where the closure was defined.
- **owner**: the enclosing object or closure containing the closure declaration.
- **delegate**: an object the closure can use to resolve methods/properties.
- **resolveStrategy**: the priority rule for resolving names via owner or delegate as appropriate.

Gradle uses closures to configure target objects:

~~~groovy
repositories {
    mavenCentral()
}
~~~

The **repositories** block configures the **RepositoryHandler** object; inside it, **mavenCentral()** is a method on the appropriate object, so you do not need to repeat the target object on every line.

Similarly:

~~~groovy
tasks.register('sayHello') {
    group = 'help'
    description = 'Task configuration example'
    doLast {
        println 'Hello'
    }
}
~~~

**group** and **description** inside the task block belong to the configured **Task**, not by default to the Project. However, not all closures share the same delegate. **collect { }**, **repositories { }**, and **doLast { }** must not be assumed to share the same context.

### 7.4. Configuration Closures and Actions Run at Different Times

~~~groovy
println 'Configuring'

tasks.register('hello') {
    doLast {
        println 'Executing'
    }
}
~~~

- The top-level **Configuring** line runs when the project is configured.
- The closure passed to **tasks.register** configures the task under lazy registration/realization.
- The closure passed to **doLast** is a **task action**, run during the execution phase if the task actually executes.

Do not read every **{ ... }** in Gradle as a block executing immediately when that line is encountered. Check which API receives the closure and **the Gradle lifecycle**.

## 8. Runnable build.gradle Example

The following example only requires a valid Gradle Wrapper in a practice project; no external libraries are needed.

**settings.gradle**:

~~~groovy
rootProject.name = 'groovy-dsl-demo'
~~~

**build.gradle**:

~~~groovy
plugins {
    id 'base'
}

group = 'com.example'
version = '1.0.0'

tasks.register('showDsl') {
    group = 'help'
    description = 'Demonstrate Groovy DSL'

    doLast {
        println "Project group: ${project.group}"
        println "Project version: ${project.version}"
        println "Task name: ${name}"
    }
}
~~~

From the root directory containing the Wrapper, run:

~~~bash
# Linux/macOS
./gradlew showDsl
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat showDsl
~~~

Lines printed by the **task action**:

~~~text
Project group: com.example
Project version: 1.0.0
Task name: showDsl
~~~

Gradle also prints task headers, status lines, and other logs; the three lines above are solely the stdout printed by the example code.

Reading the script explicitly:

1. **plugins { id 'base' }**: plugin block and parenthesis-free **id** call.
2. **group = 'com.example'**: **Project.group** property.
3. **version = '1.0.0'**: **Project.version** property.
4. **tasks.register('showDsl')**: calls **register** on **TaskContainer**.
5. The closure after **register** configures the Task, so **group = 'help'** is **Task.group**.
6. **doLast { ... }** adds an action to run when the task executes.
7. **println "Project group: ${project.group}"**: shorthand **println** call passing a GString containing a property expression.

When names like **name** or **group** could cause confusion, you can name the closure parameter:

~~~groovy
tasks.register('showName') { task ->
    task.doLast {
        println "Task name: ${task.name}"
    }
}
~~~

Here **task.name** explicitly specifies the target object without relying on bare name resolution inside nested closures.

### 8.1. How to Read `dependencies`

~~~groovy
plugins {
    id 'java-library'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.16'
}
~~~

The last call can be written explicitly:

~~~groovy
dependencies {
    implementation('org.slf4j:slf4j-api:2.0.16')
}
~~~

Both forms serve the same purpose within a `DependencyHandler` that has an **implementation** configuration. **implementation** is not a built-in Groovy call on every object; a plugin such as **java-library** provides this configuration. **mavenCentral()** must be called in the proper `repositories` scope and keeps parentheses because it takes no arguments.

### 8.2. The `plugins` Block Has Special Rules

~~~groovy
plugins {
    id 'java'
}
~~~

**plugins { ... }** is a special Gradle block with constraints on syntax and plugin requests. Groovy's dynamic method-calling capability does not allow writing arbitrary expressions inside this block. When complex plugin selection logic is needed, consult **pluginManagement**, convention plugins, and the relevant Gradle documentation.

## 9. Other Useful Groovy Shorthand Features

### 9.1. Omitting Trailing Semicolons

~~~groovy
def a = 2
def b = 3
println a + b
~~~

Output:

~~~text
5
~~~

**;** is usually unnecessary when each line has one statement. If placing multiple statements on one line, a separator is required:

~~~groovy
def a = 2; def b = 3; println a + b
~~~

In practice, keep one statement per line for readability.

### 9.2. Omitting `return` on the Final Expression

~~~groovy
int add(int a, int b) {
    a + b
}

println add(2, 3)
~~~

Output:

~~~text
5
~~~

The final expression of a Groovy method/closure can be its return value. For Gradle configurations, **closures** also carry semantics defined by the Gradle API; do not assume every configuration block is a method returning a business value.

### 9.3. Single-Quoted Strings vs. Interpolated `GString`s

~~~groovy
def module = 'core'

println "Module: ${module}"
println 'Module: ${module}'
~~~

Output:

~~~text
Module: core
Module: ${module}
~~~

- **'...'** is a plain string, **no interpolation**.
- **"..."** can interpolate **$name** or **${expression}**.
- Use **${...}** when expressions/properties/methods need clear boundaries.
- Use single-quoted strings for fixed plugin/dependency names when interpolation is not needed.

Example:

~~~groovy
def number = 12
println "${number.toString()}"
~~~

The **"${number.toString()}"** form is clearer than **"$number.toString()"**, because **$name** interpolation has special dot rules and may be parsed as reading property **toString** followed by literal text **()**.

### 9.4. `?.` — Null-Safe Navigation

~~~groovy
def user = null
println user?.name
~~~

Output:

~~~text
null
~~~

**?.** avoids dereferencing the object if the left-hand side is null. It does **not** make an actually nonexistent property/method valid on a non-null object.

### 9.5. `?:` — Elvis Operator for Fallback Values

~~~groovy
def label = null
println label ?: 'default'
~~~

Output:

~~~text
default
~~~

Elvis uses **Groovy Truth**. Not only null, but also **false**, **0**, empty strings, and empty collections can trigger the fallback branch. When the goal is solely distinguishing null, write an explicit check.

Gradle example:

~~~groovy
def label = project.findProperty('courseLabel') ?: 'Gradle'
~~~

This line uses the fallback if the property is missing or false-like. Do not use this pattern to silently mask required configuration.

### 9.6. `[]` — List and Map Indexing

~~~groovy
def modules = ['app', 'core']
def config = [mode: 'debug']

println modules[0]
println config['mode']
~~~

Output:

~~~text
app
debug
~~~

**[]** is subscript syntax, whose semantics depend on the object type. Do not equate it with property access in every situation.

### 9.7. `*.` — Spread-Dot

~~~groovy
def modules = [[name: 'app'], [name: 'core']]
println modules*.name
~~~

Output:

~~~text
[app, core]
~~~

Spread-dot extracts a property from each element. It is handy for Groovy collections; do not use it to reason about the lazy mechanisms of **TaskProvider** or **Provider** in Gradle.

### 9.8. `.&` — Method Pointer

~~~groovy
def upper = 'abc'.&toUpperCase
println upper()
~~~

Output:

~~~text
ABC
~~~

**.&** creates a method pointer/closure to invoke later; it differs from **.@** direct field access. These forms are rarely needed in basic Gradle scripts, though they may appear in advanced build logic.

## 10. Gradle's Property API Is Not Plain Groovy Properties

Gradle has **Provider<T>**, **Property<T>**, and configuration objects supporting laziness. Example:

~~~groovy
def courseName = providers.gradleProperty('courseName')

tasks.register('showCourse') {
    doLast {
        println courseName.getOrElse('Gradle')
    }
}
~~~

If **courseName** is not configured, the action prints **Gradle**; if it is, it prints the configured value.

A few notes:

- **Provider.get()** fetches the current value and can fail if no value is present.
- **getOrElse(default)** provides a fallback.
- **Property.set(value)** is a Gradle API method; **x = value** and **x.set(value)** are not guaranteed identical across every type or plugin version.
- Calling **get()** immediately during configuration can defeat lazy benefits or force early value resolution.
- For credentials/tokens, never print values to logs to "debug properties."

Read the API of the exact object before picking syntax; concise Groovy syntax does not change Gradle Provider semantics.

## 11. Avoiding Scope Confusion in Nested Closures

Look at:

~~~groovy
group = 'com.example'

tasks.register('inspect') { task ->
    task.group = 'help'

    task.doLast {
        println "Project group: ${project.group}"
        println "Task group: ${task.group}"
    }
}
~~~

Two lines printed by the action:

~~~text
Project group: com.example
Task group: help
~~~

Same name **group**, but belonging to two different objects. Naming the parameter **task ->** and using **task.group** makes the distinction explicit.

Another example:

~~~groovy
def label = 'outer'

tasks.register('printLabel') {
    doLast {
        println label
    }
}
~~~

**label** is a local variable captured by the closure; it does not automatically become a Project property. If configuration should come from Gradle, choose an explicit API such as **project.findProperty('label')** or **providers.gradleProperty('label')**.

When scope errors occur, try writing **project.**, **task.**, **ext.** explicitly or using a named task variable; do not randomly tweak braces.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| **Could not get unknown property 'x'** | Property does not exist or closure resolved against wrong object | Check scope, object, plugin/extension; qualify object explicitly |
| **Could not find method implementation()** | No **implementation** configuration yet, or call is in the wrong block | Check Java/Java Library plugin and **dependencies** |
| **Could not find method mavenCentral()** | Called on wrong object | Check **repositories { mavenCentral() }** placement and build repository policy |
| **MissingMethodException** | Method lacks matching signature or dropped parentheses caused parse ambiguity | Rewrite as **object.method(args)** and check actual signature |
| **MissingPropertyException** | Property does not exist on a regular object | Check getter/field and distinguish Map keys |
| Writing **mavenCentral** without calling it | Omitted parentheses on zero-argument method | Write **mavenCentral()** |
| Accidentally assigning **group**, **name**, **version** | Inside a closure configuring a different object | Use **project.group** / **task.group** or distinct variable names |
| GString does not interpolate | Used single quotes or mistyped **${...}** | Use double quotes and interpolation braces |
| **NullPointerException** | Intermediate object is null | Check for null or use **?.** appropriately |
| Named arguments rejected by method | Method does not accept a Map or expected type | Check API docs, pass expected type |
| **plugins { }** rejects expression | Plugins block has special syntax rules | Follow plugins DSL and `pluginManagement` docs |
| **println** runs during configuration instead of when task runs | Code is at top level rather than in a task action | Move intentional runtime behavior into **doLast { ... }** |
| Copying Groovy script to **.gradle.kts** fails | Groovy DSL and Kotlin DSL use different languages | Rewrite in Kotlin syntax, not just rename extension |

**Debugging workflow:** read error location → identify the object being configured → write explicit **object.property** / **object.method(args)** → check which plugin provides the method/property → shorten again only after understanding it.

## 13. Self-Check Exercises

### Exercise 1: Identify shorthand calls

~~~groovy
println 'Learning Gradle'
def items = ['a', 'b']
println items.size()
~~~

**Answer:** **println 'Learning Gradle'** is equivalent to **println('Learning Gradle')**; **items.size()** keeps parentheses because **size** takes no arguments.

### Exercise 2: Read a Map

~~~groovy
def data = [name: 'An', age: 20]
println data.name
println data['age']
println data.missing
~~~

Output:

~~~text
An
20
null
~~~

**Why?** **data** is a Map, and property-like access reads its keys.

### Exercise 3: Read two different `group`s

~~~groovy
group = 'com.example'
tasks.register('verify') {
    group = 'verification'
    doLast {
        println project.group
    }
}
~~~

**Answer:** prints **com.example**. `group` inside the task configuration closure is **Task.group**; **project.group** retains the Project-level group.

### Exercise 4: Distinguish configuration and execution

~~~groovy
println 'Configuring'
tasks.register('hello') {
    doLast { println 'Executing' }
}
~~~

**Answer:** **Configuring** runs during the Project configuration phase; **Executing** runs when the **hello** task executes.

### Exercise 5: Make the closure's target object explicit

From:

~~~groovy
tasks.register('greet') {
    doLast { println 'Hello' }
}
~~~

More explicit form:

~~~groovy
tasks.register('greet') { task ->
    task.doLast {
        println('Hello')
    }
}
~~~

Both express the same intent to register a task printing **Hello**; the second makes it clear that **task** is the object receiving **doLast**.

### Exercise 6: Why can calling `implementation` fail?

~~~groovy
dependencies {
    implementation 'org.example:demo:1.0'
}
~~~

**Answer:** if the module does not apply a plugin that creates the **implementation** configuration, the corresponding DSL call may not exist. Check **plugins**, configurations, and API signatures before concluding the error is caused by parentheses.

## 14. End-of-Lesson Checklist

- **obj.name**: reading a property or a Map key? Who owns that object?
- **obj.name = value**: what setter/assignment mechanism does the property have?
- **f 'x'**: which method is called? Is **f('x')** valid?
- **f()**: zero-argument method; do not drop **()**.
- **f(key: value)**: does the method accept a Map / named args?
- **f { ... }**: closure is an argument; what are its delegate and execution phase?
- **${...}**: GString interpolation in double quotes; single quotes do not interpolate.
- **?.**, **?:**, **[]**, ***.**: remember exact semantics and data types.
- **Gradle Property/Provider**: follow API docs, preserve laziness, avoid early **get()**.
- When unsure, **write explicitly** first, then adopt shorthand syntax for readability.

## Official References

- [Gradle — A Groovy Build Script Primer](https://docs.gradle.org/current/userguide/groovy_build_script_primer.html): properties and methods in Gradle Groovy DSL.
- [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts_intermediate.html): Gradle closures and delegates.
- [Gradle — Groovy DSL Reference](https://docs.gradle.org/current/dsl/): methods/properties and build script structure.
- [Apache Groovy — Language Semantics](https://www.groovy-lang.org/semantics.html): optional parentheses, semicolons, and return.
- [Apache Groovy — Operators](https://docs.groovy-lang.org/latest/html/documentation/core-operators.html): safe navigation, field, spread-dot, and method pointer.
- [Apache Groovy — Domain-Specific Languages](https://www.groovy-lang.org/dsls.html): command expression/chain.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): lazy task registration and configuration.

**Takeaway:** when reading a Gradle Groovy DSL line, ask in order: **which object**, **which property or method**, **which arguments/closure are passed**, and **when does it execute**. Answering those four questions turns shorthand syntax into clear, verifiable Gradle knowledge.