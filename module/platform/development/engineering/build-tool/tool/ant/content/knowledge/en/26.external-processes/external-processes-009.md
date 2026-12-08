# Writing Scripts with script, scriptdef, and Adding JSR-223 Engines for the Target JDK

## Objectives

Apache Ant can run a piece of code inside a buildfile or define a new task using a scripting language. The two related tasks are:

- **script** executes a script snippet right at its declaration site. Its content can be written directly in XML or placed in a separate file.
- **scriptdef** defines a new Ant task using a script. Once declared, that task can be invoked like other Ant tasks and accept attributes or nested elements defined by the author.

Both tasks can use languages supported by Apache BSF or JSR-223. JSR-223 provides the API for Java to discover and execute script engines; it does not supply engines for every language by itself. Therefore, besides the JDK and Ant, the build needs the corresponding engine and that engine's runtime dependencies.

This is especially important for JavaScript. Nashorn used to be bundled with the JDK, but was removed starting in JDK 15. A buildfile using JavaScript via JSR-223 on JDK 15 or later must add an external engine, such as GraalJS, along with the required libraries for the chosen engine version.

## 1. When Should You Use script or scriptdef?

### 1.1. Using script for a Short Processing Block

The `script` task fits when you need to execute a small piece of logic inside a target, for example:

- Reading properties and producing conditional messages.
- Iterating over the results of a resource collection.
- Calling a Java API that built-in Ant tasks cannot express directly.
- Creating another Ant task based on computed data.
- Connecting several processing steps that would become overly verbose in XML.

Example:

~~~xml
<project name="script-example" default="show" basedir=".">
    <property name="application.name" value="Sample App"/>
    <property name="release.version" value="2.4.0"/>

    <target name="show">
        <script language="groovy" manager="javax">
            def name = project.getProperty("application.name")
            def version = project.getProperty("release.version")
            self.log("Preparing " + name + " version " + version)
        </script>
    </target>
</project>
~~~

The script retrieves values from the Ant `Project` and logs through the task instance. The `project` variable references the running project; `self` references the `script` task itself.

### 1.2. Using scriptdef When Logic Needs Reuse

If the same logic is called across multiple targets or buildfiles, you can package it as a custom task using `scriptdef`.

For example, instead of repeating file-check logic in several places, define a `require-file` task:

~~~xml
<scriptdef name="require-file"
           language="groovy"
           manager="javax">
    <attribute name="path"/>
    <![CDATA[
        def path = attributes.get("path")
        if (path == null || path.trim().isEmpty()) {
            self.fail("Attribute path is required")
        }

        def file = new File(path)
        if (!file.isFile()) {
            self.fail("Required file does not exist: " + path)
        }

        self.log("Verified file: " + file.absolutePath)
    ]]>
</scriptdef>

<target name="verify-release">
    <require-file path="dist/sample-app.jar"/>
    <require-file path="dist/checksums/sample-app.sha256"/>
</target>
~~~

Once defined, `require-file` is used like a normal Ant task. The task can be called multiple times with different `path` values.

### 1.3. Comparing the Two Tasks

| Criterion | script | scriptdef |
|---|---|---|
| Purpose | Run a code snippet inline | Define a new Ant task |
| How invoked | Placed directly inside a target | Declared once, then invoked by task name |
| Parameters | Reads properties, references, or exposed beans | Declares its own attributes and nested elements |
| Reusability | Usually requires duplication or extracting script to a file | Can be invoked repeatedly as a task |
| Best suited for | Short logic specific to one target | Repeated logic across the build |
| Extensibility | Can access the Ant Project API | Can encapsulate a custom task interface |

Do not use `script` merely to replace standard built-in Ant tasks such as `copy`, `javac`, `jar`, or `condition`. Built-in tasks are generally easier to read, easier to diagnose, and have fewer engine dependencies.

If `scriptdef` logic becomes complex, stateful, needs unit testing, or is shared across many projects, consider writing a custom Java task instead. `scriptdef` is great for encapsulating small logic or prototyping, but is not always the best long-term choice for a large component.

## 2. How Ant Runs Scripts

### 2.1. The language Attribute

Both `script` and `scriptdef` require the `language` attribute. Its value must be a language name recognized by the scripting manager and corresponding engine.

Example:

~~~xml
<script language="groovy" manager="javax">
    println("Hello from Groovy")
</script>
~~~

The language name is not necessarily the script file extension. It is usually mapped to one or more names advertised by `ScriptEngineFactory`. For instance, a JavaScript engine may register aliases such as `javascript`, `JavaScript`, or `js`.

If the engine does not register the alias used by the buildfile, Ant will fail to locate the engine even if the JAR is on the machine. Verify the names advertised by the engine rather than guessing from filenames.

