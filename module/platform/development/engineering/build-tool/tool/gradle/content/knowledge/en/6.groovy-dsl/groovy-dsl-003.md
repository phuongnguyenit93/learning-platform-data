# Strings, Interpolation, Collections, Maps, and Named Arguments in Gradle Groovy DSL

## 1. Objectives and Context

`build.gradle` and `settings.gradle` are scripts written in **Gradle Groovy DSL**. They look like declarative configuration lines, but they are Groovy code executed by Gradle with specific objects and APIs. Understanding the language syntax helps you read the DSL accurately and distinguish which expressions are data and which calls belong to Gradle.

After this lesson, you should be able to:

1. Choose the right string literal (`'...'`, `"..."`, triple quotes) and distinguish `String` from `GString`.
2. Interpolate `$name` and `${expression}`, understand interpolation timing, and know how to escape the `$` character.
3. Create, access, filter, and transform `List`/`Set` collections.
4. Use `Map` with literal keys, variable-based keys, and avoid `GString` as a key.
5. Explain named arguments `foo(name: 'x')` as passing a `Map` and apply that knowledge accurately when reading Gradle DSL.
6. Run a complete Gradle task to observe results and avoid common Groovy DSL pitfalls.

**Scope:** all Gradle script snippets use **Groovy DSL** (`build.gradle`); they are not Kotlin DSL (`build.gradle.kts`). Gradle bundles its own Groovy version; for newer Groovy features, check your actual Gradle version instead of assuming the latest standalone Groovy release is always compatible.

## 2. Strings and Interpolation (`GString`)

Groovy has the following string literal types:

| Syntax | Multi-line? | Expression interpolation? | Notes |
| --- | --- | --- | --- |
| `'hello'` | No | No | `java.lang.String`. |
| `"hello"` | No | Yes if it contains `$...` | `String` without interpolation, `GString` with interpolation. |
| `'''hello'''` | Yes | No | Multiline `String`. |
| `"""hello"""` | Yes | Yes | Multiline `String`/`GString` depending on content. |
| `/.../` (slashy) | Yes | Possible | Convenient for regex; watch out for `/` characters. |
| `$/.../$/` (dollar-slashy) | Yes | Possible | Useful when there are many `\` or `/` characters. |

**Single quotes do not interpolate.** Double quotes allow referencing a simple name via `$name` or a complex expression inside `${...}`:

```groovy
def user = 'Lan'
def major = 2

assert 'Hello $user' == 'Hello $user'
assert "Hello $user" == 'Hello Lan'
assert "Hello ${user.toUpperCase()}" == 'Hello LAN'
assert "version-${major + 1}" == 'version-3'
```

When appending a suffix directly after a name, use `{ }` braces so variable boundaries are unambiguous:

```groovy
def module = 'core'
assert "${module}-api" == 'core-api'
assert 'cost=$25' == 'cost=$25'
assert "cost=\$25" == 'cost=$25'
```

If you actually want a literal `$` character inside double quotes, write `\$`. Inside single quotes, `$` is already an ordinary character.

### 2.1. Multiline Strings and Escape Characters

```groovy
def noInterpolation = '''one
$module'''
def name = 'core'
def interpolated = """one
${name}"""

assert noInterpolation.readLines() == ['one', '$module']
assert interpolated.readLines() == ['one', 'core']
```

Multiline literals preserve actual line breaks in their content. Indentation inside triple quotes can also become part of the string; use `stripIndent()` or `stripMargin()` when you need to normalize whitespace. Escapes such as `\n`, `\t`, `\\` follow Groovy string rules. For example, a Windows path can be written `'C:\\work\\app'`, while regex patterns like `/\d+/` in slashy strings reduce the need to escape backslashes.

### 2.2. `String` and `GString` Are Not the Same

An interpolated string has type `groovy.lang.GString`; when passed to an API expecting `String`, Groovy usually converts it via `toString()`. Printing the same text does not mean the two objects are identical in type and hash:

```groovy
def version = '1.0'
def plain = 'lib-1.0'
def dynamic = "lib-${version}"

