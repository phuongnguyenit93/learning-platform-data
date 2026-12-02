# Fixing Javadoc Generation Errors Before Entering the Publishing Workflow

Javadoc is API documentation generated from Java source code and code comments. For a JVM library published via Maven Central, the **Javadoc JAR** is an important supporting artifact: IDEs and users can inspect class, method, parameter, return value, and exception descriptions without opening the source code. Therefore, Javadoc must be generated and verified before signing, bundling, and publishing the library.

Javadoc errors can stem from malformed comments, invalid HTML, links to non-existent types, missing dependencies on the classpath, wrong JDK, or encoding configuration. Some errors halt the documentation task completely; others only produce warnings while still leaving incomplete or broken documentation. This lesson shows how to read messages, pinpoint root causes, and fix them at the source to produce a consistent Javadoc JAR.

After this lesson, you will be able to:

- Explain the role of Javadoc and distinguish the Javadoc JAR from the main JAR and sources JAR.
- Run the Javadoc task standalone using Maven or Gradle to reproduce errors before publishing.
- Fix common errors in doc comments, HTML, tags, API references, dependencies, module paths, and encoding.
- Configure Javadoc plugins to validate documentation and produce a verifiable artifact.
- Make Javadoc generation a gate before signing and publishing to Maven Central.

## 1. Where does Javadoc sit in the library package?

A library version can be published with these files:

```text
date-utils-1.2.0.jar
date-utils-1.2.0-sources.jar
date-utils-1.2.0-javadoc.jar
date-utils-1.2.0.pom
```

| Artifact | Contents | Purpose |
|---|---|---|
Main JAR | `.class` bytecode and runtime resources | Used by the compiler/JVM when an application depends on the library |
Sources JAR | `.java` source files or corresponding JVM sources | Helps IDEs open source code and assist debugging |
Javadoc JAR | HTML, CSS, JavaScript, and API documentation index | Helps users look up APIs in an IDE or browser |
POM | Metadata and dependencies | Helps Maven identify the artifact and resolve dependencies |

The Javadoc JAR is a JAR file in ZIP format, yet its primary contents are **generated HTML documentation**, not bytecode for running a program. This file typically carries the `javadoc` classifier. Building the main JAR successfully does not prove Javadoc can also be built; the two tasks must be checked separately.

Javadoc is generated from comments of the form `/** ... */` attached to packages, classes, constructors, fields, or methods. Regular block comments `/* ... */` and line comments `// ...` are not doc comments. Contents are processed by the JDK's Javadoc tool, so the JDK used to run the build directly affects the result.

## 2. Reproducing errors by running the Javadoc task standalone

When a release build fails, first identify the **specific Javadoc task** and run it on its own. This isolates documentation errors from test, packaging, or upload failures.

### With Maven

Check the JDK and Maven in use:

```sh
mvn -version
```

Run the goal to generate HTML documentation:

```sh
mvn javadoc:javadoc
```

Run the goal to build the Javadoc JAR:

```sh
mvn javadoc:jar
```

In a multi-module project, you can run from the root directory and select the module to check; when a module depends on other modules in the same reactor, add `-am` to build required modules:

```sh
mvn -pl :date-utils -am javadoc:javadoc
```

The artifact name `date-utils` here is an example. Depending on project structure, you may need to run from the module or configure the appropriate profile.

### With Gradle

Check the Gradle Wrapper and JDK versions:

```sh
./gradlew --version
```

Run the module's Javadoc and Javadoc JAR tasks:

```sh
./gradlew :date-utils:javadoc --stacktrace
./gradlew :date-utils:javadocJar --stacktrace
```

On Windows, use `gradlew.bat` instead of `./gradlew`. The module name in the command is an example; replace it with the actual project path. If the project has not configured `withJavadocJar()`, the `javadocJar` task may not exist yet.

When reproducing an error, record:

- Full command, module, and task being executed.
- JDK, Maven, or Gradle Wrapper versions.
- The first meaningful error message along with the relevant stack trace.
- The module's source level, dependencies, and Javadoc options.