### 2.2. The manager Attribute

Since Ant 1.7, both tasks support the `manager` attribute to select the execution mechanism:

| Value | Behavior |
|---|---|
| auto | Tries BSF first; if no suitable BSF engine exists, uses JSR-223 |
| bsf | Uses the Apache BSF scripting manager |
| javax | Uses the JSR-223 scripting manager via the `javax.script` API |

The default is `auto`. If the project has selected a specific JSR-223 engine, setting `manager="javax"` makes the configuration explicit and avoids an extra BSF engine in the environment changing the selection.

Example:

~~~xml
<script language="groovy" manager="javax">
    println("Run through JSR-223")
</script>
~~~

If using BSF:

~~~xml
<script language="jython" manager="bsf">
    print "Run through BSF"
</script>
~~~

Not every language has an engine for both managers. Check the documentation of both the engine and your Ant version.

### 2.3. The JSR-223 API and the Engine Are Two Separate Components

The JDK provides the Java Scripting API in the `javax.script` package. This API includes classes such as:

- `ScriptEngineManager`: finds engines and creates an engine by name.
- `ScriptEngineFactory`: describes an engine, its language name, and aliases.
- `ScriptEngine`: evaluates a script snippet.
- `Compilable`: supports precompiling scripts if the engine implements this interface.
- `Invocable`: allows invoking functions or methods in the script if supported by the engine.

However, having the API does not mean the JDK includes built-in engines for JavaScript, Groovy, or Python.

A JSR-223 engine is a separate implementation. Once the engine is installed, `ScriptEngineManager` discovers it via Java's service provider mechanism, typically through metadata inside the JAR at `META-INF/services/javax.script.ScriptEngineFactory`.

Conceptually:

~~~text
Ant <script> / <scriptdef>
          |
          v
    Scripting manager
       /       \
      /         \
    BSF       JSR-223
                 |
                 v
        ScriptEngineManager
                 |
                 v
          ScriptEngine
                 |
                 v
        Scripting language
~~~

If only the JDK is present without a matching engine, the JSR-223 manager still exists, yet cannot execute that language.

## 3. Which Engine Does Each JDK Need?

### 3.1. JavaScript on JDK 8 through JDK 14

Nashorn was the JavaScript engine bundled in JDK 8 through JDK 14. You could use the `script` task with the `javax` manager:

~~~xml
<script language="javascript" manager="javax">
    var message = "Hello from JavaScript";
    self.log(message);
</script>
~~~

Nashorn was deprecated for removal in JDK 11 and removed in JDK 15. Therefore, a buildfile that runs on JDK 8 or 11 may fail to find a JavaScript engine when upgraded to JDK 17, 21, or newer JDKs.

Do not mistake the continued presence of the `javax.script` package in the JDK for the JavaScript engine still being present. The JSR-223 API can still be used to load external engines.

### 3.2. JavaScript on JDK 15 and Later

For JDK 15+, an external JavaScript engine supporting JSR-223 must be installed. GraalJS is a common choice used to replace buildfiles that previously ran on Nashorn.

GraalJS may register aliases such as `Graal.js`, `js`, `JavaScript`, and `javascript`, depending on version and packaging. Use an engine version compatible with your project's JDK and Ant versions.

Apache Ant notes that GraalJS is not a 100% drop-in compatible replacement for Nashorn. Scripts relying on Nashorn-specific APIs or compatibility behaviors may need adjustments when switching engines.

Required components depend on the GraalJS version. Ant documentation lists libraries such as the JavaScript engine, JSR-223 script engine, GraalVM SDK, Truffle API, regex, and ICU. Some newer releases require module-path configuration for the JSR-223 engine. Do not simply copy a single JAR and assume all dependencies are satisfied.

### 3.3. Other Languages Such as Groovy or Python

JSR-223 is not limited to JavaScript. Other engines can be used if a compatible implementation exists, for example:

- Groovy with the module providing the JSR-223 engine.
- Python via Jython if the version is suitable and provides the corresponding engine.
- Ruby or other languages if a JSR-223-supporting implementation exists.

Distinguish between a language and an engine. Installing a language runtime or adding an ordinary library JAR does not guarantee a `ScriptEngineFactory` is provided. Confirm that the specific engine supports JSR-223 and can be discovered by `ScriptEngineManager`.

### 3.4. Decision Table by JDK

| Environment | JavaScript Engine | How to Configure |
|---|---|---|
| JDK 8–10 | Nashorn built in | Can use `manager="javax"` and `language="javascript"` |
| JDK 11–14 | Nashorn present but deprecated | Can continue using during transition; plan replacement |
| JDK 15+ | Nashorn removed | Add an external JSR-223 engine such as GraalJS |
| Any JDK with Groovy engine | Matching Groovy JSR-223 engine | Install engine and runtime dependencies, then use `language="groovy"` |
| Any JDK with another engine | Depends on implementation | Verify aliases, JDK version, and engine loading method |