assert plain instanceof String
assert dynamic instanceof groovy.lang.GString
assert dynamic.toString() == plain
```

Standard `${variable}` interpolation captures the value when the `GString` is created. A variable can be re-read at `toString()` time if you use a closure expression `${-> variable}`:

```groovy
def phase = 'alpha'
def snapshot = "phase=${phase}"
def live = "phase=${-> phase}"

phase = 'beta'
assert snapshot.toString() == 'phase=alpha'
assert live.toString() == 'phase=beta'
```

This is **Groovy's GString** mechanism, not Gradle's lazy configuration mechanism. Specifically in build scripts, do not replace `Provider`/`Property` with closure interpolation tricks and assume Gradle will manage dependencies and lifecycles properly.

### 2.3. Gradle Example Using `String` and `GString`

In `build.gradle`:

```groovy
tasks.register('showNames') {
    doLast {
        def module = 'api'
        logger.quiet('literal: $module')
        logger.quiet("rendered: ${module}-service")
    }
}
```

Run:

```bash
./gradlew --quiet showNames --console=plain
```

The task output is:

```text
literal: $module
rendered: api-service
```

Here `logger.quiet` is used so the output still appears when `--quiet` is enabled; when running in another project with special tasks or plugins, overall output may contain additional messages. The code runs inside `doLast`, meaning when the task executes, rather than every time Gradle evaluates the script during the configuration phase.

## 3. Collections: `List`, `Set`, and Closures

### 3.1. Creating and Accessing a `List`

Square brackets with elements like `['core', 'api']` create a `List`. `[]` is an empty `List`.

```groovy
def modules = ['core', 'api', 'web']

assert modules instanceof List
assert modules.size() == 3
assert modules[0] == 'core'
assert modules[-1] == 'web'

modules << 'tool'
assert modules == ['core', 'api', 'web', 'tool']
```

A `List` is ordered and allows duplicate elements. Use a `Set` when element uniqueness matters:

```groovy
def tags = ['ci', 'fast', 'ci'] as Set
assert tags.size() == 2
assert tags.contains('ci')
```

### 3.2. Filtering, Transforming, and Iterating Over Collections

Groovy uses a **closure** inside `{ ... }` to supply an action or condition. A closure has an implicit parameter `it` or an explicit parameter declaration:

```groovy
def modules = ['core', 'api', 'web', 'test']

def chosen = modules.findAll { it != 'test' }
def upper = chosen.collect { module -> module.toUpperCase() }
def hasApi = modules.any { it == 'api' }

assert chosen == ['core', 'api', 'web']
assert upper == ['CORE', 'API', 'WEB']
assert upper.join(':') == 'CORE:API:WEB'
assert hasApi
assert modules == ['core', 'api', 'web', 'test']
```

Common methods:

| Method | Purpose | Returns a new collection? |
| --- | --- | --- |
| `each { ... }` | Iterate to perform an action. | Usually returns the original collection. |
| `findAll { ... }` | Select elements matching a condition. | Yes. |
| `collect { ... }` | Map elements to new values. | Yes. |
| `find { ... }` | Find the first matching element. | Returns one element or null. |
| `any`/`every` | Check if any / all elements satisfy a condition. | Returns boolean. |
| `join(', ')` | Join elements into a string. | Returns String. |
| `unique()` | Remove duplicates; mutates the source list by default. | Watch out for mutability. |

Do not assume every operation mutates the list: `findAll` and `collect` above leave `modules` unchanged. To use the result, assign it or chain calls. When sharing a mutable list across multiple Gradle configuration snippets, unintended mutations can make the build unpredictable.

### 3.3. Where Do Collections Appear in Gradle?

In `settings.gradle`, you can write:

```groovy
rootProject.name = 'multi-demo'
include 'core', 'api'
```

This is **a Gradle `include` call** taking project paths, while the commas and string literals are Groovy syntax. Only add project names when you intend to define the corresponding subprojects. For APIs taking varargs, you can prepare a list and convert it to `String[]` if needed:

```groovy
def children = ['core', 'api']
include(children as String[])
```

Gradle objects such as `FileCollection`, `Configuration`, or `Provider` **are not ordinary Lists**. They carry semantics for file sources, dependencies, and lazy evaluation; use each type's own API instead of forcing everything into a `List` for processing.

## 4. `Map`: Key–Value Pairs, Access, and Dynamic Keys

A **Map** has the form `[key: value, other: value]`. In Groovy, `[:]` is an empty Map (distinct from `[]`).

```groovy
def artifact = [group: 'org.example', name: 'api', version: '1.0']