Do not look only at the final line such as `BUILD FAILURE`. The root cause usually lies in the first message such as `reference not found`, `malformed HTML`, `package ... does not exist`, or a source-file-not-found error.

## 3. Understanding DocLint check groups

The Javadoc tool on modern JDKs includes **DocLint** to detect issues in doc comments and documentation. Common check groups include:

| Group | What is checked | Example error |
|---|---|---|
`syntax` | Doc comment syntax and block/inline tags | Opening tag with invalid syntax or placed in the wrong position |
`html` | HTML structure inside comments | Unclosed HTML tag, improper nesting |
`reference` | Links and references to types/members | `{@link MissingType}` cannot be resolved |
`accessibility` | Certain HTML accessibility issues | HTML image missing appropriate alt text |
`missing` | Missing comments or documentation tags within check scope | Public API missing description or required tags |

Default check levels and how the `missing` group is applied can depend on the JDK and build options. To proactively enforce strict checks, you can pass `-Xdoclint:all`. Some projects choose `-Xdoclint:all,-missing` to keep syntax, HTML, reference, and accessibility checks while not yet requiring comments on every API. Agree on a project policy rather than disabling all of DocLint to hide errors.

**Warnings and errors are different.** A warning might not fail the task under current settings, yet it still signals subpar documentation quality. When publishing a public library, fix warnings affecting users and only relax conditions once the root cause is fully understood.

## 4. Fixing errors in doc comments and Javadoc tags

### 4.1. Using the right comment type

Javadoc only processes doc comments starting with a double asterisk after the slash:

```java
/**
 * Converts a date to an ISO-8601 string.
 */
public String format(LocalDate date) {
    return date.toString();
}
```

If you write `/* Converts a date ... */` or `// Converts a date ...`, that text is not used as API documentation for the member. Place the doc comment immediately before the declaration it describes; do not insert another declaration between the comment and the member.

### 4.2. Matching tags with the method signature

Example method with parameters, return value, and exceptions:

```java
/**
 * Parses JSON content and returns the root node.
 *
 * @param json the JSON content to parse
 * @return the node representing the JSON content
 * @throws IOException if the content cannot be read or parsed
 * @throws IllegalArgumentException if json is null or blank
 */
public JsonNode parse(String json) throws IOException {
    if (json == null || json.isBlank()) {
        throw new IllegalArgumentException("json must not be blank");
    }
    return objectMapper.readTree(json);
}
```

Rules to remember:

- Every parameter must have a matching `@param`; for generic type parameters, use `@param <T>`.
- Non-`void` methods should have `@return` describing the meaning of the value.
- Use `@throws` or `@exception` for exceptions meaningful to the API contract.
- Do not write `@return` for `void` methods.
- Tags must reside in the doc comment of the exact member; avoid copying tags from another method and leaving mismatched parameter names.

Generic example:

```java
/**
 * Returns the first value in the list.
 *
 * @param <T> element type
 * @param values input list
 * @return the first element
 * @throws IllegalArgumentException if the list is empty
 */
public <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("values must not be empty");
    }
    return values.get(0);
}
```

### 4.3. Writing inline tags with valid syntax

Common inline tags:

| Tag | Usage |
|---|---|
`{@code ...}` | Displays code snippets or variable/class names as code |
`{@literal ...}` | Displays text verbatim without processing as HTML/tags |
`{@link Type#method(...)}` | Creates a link to an API type or member |
`{@linkplain Type}` | Links while displaying as plain text |
`{@inheritDoc}` | Inherits documentation content from a parent declaration when appropriate |
`{@value #CONSTANT}` | Inserts the value of a supported constant |

Example:

```java
/**
 * Returns {@link String#trim()} after normalizing the input.
 * Null values are treated as {@code ""}.
 * The {@literal <T>} notation represents a generic type.
 */
```