Do not use this table as a substitute for the engine's compatibility matrix. The same language can have multiple engine releases with different JDK requirements.

## 4. Adding the Engine to Ant's Classpath

### 4.1. Locations Where Libraries Can Be Installed

Ant can load optional libraries and scripting engines from several locations:

- `ANT_HOME/lib`: libraries shared across all builds run with that Ant installation.
- `.ant/lib` in the user's home directory: libraries for the account running Ant.
- `-lib` command-line argument: adds libraries for a single run or project.
- Task-specific classpath on `script` or `scriptdef`: suitable when the project wants to declare engine dependencies itself.

Ant documentation recommends managing dependencies through Ant's mechanisms rather than adding all JARs to the system-wide `CLASSPATH` environment variable. Putting JARs into a global `CLASSPATH` can cause other Java applications to unintentionally see unneeded libraries.

### 4.2. Adding via -lib

Example running Ant and adding an engine directory:

~~~text
ant -lib lib/script-engine -f build.xml run-script
~~~

If the engine has multiple dependent JARs, place all required JARs in the directory or loaded locations. For libraries distributed as modules or requiring the module path, follow the engine's specific instructions; `-lib` only appends to Ant's classpath and does not automatically replace module-path configurations.

### 4.3. Adding via ANT_HOME/lib or User .ant/lib

Libraries can be installed into `ANT_HOME/lib` so every build using the same Ant installation sees the engine. This fits centrally managed CI environments, but record the engine version to avoid developer machines and CI using different versions.

The `.ant/lib` directory in a user's home applies only to that account. If builds run under a service account or a different CI runner, libraries installed in a personal home directory will not appear automatically.

### 4.4. Using the Task's Classpath

The `script` task supports `classpath` and `classpathref` attributes. This classpath is used as the context classloader for the script and to locate the language implementation:

~~~xml
<path id="script.engine.classpath">
    <fileset dir="lib/script-engine">
        <include name="*.jar"/>
    </fileset>
</path>

<target name="run-script">
    <script language="groovy"
            manager="javax"
            classpathref="script.engine.classpath">
        println("Engine is available")
    </script>
</target>
~~~

This lets the buildfile explicitly declare the script engine libraries the target needs. It also avoids installing libraries manually into each user's home directory.

The `scriptdef` task also supports `classpath` and `classpathref`. One `Path` can be shared across multiple definitions:

~~~xml
<scriptdef name="validate-input"
           language="groovy"
           manager="javax"
           classpathref="script.engine.classpath">
    <attribute name="file"/>
    <![CDATA[
        def file = new File(attributes.get("file"))
        if (!file.isFile()) {
            self.fail("Input file does not exist")
        }
        self.log("Input file is ready")
    ]]>
</scriptdef>
~~~

The classpath must include the engine and required runtime dependencies. If the engine is loaded via module path rather than classpath, configure the JVM according to the engine version's requirements.

### 4.5. Using fetch.xml to Obtain Ant's Optional Dependencies

Ant includes `fetch.xml` to download most libraries required by optional tasks:

~~~text
ant -f fetch.xml -Ddest=system
~~~

This command is typically run from the Ant installation directory. It can fetch Ant's optional libraries, but does not mean every third-party scripting engine or every GraalJS version is installed automatically.

Check the Library Dependencies table in Ant's installation documentation and the corresponding engine's documentation. With external engines, additional transitive libraries or custom setup may be required.

## 5. Configuring GraalJS for Ant

### 5.1. Managing the Correct Set of JARs

On JDK 15 and later, when using GraalJS via JSR-223, you need the corresponding `ScriptEngine` implementation and GraalJS runtime. The dependency set varies by GraalVM/GraalJS version.

Library names you may encounter in documentation and distributions include:

| Component | Role |
|---|---|
| JavaScript engine | Executes the JavaScript language |
| JSR-223 script engine | Provides the `ScriptEngineFactory` class for Java to discover the engine |
| GraalVM SDK / Polyglot | APIs and runtime supporting the language |
| Truffle API | Guest language execution framework |
| Regex runtime | Supports the engine's regular expressions |
| ICU | Supports certain Unicode and locale features |

Do not take a JAR list from an old GraalJS version and reuse it unchanged for a new version. Use dependency metadata for the exact release, ideally through Maven/Ivy or a version-pinned dependency resolution workflow.

### 5.2. Declaring a Path in Ant

If the selected GraalJS version supports classpath loading, you can declare a `Path` containing the resolved JARs:

~~~xml
<path id="graaljs.classpath">
    <fileset dir="lib/graaljs">
        <include name="*.jar"/>
    </fileset>
</path>

<target name="run-javascript">
    <script language="javascript"
            manager="javax"
            classpathref="graaljs.classpath">
        var File = Java.type("java.io.File");
        var file = new File("build/output.jar");
        self.log("Output exists: " + file.isFile());
    </script>
</target>
~~~

This example illustrates the task structure; the `lib/graaljs` directory must contain the complete compatible engine and runtime dependencies. Some modern GraalJS releases require the JSR-223 engine on the module path. In that case, configure JVM/module path according to GraalJS documentation rather than relying solely on `classpathref`.

### 5.3. Java Interoperability Syntax

Nashorn and GraalJS share many similarities but are not identical. Example of `Java.type` syntax:

~~~javascript
var File = Java.type("java.io.File");
var file = new File("build/output.jar");
print(file.exists());
~~~

Scripts using Nashorn-specific APIs like `nashorn:mozilla_compat.js` or relying on `JavaAdapter` behavior may require updates. Check the Nashorn Migration Guide when porting legacy scripts to GraalJS.

### 5.4. Java Access Permissions from GraalJS

Ant has built-in support enabling scripts to access Ant objects. Ant documentation describes enabling appropriate GraalJS access permissions so scripts can use Ant objects and default Nashorn compatibility mode in supported configurations.

Broad Java access lets a script perform many of the same operations a Java task can perform. Therefore, only run scripts from trusted sources. Do not treat JSR-223 or GraalJS as a sandbox for running code supplied by external users.

## 6. Writing Scripts Directly in build.xml

### 6.1. Inline Scripts and CDATA

When a script contains characters such as `<`, `>`, or XML special characters, wrap the content in `CDATA`:

~~~xml
<script language="groovy" manager="javax">
    <![CDATA[
        def version = project.getProperty("release.version")
        if (version == null || version.trim().isEmpty()) {
            throw new org.apache.tools.ant.BuildException(
                "Property release.version is required"
            )
        }
        self.log("Release version: " + version)
    ]]>
</script>
~~~

`CDATA` prevents the XML parser from interpreting script contents as markup. Do not place the closing `CDATA` sequence inside the script without appropriate escaping.

### 6.2. Extracting Scripts to Separate Files

When a script is longer than a few lines, place it in a separate file:

~~~text
project/
├── build.xml
└── scripts/
    └── check-release.groovy
~~~

Contents of `check-release.groovy`:

~~~groovy
def version = project.getProperty("release.version")
if (version == null || version.trim().isEmpty()) {
    throw new org.apache.tools.ant.BuildException(
        "Property release.version is required"
    )
}
self.log("Release version: " + version)
~~~

Buildfile:

~~~xml
<script language="groovy"
        manager="javax"
        src="scripts/check-release.groovy"
        encoding="UTF-8"
        classpathref="script.engine.classpath"/>
~~~

The `encoding` attribute is supported since Ant 1.10.2. If omitted, Ant uses the JVM default encoding. For source files containing diacritics or multilingual content, specify `UTF-8` explicitly.

### 6.3. Accessing Properties and References

The `script` task can access the Project API via the `project` variable. Example:

~~~xml
<property name="source.dir" location="src"/>
<path id="compile.path">
    <pathelement location="lib/example.jar"/>
</path>

<script language="groovy" manager="javax">
    def sourceDir = project.getProperty("source.dir")
    def compilePath = project.getReference("compile.path")

    self.log("Source directory: " + sourceDir)
    self.log("Compile path reference: " + compilePath)
</script>
~~~

Calling `project.getProperty` and `project.getReference` is clearer than relying on variables automatically generated for every property or reference.

## 7. setbeans and Ant Objects Inside Scripts

### 7.1. setbeans on the script Task

The `script` task has a `setbeans` attribute. When `true`, Ant exposes properties, references, and targets with valid names to the script as variables.

The default for `script` is `true`. Example:

~~~xml
<property name="message" value="Hello"/>

<script language="groovy" manager="javax" setbeans="true">
    self.log(message)
</script>
~~~

If `setbeans="false"`, only `project` and `self` are exposed by this mechanism. In that case, retrieve properties via `project.getProperty`:

~~~xml
<script language="groovy" manager="javax" setbeans="false">
    def message = project.getProperty("message")
    self.log(message)
</script>
~~~

For large buildfiles, `setbeans="false"` helps avoid variable name collisions and makes the data the script uses explicit.

### 7.2. setbeans on scriptdef