assert artifact instanceof Map
assert artifact.group == 'org.example'
assert artifact['name'] == 'api'

artifact.version = '1.1'
artifact['classifier'] = 'sources'

assert artifact['version'] == '1.1'
assert artifact.classifier == 'sources'
```

Map literals typically use `LinkedHashMap` and preserve insertion order, but Map key order does not determine task execution order in Gradle.

### 4.1. Pitfall: `key:` vs. `(key):`

In a map literal, a key written as a plain identifier is a **literal string**, not the variable of that name:

```groovy
def key = 'environment'

def wrong = [key: 'dev']
def right = [(key): 'dev']

assert wrong['key'] == 'dev'
assert wrong['environment'] == null
assert right['environment'] == 'dev'
```

Write `[(key): 'dev']` if you want to use **the variable's value** as the key. You can access it with `map[key]` when the key name is also dynamic. For keys containing hyphens or spaces, wrap them in quotes: `['project-name': 'demo']`. When a key could collide with Map property/method names, prefer `map['class']` or `map.get('class')` to avoid ambiguity.

### 4.2. Pitfall: `GString` as a Map Key

When a Map stores keys using hashes, a `GString` does not have the same `hashCode` as a `String` with the same text. This easily causes bugs even though both values print identically in logs:

```groovy
def name = 'api'
def interpolatedKey = "module-${name}"

def unsafe = [:]
unsafe.put(interpolatedKey, 42)
assert unsafe.get('module-api') == null

def safe = [(interpolatedKey.toString()): 42]
assert safe['module-api'] == 42
```

If a key will be looked up using a plain string, convert `GString` to `String` before inserting it into the Map. Pay special attention when constructing Maps with interpolated module names, task names, or environments.

### 4.3. Iterating and Merging Maps

```groovy
def versions = [core: '1.0', api: '2.0']
def result = []

versions.each { key, value ->
    result << "${key}=${value}"
}

assert result == ['core=1.0', 'api=2.0']

def extended = versions + [web: '3.0']
assert extended == [core: '1.0', api: '2.0', web: '3.0']
assert versions == [core: '1.0', api: '2.0']
```

`Map.each { key, value -> ... }` iterates over each pair. The `+` operator creates a new resulting map; if you want to update in place, use `map[key] = value`, `put`, or `putAll`.

## 5. Named Arguments: Syntax That Looks Like Named Parameters

In Groovy, the following call looks like passing named `name` and `count` parameters:

```groovy
def describe(Map options) {
    return "${options.name} x ${options.count}"
}

assert describe(name: 'compile', count: 2) == 'compile x 2'
assert describe([name: 'compile', count: 2]) == 'compile x 2'
```

For ordinary methods, Groovy **collects the named pairs into a single Map** and passes that Map as **the first parameter** of the method. It does not automatically match parameter names of arbitrary methods. If a method only has `describe(String name, int count)`, calling `describe(name: 'compile', count: 2)` will not match that signature as it would in Python/Kotlin.

You can mix in positional arguments when the method takes a Map first:

```groovy
def repeatMessage(Map options, int times) {
    return ([options.label] * times).join(' | ')
}