If you write `{@link String#trimm()}` when no such method exists, DocLint may report an unresolvable reference. Check class names, packages, method names, and parameter counts and types. For overloaded methods, specify the exact signature so the link is unambiguous.

## 5. Fixing invalid HTML in Javadoc

Doc comments allow HTML for formatting documentation. Broken HTML is one of the most common reasons Javadoc tasks fail.

Incorrect example:

```java
/**
 * Usage steps:
 * <ul>
 *   <li>Create the object
 *   <li>Call the method
 * </ul>
 */
```

Close each element and form valid structure:

```java
/**
 * Usage steps:
 * <ul>
 *   <li>Create the object.</li>
 *   <li>Call the method.</li>
 * </ul>
 */
```

Common errors and fixes:

| Error | Fix |
|---|---|
Opening `<ul>` without closing `</ul>` | Close the list after the `<li>` items |
Improperly nested `<p>` or `<table>` tags | Check structure and close tags per valid HTML |
Writing `<` or `>` as plain text | Use `{@literal ...}`, `{@code ...}`, or appropriate HTML entities |
Using obsolete/invalid HTML attributes | Use HTML compatible with the running doclet/JDK |
Images missing descriptions | Add appropriate alt attributes if using HTML images |

For code examples with angle brackets, use `{@code List<String>}` rather than leaving that string as a raw HTML tag. For content that must render literally, `{@literal ...}` prevents Javadoc from interpreting special characters as markup.

Modern Javadoc generates HTML5; do not copy legacy markup from older HTML documentation without checking. If errors only appear after upgrading the JDK, read the DocLint messages and HTML rules of the Javadoc tool in the new JDK carefully.

## 6. Fixing missing types, packages, or API links

Messages such as `package ... does not exist`, `cannot find symbol`, or `reference not found` can come from several causes:

1. The dependency containing the referenced type is not on the **Javadoc classpath**.
2. Source code declares a package different from its directory path, or the module is excluded from documentation scope.
3. The class, method, or parameter name in `{@link}`/`@see` is wrong.
4. The Java module does not have a properly configured module path, or the package is not exported per module design.
5. Documentation links to an external API, yet its index/package list file cannot be reached.

### Checking dependencies

With Maven, inspect the dependency graph and confirm the library containing the referenced type is in the project configuration:

```sh
mvn dependency:tree
mvn javadoc:javadoc
```

With Gradle:

```sh
./gradlew :date-utils:dependencies --configuration compileClasspath
./gradlew :date-utils:javadoc --stacktrace
```

Not every Javadoc error is fixed by adding a dependency. If it is just a typo in `{@link}`, fix the reference. If a dependency is genuinely missing, add it to the right module and configuration.

### Checking Java modules

For projects using `module-info.java`, verify that modules passed to Javadoc declare appropriate `requires` and `exports`. An unexported internal package should not be treated as a public API for users to browse. Module path settings for the doclet must be compatible with the JDK and project layout.

### Checking links to external documentation

If Javadoc generates links to Java SE or third-party APIs, the build may depend on network access and external docs. Confirm URLs/versions are correct and the build machine can reach the doc index source. For network-restricted CI environments, cached reference docs and offline link configuration can be used; do not arbitrarily delete links if they are part of the API experience.

## 7. Fixing JDK, source level, and encoding errors

Javadoc runs using the build's JDK, so the **actual JDK version** matters more than the JDK version you think the IDE uses.

Check:

```sh
java -version
mvn -version
./gradlew --version
```

Common causes:

- Build runs with an older JDK than the source level or APIs required by the code.
- IDE uses one JDK while CI uses another; errors only surface during release.
- The Javadoc tool does not recognize newer source syntax or required module APIs.
- Comments contain Vietnamese characters while source encoding, input encoding, and HTML output encoding are inconsistent.

Standardize the JDK/toolchain between developer machines and CI. If the project compiles with Java 17, configure both compiler and Javadoc to run under matching toolchains; setting source/target in the compiler alone does not guarantee the Javadoc process uses the same JDK if the build has separate settings.