`scriptdef` also supports `setbeans`, but its default differs from `script`. Starting in Ant 1.10.13, `scriptdef` defaults to `false` to preserve compatibility with legacy behavior. If you need to access properties, references, or targets as variables, set `setbeans="true"` explicitly.

Do not assume `script` and `scriptdef` share the same default value for `setbeans`.

### 7.3. The Two Special Variables project and self

- `project` represents the Ant `Project` executing the build.
- `self` represents the currently running task instance.

Inside `scriptdef`, `self` can be used to log and call `self.fail(message)` to throw a `BuildException` when input data is invalid. Inside a normal `script`, `self.log` can be used for logging and a Java `BuildException` can be thrown when the target must fail.

## 8. Defining New Tasks with scriptdef

### 8.1. Declaring Attributes

`scriptdef` allows declaring attributes accepted by the new task:

~~~xml
<scriptdef name="require-version"
           language="groovy"
           manager="javax"
           setbeans="false">
    <attribute name="value"/>
    <![CDATA[
        def version = attributes.get("value")
        if (version == null || version.trim().isEmpty()) {
            self.fail("Attribute value must not be empty")
        }
        self.log("Using version " + version)
    ]]>
</scriptdef>

<target name="prepare-release">
    <require-version value="2.4.0"/>
</target>
~~~

Attributes are accessed via the `attributes` collection. Unsupplied values may return `null`; the script must check for them if the value is required.

### 8.2. Attribute and Element Names Are Lowercased

Ant converts attribute and nested element names to lowercase when placing them into the `attributes` and `elements` collections.

For example, if you declare:

~~~xml
<attribute name="ReleaseVersion"/>
~~~

then the script accesses it via:

~~~groovy
attributes.get("releaseversion")
~~~

Do not use `"ReleaseVersion"` as the key when reading the collection. Declare attribute names in lowercase from the start to avoid confusion.

### 8.3. Default Values for Attributes

Since Ant 1.10.13, a `scriptdef` attribute can declare `default`:

~~~xml
<scriptdef name="require-file"
           language="groovy"
           manager="javax">
    <attribute name="path"/>
    <attribute name="minsize" default="1"/>
    <![CDATA[
        def path = attributes.get("path")
        def minSize = Long.parseLong(attributes.get("minsize"))

        def file = new File(path)
        if (!file.isFile()) {
            self.fail("File does not exist: " + path)
        }
        if (file.length() < minSize) {
            self.fail("File is smaller than the required size")
        }
        self.log("File check passed")
    ]]>
</scriptdef>
~~~

If you need to run on Ant older than 1.10.13, do not use the `default` attribute; handle `null` values in the script.

### 8.4. Accepting Nested Elements

`scriptdef` can support nested elements such as `fileset` or `path`:

~~~xml
<scriptdef name="report-files"
           language="groovy"
           manager="javax">
    <attribute name="label"/>
    <element name="fileset" type="fileset"/>
    <![CDATA[
        def label = attributes.get("label")
        def sets = elements.get("fileset")

        if (sets == null || sets.isEmpty()) {
            self.fail("At least one fileset is required")
        }

        self.log("Report: " + label)
        self.log("Fileset count: " + sets.size())

        for (int i = 0; i < sets.size(); i++) {
            def fileset = sets.get(i)
            self.log("Base directory: " + fileset.getDir(project))
        }
    ]]>
</scriptdef>

<target name="inspect">
    <report-files label="Java sources">
        <fileset dir="src">
            <include name="**/*.java"/>
        </fileset>
        <fileset dir="generated-src">
            <include name="**/*.java"/>
        </fileset>
    </report-files>
</target>
~~~

The `elements` collection may hold multiple instances of the same nested element. Therefore, `elements.get("fileset")` returns a list and the script can iterate over it by index.

If no nested element is passed, the collection lookup may return `null`. Check before calling `size` or accessing elements.

### 8.5. self.text and Direct Nested Text

`scriptdef` can accept text directly inside the task. That content can be read via `self.text`:

~~~xml
<scriptdef name="print-message"
           language="groovy"
           manager="javax">
    <![CDATA[
        self.log("Message: " + self.text)
    ]]>
</scriptdef>

<target name="show">
    <print-message>
        Build is preparing the release.
    </print-message>
</target>
~~~

This fits when the custom task receives a simple text block. If data is structured, attributes or nested elements are usually clearer.

### 8.6. Using Namespaces to Avoid Task Name Collisions

`scriptdef` supports the `uri` attribute to place the task in its own namespace:

~~~xml
<project name="scriptdef-namespace"
         xmlns:custom="https://example.org/ant/custom">
    <scriptdef name="check-file"
               uri="https://example.org/ant/custom"
               language="groovy"
               manager="javax">
        <attribute name="path"/>
        <![CDATA[
            def file = new File(attributes.get("path"))
            if (!file.isFile()) {
                self.fail("File not found")
            }
        ]]>
    </scriptdef>

    <target name="verify">
        <custom:check-file path="dist/app.jar"/>
    </target>