assert repeatMessage(label: 'OK', 2) == 'OK | OK'
assert repeatMessage(2, label: 'OK') == 'OK | OK'
```

Although allowed, mixing the two styles makes code harder to read; when designing APIs, prefer consistent signatures and calling conventions. Groovy constructors may have their own named-property initialization rules, so do not generalize that behavior to conclude all methods accept named arguments.

### 5.1. Distinguishing Three Statement Styles in Gradle

```groovy
group = 'com.example'                   // Property assignment on Project
tasks.register('hello') { }            // Method taking a name and closure
def options = [format: 'text']          // Map literal
```

And the snippet:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

The `plugins`, `repositories`, and `dependencies` blocks come from **the Gradle API and closures/delegates**, not Map literals. `id 'java'` is a method call omitting parentheses; `implementation` is a method that adds a dependency once the `java` plugin has created that configuration. Simply seeing a `:` is not enough to conclude an expression is named arguments; you must know **the API signature** and closure context.

### 5.2. Special Warning: Dependency Map Notation Is Deprecated

Some older build scripts use:

```groovy
dependencies {
    // Legacy syntax shown to learn recognizing named arguments:
    implementation group: 'org.apache.commons',
                   name: 'commons-lang3',
                   version: '3.17.0'
}
```

Groovy collects `group/name/version` into a Map; older Gradle versions accepted that expression when adding a dependency. However, **map notation for external module dependencies was deprecated in Gradle 9.1**; current Gradle documentation states that this notation will no longer be supported in Gradle 10. For new builds, use:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

There is no contradiction: **Groovy still supports named arguments** for methods designed to accept a Map, while **Gradle's dependency API** is standardizing on string coordinates. See https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html and https://docs.gradle.org/current/userguide/best_practices_dependencies.html.

## 6. Integrated Practice with a Runnable `build.gradle`

In a Gradle project with the Wrapper, create or replace the `build.gradle` content **only in a dedicated practice directory** with the code below. Do not put this in `build.gradle.kts`.

```groovy
String renderOption(Map options) {
    return "${options.label} x${options.count}"
}