For Vietnamese text, explicitly configure:

- **Input encoding**: how source files and comments are read, usually UTF-8.
- **HTML charset**: character set used by browsers/IDEs to display docs.
- **Doc encoding**: encoding of the generated HTML files.

If configuration is missing, documentation may generate successfully yet Vietnamese diacritics appear garbled or corrupted. Inspect the generated HTML directly rather than relying solely on the exit code.

## 8. Configuring Maven to build and verify the Javadoc JAR

For Maven projects with `<packaging>jar</packaging>`, add `maven-javadoc-plugin` to generate and attach the Javadoc JAR:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.11.2</version>
            <configuration>
                <encoding>UTF-8</encoding>
                <charset>UTF-8</charset>
                <docencoding>UTF-8</docencoding>
                <doclint>all</doclint>
                <failOnError>true</failOnError>
            </configuration>
            <executions>
                <execution>
                    <id>attach-javadocs</id>
                    <phase>package</phase>
                    <goals>
                        <goal>jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Key settings:

- `encoding` reads sources as UTF-8.
- `charset` and `docencoding` define encoding for generated docs.
- `doclint` selects check groups; `all` enforces full checks, including the missing group as supported by the Javadoc tool.
- `failOnError` keeps the build in a failed state if Javadoc errors exist, ensuring errors are caught before release.
- The `jar` goal builds Javadoc and packages it as an artifact with classifier `javadoc`.

After fixing doc comments, run:

```sh
mvn clean javadoc:javadoc
mvn clean package
```

With the execution bound to the `package` phase, the second command builds the Javadoc JAR during packaging. Expected filenames:

```text
target/
├── date-utils-1.2.0.jar
└── date-utils-1.2.0-javadoc.jar
```

If the project also configures `maven-source-plugin`, the sources JAR is created separately. Running `mvn clean verify` is the standard lifecycle check before releasing; ensure the Javadoc goal is bound to the lifecycle as configured above.

**Do not** set `doclint=none` or `failOnError=false` just to make a build green without understanding the error. If a project has one check group that does not fit current policy, you can relax just that group, e.g., `all,-missing`, while documenting the reason and keeping syntax/HTML/reference checks active.

## 9. Configuring Gradle to build the Javadoc JAR

For library projects using Kotlin DSL, the `java-library` plugin provides APIs to attach the Javadoc JAR to the Java component:

```kotlin
plugins {
    id("java-library")
    id("maven-publish")
}

group = "com.example"
version = "1.2.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
    withJavadocJar()
}

tasks.withType<Javadoc>().configureEach {
    options.encoding = "UTF-8"
    options.charSet = "UTF-8"
    options.docEncoding = "UTF-8"
    options.addBooleanOption("Xdoclint:all", true)
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

This is an illustrative configuration for a Java library; the `com.example` namespace must be replaced with a verified namespace before releasing. `withJavadocJar()` creates the `javadocJar` task and adds the Javadoc artifact to the Java component used by the publication. Encoding settings ensure Vietnamese documentation renders consistently; `Xdoclint:all` instructs the Javadoc tool to check DocLint groups.

Run:

```sh
./gradlew :date-utils:javadoc --stacktrace
./gradlew :date-utils:javadocJar --stacktrace
```

If publication needs to be checked in Maven local:

```sh
./gradlew :date-utils:publishToMavenLocal
```

The publish task requires corresponding publications/repositories in the build. With the `maven-publish` config in the example, `publishToMavenLocal` uses Maven local to inspect artifacts; this action does not mean uploading to Maven Central.

Expected files in the build directory:

```text
date-utils/build/
├── docs/javadoc/
└── libs/
    ├── date-utils-1.2.0.jar
    └── date-utils-1.2.0-javadoc.jar