</project>
~~~

Namespaces prevent collisions with tasks of the same name provided by Ant or another Antlib.

## 9. Advanced Options of scriptdef

### 9.1. The src and encoding Attributes

You can put `scriptdef` code in a separate file using the `src` attribute. Ant supports `encoding` starting from version 1.10.2:

~~~xml
<scriptdef name="validate-release"
           language="groovy"
           manager="javax"
           src="scripts/validate-release.groovy"
           encoding="UTF-8"
           classpathref="script.engine.classpath"/>
~~~

This separates processing logic from XML and is more convenient when scripts span many lines.

### 9.2. compiled

Since Ant 1.10.2, `scriptdef` has a `compiled` attribute. When `true`, Ant attempts to compile the script before first execution when `manager` is `javax` and the engine implements `javax.script.Compilable`:

~~~xml
<scriptdef name="check-name"
           language="groovy"
           manager="javax"
           compiled="true">
    <attribute name="value"/>
    <![CDATA[
        def value = attributes.get("value")
        if (value == null || value.trim().isEmpty()) {
            self.fail("value is required")
        }
    ]]>
</scriptdef>
~~~

Precompilation can reduce overhead when the task is invoked repeatedly, though it only takes effect if the engine supports `Compilable`. The default is `false`. Benchmark performance before enabling it because not every engine implements this capability.

### 9.3. loaderRef

The `loaderRef` attribute allows multiple `scriptdef` definitions to share the classloader created from the declared classpath:

~~~xml
<scriptdef name="task-one"
           language="groovy"
           manager="javax"
           classpathref="script.engine.classpath"
           loaderRef="shared.script.loader">
    <![CDATA[
        self.log("Task one")
    ]]>
</scriptdef>

<scriptdef name="task-two"
           language="groovy"
           manager="javax"
           classpathref="script.engine.classpath"
           loaderRef="shared.script.loader">
    <![CDATA[
        self.log("Task two")
    ]]>
</scriptdef>
~~~

This can avoid creating multiple classloaders for the same engine library set when many definitions exist. Only share a loader when the scripts actually use the same compatible dependency set.

### 9.4. Resource Collections as Script Sources

Since Ant 1.7.1, `scriptdef` can load scripts from a nested resource collection. This is useful when scripts reside in resources managed by a `FileSet`, `Path`, or another collection.

For regular builds, pointing `src` to a script file is usually easier to read. A resource collection fits when the project already manages scripts as a resource group.

## 10. Complete Example: Using scriptdef to Verify an Artifact Before Packaging

The following example defines a task checking that an artifact exists, meets a minimum size, and has the expected extension.

~~~xml
<project name="scripted-release" default="verify" basedir=".">
    <property name="artifact.file" location="dist/sample-app.jar"/>
    <property name="minimum.bytes" value="1024"/>

    <path id="script.engine.classpath">
        <fileset dir="lib/script-engine">
            <include name="*.jar"/>
        </fileset>
    </path>

    <scriptdef name="verify-artifact"
               language="groovy"
               manager="javax"
               classpathref="script.engine.classpath">
        <attribute name="file"/>
        <attribute name="minbytes" default="1"/>
        <![CDATA[
            def path = attributes.get("file")
            def minBytes = Long.parseLong(attributes.get("minbytes"))

            if (path == null || path.trim().isEmpty()) {
                self.fail("file attribute is required")
            }

            def artifact = new File(path)
            if (!artifact.isFile()) {
                self.fail("Artifact does not exist: " + path)
            }

            if (!artifact.name.endsWith(".jar")) {
                self.fail("Expected a JAR artifact")
            }

            if (artifact.length() < minBytes) {
                self.fail("Artifact is smaller than the required size")
            }

            self.log("Artifact verified: " + artifact.name)
            self.log("Size: " + artifact.length() + " bytes")
        ]]>
    </scriptdef>

    <target name="verify">
        <verify-artifact file="${artifact.file}"
                         minbytes="${minimum.bytes}"/>
    </target>
</project>
~~~

This example assumes the Groovy JSR-223 library and its dependencies are installed in `lib/script-engine`. If using another engine, adjust `language`, `manager`, and classpath accordingly.

The `verify-artifact` task can be invoked in multiple targets without duplicating the script snippet. If multiple artifact types need checking, add attributes or nested elements rather than writing another nearly identical task.

## 11. Verifying Whether a JSR-223 Engine Is Loaded

### 11.1. Using ScriptEngineManager

You can write a small Java program to list the engines visible to the JVM:

~~~java
import javax.script.ScriptEngineFactory;
import javax.script.ScriptEngineManager;

public class ListScriptEngines {
    public static void main(String[] args) {
        ScriptEngineManager manager = new ScriptEngineManager();

        for (ScriptEngineFactory factory : manager.getEngineFactories()) {
            System.out.println(
                factory.getEngineName() + " : " + factory.getNames()
            );
        }

        if (args.length > 0
                && manager.getEngineByName(args[0]) == null) {
            throw new IllegalStateException(
                "No JSR-223 engine found for: " + args[0]
            );
        }
    }
}
~~~

Run the program with a classpath/module path matching Ant's environment. To check JavaScript, pass the alias used by the buildfile, such as `javascript`.

The output shows which engines were discovered and which aliases can be used. If no matching engine is found, check the classpath, module path, and service provider metadata in the JARs.

### 11.2. Checking from the Buildfile Itself

You can add a target testing the engine via the `script` task:

~~~xml
<target name="check-script-engine">
    <script language="groovy"
            manager="javax"
            classpathref="script.engine.classpath">
        self.log("JSR-223 engine is available")
    </script>
</target>
~~~

Run this target before `scriptdef` or release targets. If the task reports no engine found, the issue lies in the engine environment or classloader loading rather than necessarily inside the script's content.

### 11.3. Checking Ant and Optional Libraries

The command:

~~~text
ant -diagnostics
~~~

displays information about the Ant installation, loaded JARs, and certain optional tasks. This is a helpful step when `script` or `scriptdef` is not recognized or when Ant cannot see dependent libraries.

You can also run `fetch.xml` to obtain most of Ant's optional libraries:

~~~text
ant -f fetch.xml -Ddest=system
~~~

Remember that `fetch.xml` does not guarantee installing every third-party language engine. JSR-223 engines must still be added according to the specific engine's documentation.

## 12. Common Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ant does not recognize `script` or `scriptdef` task | Missing optional component or required Ant library | Check Ant version, optional dependencies, and `ant -diagnostics` |
| Unable to create script engine | No engine found matching `language` | Check engine JARs, aliases, and `manager` |
| Script runs on JDK 11 yet fails on JDK 17 | Project relied on Nashorn, which was removed | Add an external engine such as GraalJS and update the script |
| JSR-223 API present yet JavaScript cannot run | Only `javax.script` API exists, no engine | Install a JSR-223 implementation |
| Engine is on application classpath yet Ant cannot find it | Engine is not in the classloader used by the task | Use `classpath`/`classpathref` on `script` or `-lib`/`ANT_HOME/lib` |
| ClassNotFoundException when initializing engine | Missing transitive dependency or version mismatch | Resolve all engine dependencies |
| `ScriptEngineManager` does not list engine | Missing service provider metadata or module not loaded | Check `META-INF/services`, classpath/module path, and engine name |
| `language` mismatch | Used filename or a name that is not an engine alias | List `ScriptEngineFactory.getNames()` |
| Groovy syntax error | Engine or Groovy version incompatible with script | Check Groovy version and syntax |
| JavaScript errors on `Java.type` or Nashorn APIs | Legacy script depends on Nashorn-specific syntax | Read migration guide and update script for the new engine |
| `scriptdef` cannot read attribute | Key case mismatch or attribute not declared | Use lowercase keys and check `attributes.get` |
| Nested element returns `null` | Element not passed or wrong element name | Check `elements.get` before accessing |
| `self.fail` cannot be called | Wrong `self` variable or script not executed via `scriptdef` | Check task definition and context |
| `scriptdef` behaves differently from `script` | `setbeans` has different defaults | Set `setbeans` explicitly and use `project`/`self` |
| Script runs too slowly when invoked many times | Engine re-initializes or recompiles script | Evaluate `compiled`/`loaderRef` if supported by engine |
| Script-created target hits location error | Dynamically created target lacks its own `Location` | Assign a valid and distinct `Location` to each target |

## 13. Security and Maintainability

### 13.1. Scripts Run with the Privileges of the Ant Process

Scripts can access the Ant Project API, create tasks, read files, and invoke Java APIs. They can do almost anything a Java task can do.

Therefore:

- Only run scripts stored in the repository or from trusted sources.
- Do not execute scripts downloaded from URLs or supplied by external users without control.
- Do not treat JSR-223 as a sandbox.
- Do not grant broad secrets or access permissions to the build if the script does not need them.
- Limit `setbeans` when you do not need to expose all properties and references.
- Avoid writing sensitive information to logs.

### 13.2. Keep Script Logic Small and Focused

A good script performs one clear job: validating data, transforming lists, calling an API, or coordinating an operation lacking a corresponding task.