tasks.register('inspectGroovyDsl') {
    doLast {
        def app = 'portal'
        def modules = ['core', 'api', 'web']

        def selected = modules
            .findAll { it != 'web' }
            .collect { it.toUpperCase() }

        def options = [env: 'dev', retries: 2]

        def key = 'module'
        def dynamicMap = [(key): app]

        logger.quiet('literal: $app')
        logger.quiet("rendered: ${app}")
        logger.quiet("modules: ${selected.join(', ')}")
        logger.quiet("env: ${options.env}")
        logger.quiet("retries: ${options['retries']}")
        logger.quiet("dynamic: ${dynamicMap['module']}")
        logger.quiet("named: ${renderOption(label: 'sync', count: 2)}")
    }
}
```

Run on Linux/macOS:

```bash
./gradlew --quiet inspectGroovyDsl --console=plain
```

On Windows PowerShell:

```powershell
.\gradlew.bat --quiet inspectGroovyDsl --console=plain
```

Output printed by the task (with the exact code above):

```text
literal: $app
rendered: portal
modules: CORE, API
env: dev
retries: 2
dynamic: portal
named: sync x2
```

Output explanation:

- **literal:** single quotes preserve `$app` literally.
- **rendered:** double quotes interpolate `app` into `portal`.
- **modules:** `findAll` filters out `web`; `collect` converts to uppercase; `join` joins with a comma.
- **env/retries:** reads a Map via `.property` and `['key']`.
- **dynamic:** the Map key comes from the value of variable `key` via `(key)` syntax.
- **named:** `renderOption(label: 'sync', count: 2)` passes a Map to `renderOption(Map)`.

The task uses `doLast` so it only prints output during **task execution**, while Gradle evaluates the script during the configuration phase to register the task. The snippet declares no external plugins or dependencies, so the exercise requires no library downloads; you still need a compatible Gradle and Java version. To avoid extra output from lifecycle messages, pass `--quiet --console=plain`.

## 7. Connecting to Real-World Configuration Workflows

Groovy values can be evaluated immediately when Gradle configures the project. For example:

```groovy
def module = 'api'
def destination = "reports/${module}"
```

`destination` is constructed as a `GString` while the script is evaluated. If input data comes from a Gradle project property, environment variable, or another task's output, **do not treat string interpolation as an automatic lazy mechanism**. For APIs supporting `Provider` and `Property`, prefer wiring values through Gradle's lazy APIs rather than forcing them into strings prematurely.

Regarding collections and Maps, avoid mutating a shared mutable structure while configuring multiple projects/tasks unintentionally. When selecting modules or tasks, ordered lists and key–value maps are **data**, and do not automatically alter the dependency graph or task execution order unless you call the proper Gradle APIs.

Rules for reading DSL:

1. `'...'` is a literal, `"...${...}"` interpolates; `GString` can affect Map keys.
2. `[]` is an empty List, `[:]` is an empty Map.
3. `[key: value]` has the string key `'key'`; `[(key): value]` takes its key from a variable.
4. `foo(name: 'a')` for regular methods passes a Map; the method signature determines validity.
5. `repositories { ... }` is a Gradle closure block, not a Map.
6. For modern dependencies, use string coordinates `'group:name:version'` and avoid deprecated map notation.

## 8. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Writing `'v=${version}'` outputs literal `${version}` | Single quotes do not interpolate. | Use `"v=${version}"`. |
| `MissingPropertyException` when appending text to a variable | Ambiguous interpolation boundary. | Use `${name}-suffix`. |
| `def m = [key: x]` lacks key from variable `key` | Key in map literal is the literal string `key`. | Use `[(key): x]`. |
| Looking up a Map by `String` misses an interpolated key | Map key stores a `GString` with a different hash. | Call `toString()` before inserting the key. |
| Using `[]` as an empty Map | That is a List. | Use `[:]`. |
| Calling `collect` leaves the original list unchanged | `collect` returns a new result. | Assign the result to a variable; mutate intentionally if needed. |
| `foo(name: 'x')` cannot call `foo(String name)` | Named arguments form a Map, not named method parameters. | Declare a Map parameter or call `foo('x')`. |
| Gradle warns about deprecated dependency map notation | External dependency API no longer recommends named maps. | Use coordinate string `group:name:version`. |
| Copying Groovy DSL into `build.gradle.kts` fails | The two DSLs use different languages. | Rewrite using type-safe Kotlin syntax. |
| Using a dynamic String in configuration and expecting auto-updates | Regular `GString` freezes values, unlike `Provider`. | Use Gradle `Provider`/`Property` when lazy APIs are expected. |

## 9. Self-Check Exercises

**Exercise 1:** predict the results and verify with `assert`: `def name = 'api'`; `'mod=$name'`; `"mod=${name}"`; `"mod=${name.toUpperCase()}"`. Why do they yield different results from the same initial value?

**Exercise 2:** from the list `['core', 'api', 'web', 'test']`, filter out `test`, convert to uppercase, and join with `:`. Expected answer is `CORE:API:WEB`; verify the original list is unmodified.

**Exercise 3:** set `def key = 'environment'`. Compare `[key: 'dev']` and `[(key): 'dev']` using `assert map['environment']`.

**Exercise 4:** write `def label(Map options)` accepting `name` and `count`; call it as `label(name: 'compile', count: 3)`. If you change the method to `label(String name, int count)`, why does the old named-argument syntax no longer match?

**Exercise 5:** run task `inspectGroovyDsl`, change `modules` to `['core', 'api', 'web', 'docs']`, and then try removing `findAll`. Explain how the collection output line changes.

**Exercise 6:** read the legacy code `implementation group: 'g', name: 'a', version: '1'`. Identify the Map Groovy creates and rewrite it as `implementation 'g:a:1'` per modern Gradle recommendations.

## 10. Official Documentation

- Groovy Language Documentation — strings, GString, list/map literals, and named arguments: https://docs.groovy-lang.org/latest/html/documentation/
- Groovy Development Kit — collection/map operations, note on GString keys: https://docs.groovy-lang.org/latest/html/documentation/core-gdk.html
- Gradle Groovy Build Script Primer: https://docs.gradle.org/current/userguide/groovy_build_script_primer.html
- Gradle Writing Build Scripts — delegates, closures, project properties: https://docs.gradle.org/current/userguide/writing_build_scripts_intermediate.html
- Gradle Declaring Dependencies — dependency notation/deprecation: https://docs.gradle.org/current/userguide/declaring_dependencies_basics.html
- Gradle Best Practices for Dependencies: https://docs.gradle.org/current/userguide/best_practices_dependencies.html

Understanding `String`/`GString`, collections, `Map`, and named arguments helps you read Groovy DSL as rule-governed source code and verify which Gradle API receives each value.