```

The `docs/javadoc/` path is Gradle's common default Javadoc output; the actual location can vary by task configuration. Verify that the JAR artifact was created and attached to the publication rather than checking only the HTML folder.

## 10. Quick diagnostic table

| Message or symptom | Cause to check | Remediation |
|---|---|---|
`error: malformed HTML` | Malformed HTML structure inside doc comment | Close tags, fix HTML nesting, use Javadoc tags for code/literal |
`reference not found` | Wrong `{@link}`, `@see`, or type/member name | Check imports, packages, method signatures, and dependencies |
`package ... does not exist` | Missing dependency or package not in source/module path | Check compile/Javadoc classpath, modules, and source roots |
`unknown tag` | Tag not recognized by Javadoc tool or taglets | Fix tag, configure taglets/custom tags if truly needed |
`@param name not found` | Tag name does not match parameter or type parameter | Compare with method signature and fix the exact name |
`@return cannot be used here` | `@return` placed on a `void` method or in the wrong place | Remove tag or fix doc per return type |
Garbled Vietnamese characters | Inconsistent source/HTML encoding | Set UTF-8 for source, charset, and docencoding; open HTML to verify |
Javadoc passes locally yet fails in CI | Different JDK, profiles, dependencies, or doc paths | Compare JDK/toolchain, build commands, and repositories |
HTML builds fine yet no Javadoc JAR exists | Only HTML Javadoc goal ran, packaging goal missed or `withJavadocJar()` not enabled | In Maven run `javadoc:jar`; in Gradle enable `withJavadocJar()` and run `javadocJar` |
External doc link fails to resolve | Cannot fetch doc index or wrong URL/version | Fix link or configure offline link/cache appropriately |

## 11. Pre-publish troubleshooting workflow

1. **Run the Javadoc task standalone.** Use Maven `javadoc:javadoc` or Gradle `javadoc` to capture the original error message.
2. **Confirm the environment.** Compare JDK, toolchain, source level, encoding, and module settings between local and CI.
3. **Fix at the source.** Fix doc comments, tags, HTML, API references, dependencies, or source paths. Only relax DocLint with a clear reason while retaining critical checks.
4. **Build the Javadoc JAR.** Use Maven `javadoc:jar` or Gradle `javadocJar` and verify exact name/classifier.
5. **Open and inspect contents.** Confirm HTML contains the index page, needed packages/classes, working links, and properly rendered Vietnamese text.
6. **Test the publication.** With Maven, run the lifecycle binding the Javadoc goal; with Gradle, check the Java component or `publishToMavenLocal`. Compare the main JAR, sources JAR, Javadoc JAR, and POM.
7. **Proceed to release only when the Javadoc gate passes.** Only then run signing, upload, and release verification per the project's Maven Central workflow.

## 12. Self-check exercises

**Exercise 1.** A method has signature `public String format(LocalDate date)`, yet its doc comment contains `@param input`. Why does DocLint report an error?

**Answer:** The parameter name in the tag does not exist in the method signature. Change it to `@param date` and accurately describe the parameter's meaning.

**Exercise 2.** A Maven build produces the main JAR, yet `date-utils-1.2.0-javadoc.jar` is missing. What must be checked?

**Answer:** Confirm whether `maven-javadoc-plugin` is configured with the `jar` goal, whether the execution is bound to the lifecycle, and whether the build ran through that phase. The `javadoc:javadoc` goal only generates HTML documentation, not the packaged Javadoc JAR.

**Exercise 3.** Javadoc succeeds on a personal machine yet CI reports `reference not found`. What should be compared?

**Answer:** JDK/toolchain, source sets/module paths, dependencies and build profiles, external doc link configurations, as well as the Javadoc plugin version. Then run the exact same command on both environments to reproduce.

**Exercise 4.** Should `doclint=none` be set to bypass HTML errors?

**Answer:** No. Fix the malformed HTML. Only exclude a specific check group after confirming which warnings fall outside project policy; never turn off all checks to hide errors before release.

A compliant Javadoc JAR must be generated from the release's exact sources and JDK, have valid API links, well-formed HTML, accurate encoding, and be attached to the same artifact version. Checking these before signing and uploading ensures library consumers receive documentation matching the API they use.