If a script has to manage substantial state, construct dependency graphs itself, drive dozens of tasks, or span hundreds of lines of logic, consider:

- Converting the logic into a custom Java task.
- Extracting the script into an independently tested module.
- Using standard Ant tasks or an Antlib if the functionality already exists.
- Separating configuration from processing code.

### 13.3. Pin Engine Versions

Do not let the build automatically use whichever engine happens to exist on a machine. Manage engine versions and accompanying dependencies in the build environment.

This ensures:

- Developer machines and CI use the same language runtime.
- Behavior changes are avoided when the JDK is upgraded.
- Builds remain reproducible.
- Root causes are easier to identify when an engine introduces compatibility changes.

For GraalJS, pin the same release line across engine and runtime modules. Do not mix JARs from different versions.

### 13.4. Use Consistent Encoding

Script files may contain Unicode characters, Vietnamese diacritics, or multilingual resource names. Specify `UTF-8` encoding for `src` when your Ant version supports the `encoding` attribute. Also save the script file in the exact encoding declared.

## 14. Best Practices

- Use standard Ant tasks before deciding to write a script.
- Use `script` for short, target-specific logic.
- Use `scriptdef` to package repeated logic into a task with clear attributes and nested elements.
- Choose `manager="javax"` or `manager="bsf"` explicitly when consistent behavior is needed.
- Verify `language` matches an alias advertised by `ScriptEngineFactory`.
- Distinguish the JSR-223 API from the language execution engine.
- On JDK 15+, do not assume Nashorn still exists.
- Add GraalJS or an appropriate engine along with all dependencies at matching versions.
- Use the task's `classpathref` when you want the buildfile to manage engine dependencies itself.
- If the engine requires the module path, configure the JVM per engine documentation; `classpathref` does not replace module path.
- Use `src` and `UTF-8` encoding for long scripts or scripts containing Unicode.
- Use `CDATA` for inline scripts containing XML special characters.
- Set `setbeans` explicitly; prefer `false` if only `project` and `self` are needed.
- Check for `null` when reading attributes or nested elements.
- Use `self.fail` inside `scriptdef` to fail the build intentionally.
- Only enable `compiled` when the engine supports `Compilable` and provides a measurable benefit.
- Use `loaderRef` when multiple `scriptdef` definitions share the same engine classpath.
- Run only trusted scripts because scripts can access Java and Ant APIs.
- Verify engines with `ScriptEngineManager` before deploying to CI.

## 15. Self-Check Before Using Scripts in a Build

Before introducing `script` or `scriptdef` into the main build, answer:

1. Can this logic be accomplished with standard Ant tasks?
2. Do we need to run a one-off script snippet or define a reusable new task?
3. Does the chosen engine belong to BSF or JSR-223?
4. Is `manager` set explicitly?
5. Does `language` match an alias registered by the engine?
6. Does the target JDK include that engine built in, or must an external engine be added?
7. If running on JDK 15+, do JavaScript scripts still depend on Nashorn?
8. Are the engine JARs and dependencies loaded onto the right classpath or module path?
9. Does `ScriptEngineManager` detect the engine in the CI environment?
10. Does `setbeans` need to be `true`, or are `project` and `self` sufficient?
11. Has `scriptdef` declared all required attributes and nested elements?
12. Does the script check for `null` values or invalid inputs?
13. Are `src` and `UTF-8` encoding needed to manage long scripts?
14. Does the engine support `Compilable` before enabling `compiled`?
15. What sensitive operations could the script perform with the Ant process's privileges?
16. Are engine and JDK versions pinned consistently between developer machines and CI?

`script` executes script logic inside a target; `scriptdef` packages logic into a new Ant task; JSR-223 provides the mechanism for Java to discover and invoke engines. When the right engine is configured for the target JDK, classpath/module path are controlled, and scripts remain well scoped, Ant can extend builds with scripting languages while preserving a readable buildfile structure.

## References

- [Apache Ant — Script Task](https://ant.apache.org/manual/Tasks/script.html)
- [Apache Ant — Scriptdef Task](https://ant.apache.org/manual/Tasks/scriptdef.html)
- [Apache Ant — Installing Ant and Library Dependencies](https://ant.apache.org/manual/install.html)
- [Oracle — Java Scripting API](https://docs.oracle.com/en/java/javase/12/scripting/java-scripting-api.html)
- [Oracle — JDK 15 Release Notes: Removal of Nashorn](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html)
- [GraalJS — Run GraalJS on a Stock JDK](https://github.com/oracle/graaljs/blob/master/docs/user/RunOnJDK.md)
- [GraalVM — ScriptEngine (JSR-223)](https://www.graalvm.org/jdk25/reference-manual/js/ScriptEngine/)
