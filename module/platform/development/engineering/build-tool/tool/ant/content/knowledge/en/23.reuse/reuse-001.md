# Defining Reusable Task Sequences with macrodef in Apache Ant

When multiple targets in a build file need to perform the same group of operations, you may end up repeating tasks such as creating directories, compiling, copying resources, running tests, and logging. If each place declares a nearly identical copy, modifying the workflow becomes tedious and can easily produce inconsistent behavior.

Apache Ant provides the **macrodef** task to define a new task from an existing sequence of tasks. A macro can accept parameters, receive nested tasks from the caller, and insert them at the appropriate position in its body. Once defined, you invoke the macro like a regular Ant task.

For example, instead of writing the same `javac` block in multiple targets, you can define a `compile-java` macro once and pass the source directory and output directory on each invocation.

## 1. What is macrodef?

`macrodef` is a task used to create a custom task from other Ant tasks. Macros do not require writing a Java class or creating a separate plugin. You describe the sequence of operations in XML, declare the values that the sequence needs to receive, and then invoke the macro name wherever appropriate.

A basic macro has three parts:

1. The new task name.
2. The attributes and elements that the caller is allowed to pass in.
3. The `sequential` section containing the tasks to be executed.

General structure:

~~~xml
<macrodef name="task-name">
    <attribute name="input"/>
    <element name="extra-tasks" optional="true"/>

    <sequential>
        <echo message="Input: @{input}"/>
        <extra-tasks/>
    </sequential>
</macrodef>
~~~

Once defined, the macro can be invoked:

~~~xml
<task-name input="sample">
    <extra-tasks>
        <mkdir dir="build/sample"/>
    </extra-tasks>
</task-name>
~~~

When Ant executes the invocation, the `input` value is substituted into the `@{input}` position; the content inside `extra-tasks` is placed at the corresponding placeholder position. The tasks inside `sequential` run in the order they appear.

### 1.1. macrodef must be defined before use

Typically, `macrodef` is declared at the project level, outside of targets:

~~~xml
<project name="macro-demo" default="build" basedir=".">

    <macrodef name="say-build">
        <attribute name="message"/>
        <sequential>
            <echo message="BUILD: @{message}"/>
        </sequential>
    </macrodef>

    <target name="build">
        <say-build message="Starting compilation"/>
    </target>

</project>
~~~

A macro definition is part of the project configuration. Macro invocations can reside inside a target and execute when that target runs.

Do not place a `macrodef` definition inside a target as if it were a runtime operation. Define the task first, then invoke the task inside the targets that need it.

### 1.2. A macro is not a new target

A macro creates a new task, not a new target. Therefore:

- A macro can be invoked from multiple targets.
- A macro invocation runs the tasks inside its `sequential` body.
- A macro does not have a `depends` attribute like a target.
- A macro does not create an independent project or a separate property scope.
- Properties, path references, and resources of the current project are still used according to standard Ant rules.

If you need to manage dependency ordering between major build phases, use `target` and `depends`. If you need to encapsulate a small sequence of operations for reuse, `macrodef` is the right choice.

## 2. Declaring and using attributes

An attribute is a string parameter passed into a macro when invoked. Inside the macro body, an attribute is referenced using the `@{name}` syntax.

Example:

~~~xml
<macrodef name="make-dir">
    <attribute name="path"/>

    <sequential>
        <mkdir dir="@{path}"/>
        <echo message="Created directory: @{path}"/>
    </sequential>
</macrodef>

<target name="prepare">
    <make-dir path="build/classes"/>
    <make-dir path="build/reports"/>
</target>
~~~

Both invocations use the same procedure while passing different `path` values. When you need to change how directories are created or how logging is formatted, you only need to edit the macro definition.

### 2.1. Required attributes

When an attribute is declared without `default`, the caller must pass a value:

~~~xml
<macrodef name="compile-source">
    <attribute name="src"/>
    <attribute name="dest"/>

    <sequential>
        <mkdir dir="@{dest}"/>
        <javac
            srcdir="@{src}"
            destdir="@{dest}"
            includeantruntime="false"/>
    </sequential>
</macrodef>
~~~

Valid invocation:

~~~xml
<compile-source src="src/main/java" dest="build/classes"/>
~~~

If `src` or `dest` is omitted, Ant reports an error because the macro is missing a required attribute. This declaration style is useful when omitting a parameter would prevent the operation from executing properly.

### 2.2. Attributes with default values

You can use the `default` attribute to provide a value when the caller omits that attribute:

~~~xml
<macrodef name="compile-source">
    <attribute name="src"/>
    <attribute name="dest"/>
    <attribute name="encoding" default="UTF-8"/>
    <attribute name="debug" default="true"/>

    <sequential>
        <mkdir dir="@{dest}"/>
        <javac
            srcdir="@{src}"
            destdir="@{dest}"
            encoding="@{encoding}"
            debug="@{debug}"
            includeantruntime="false"/>
    </sequential>
</macrodef>
~~~

You can invoke it without declaring `encoding` and `debug`:

~~~xml
<compile-source src="src/main/java" dest="build/classes"/>
~~~

Or override the default values on a specific invocation:

~~~xml
<compile-source
    src="src/legacy"
    dest="build/legacy-classes"
    encoding="ISO-8859-1"
    debug="false"/>
~~~

Default values make a macro easier to use when most invocations share the same configuration. Only put values into `default` that can genuinely be used safely across different call sites.

### 2.3. Describing attributes

You can add `description` to explain the meaning of a parameter directly in the definition:

~~~xml
<macrodef name="copy-resource">
    <attribute name="source" description="Source file to copy"/>
    <attribute name="destination" description="Target directory to receive the file"/>
    <sequential>
        <copy file="@{source}" todir="@{destination}"/>
    </sequential>
</macrodef>
~~~

`description` does not change how the macro runs. It helps readers of the build file understand the meaning of each attribute without tracing every invocation.

### 2.4. Attributes differ from Ant properties

The `@{name}` syntax is a `macrodef` placeholder. It differs from Ant property syntax:

| Syntax | Purpose |
|---|---|
| Dollar-brace property reference | Reads the value of an Ant property. |
| `@{attribute}` | Inserts the attribute value of the current macro invocation. |

Example:

~~~xml
<property name="build.root" location="build"/>

<macrodef name="compile-module">
    <attribute name="module"/>
    <sequential>
        <javac
            srcdir="src/@{module}"
            destdir="${build.root}/@{module}"
            includeantruntime="false"/>
    </sequential>
</macrodef>

<target name="compile">
    <compile-module module="core"/>
    <compile-module module="web"/>
</target>
~~~

The `build.root` property is a shared project configuration. The `module` attribute varies per invocation. Combining both separates shared configuration from operation-specific parameters.

## 3. Accepting nested tasks with element

Attributes are suitable for single values such as paths, module names, encodings, or boolean flags. When you want the caller to pass in a group of tasks or structured XML configuration, declare an `element`.

An element is declared using the `<element>` tag inside `macrodef`. Inside the macro body, use a tag with the same name as the insertion placeholder.

### 3.1. Required elements

Example of a macro that accepts a group of tasks to run after creating a directory:

~~~xml
<macrodef name="prepare-and-run">
    <attribute name="workdir"/>
    <element name="steps"/>

    <sequential>
        <mkdir dir="@{workdir}"/>
        <steps/>
    </sequential>
</macrodef>
~~~

When invoking the macro, the `steps` element must be provided:

~~~xml
<prepare-and-run workdir="build/generated">
    <steps>
        <echo message="Preparing generated sources"/>
        <copy todir="build/generated">
            <fileset dir="src/generated-template"/>
        </copy>
    </steps>
</prepare-and-run>
~~~

The content inside `steps` is inserted at the `<steps/>` position in `sequential`. The macro executes `mkdir` first, and then runs `echo` and `copy`.

Elements allow callers to pass flexible task structures without creating separate attributes for every option.

### 3.2. Optional elements

If some invocations do not need additional tasks, declare `optional="true"`:

~~~xml
<macrodef name="compile-with-options">
    <attribute name="src"/>
    <attribute name="dest"/>
    <element name="compiler-options" optional="true"/>

    <sequential>
        <mkdir dir="@{dest}"/>
        <javac
            srcdir="@{src}"
            destdir="@{dest}"
            includeantruntime="false">
            <compiler-options/>
        </javac>
    </sequential>
</macrodef>
~~~

Invocation without `compiler-options`:

~~~xml
<compile-with-options src="src/main/java" dest="build/classes"/>
~~~

Invocation with `compiler-options`:

~~~xml
<compile-with-options src="src/main/java" dest="build/classes">
    <compiler-options>
        <compilerarg value="-Xlint:unchecked"/>
        <compilerarg value="-parameters"/>
    </compiler-options>
</compile-with-options>
~~~

In this example, the `compilerarg` elements are placed inside `javac` at the `compiler-options` position. Optional elements allow a macro to support simple cases without forcing every caller to provide an empty block.

The placeholder name in `macrodef` must match the declared element name. If you declare an element named `compiler-options` but use a different name inside `sequential`, Ant cannot substitute the content into the right place.

### 3.3. Using multiple elements

A macro can declare multiple elements to receive different groups of content:

~~~xml
<macrodef name="copy-and-verify">
    <attribute name="source"/>
    <attribute name="destination"/>
    <element name="copy-options" optional="true"/>
    <element name="after-copy" optional="true"/>

    <sequential>
        <copy file="@{source}" todir="@{destination}">
            <copy-options/>
        </copy>
        <after-copy/>
    </sequential>
</macrodef>
~~~

Invocation:

~~~xml
<copy-and-verify
    source="config/app.properties"
    destination="build/config">
    <copy-options>
        <filterset>
            <filter token="ENVIRONMENT" value="staging"/>
        </filterset>
    </copy-options>
    <after-copy>
        <echo message="Configuration copied"/>
    </after-copy>
</copy-and-verify>
~~~

The `copy-options` group configures the `copy` task. The `after-copy` group runs after the copy finishes. Separating element groups by role makes invocations easier to read when a macro has multiple extension points.

## 4. Implicit elements for accepting tasks directly

In some macros, you want the caller to place child tasks directly inside the macro invocation without wrapping them in a separately named element. In that case, you can declare an element with `implicit="true"`.

Example:

~~~xml
<macrodef name="with-build-log">
    <attribute name="label"/>
    <element name="body" implicit="true"/>

    <sequential>
        <echo message="Starting: @{label}"/>
        <body/>
        <echo message="Finished: @{label}"/>
    </sequential>
</macrodef>
~~~

Invoking the macro:

~~~xml
<with-build-log label="copy resources">
    <copy todir="build/resources">
        <fileset dir="src/main/resources"/>
    </copy>
    <echo message="Resource copy step completed"/>
</with-build-log>
~~~

The direct child tasks of `with-build-log` are captured by the implicit element `body` and inserted at `<body/>`.

This makes invocations concise, especially when the macro acts as a wrapper: logging before and after, setting up an environment, or performing cleanup around a group of tasks.

A macro should have only one implicit element. If you need multiple content groups with distinct names and positions, declare regular elements so callers can distinguish them.

## 5. Accepting text content with text

When the input is plain text rather than XML tasks, `macrodef` can declare a `text` element.

Example creating a message-logging macro:

~~~xml
<macrodef name="build-message">
    <attribute name="level" default="INFO"/>
    <text name="message" trim="true"/>

    <sequential>
        <echo message="[@{level}] @{message}"/>
    </sequential>
</macrodef>
~~~

Invoking the macro:

~~~xml
<build-message level="INFO">Compiling application</build-message>
<build-message level="WARN">Optional configuration was not found</build-message>
~~~

The text between the opening and closing tags is placed into the `@{message}` placeholder. The `trim="true"` attribute removes leading and trailing whitespace before substitution.

If trimming is not needed, omit this attribute to preserve whitespace as passed. Text is suitable for messages, descriptive labels, or simple content snippets; if you need to pass Ant tasks or XML structures, use `element`.

## 6. Substitution and expansion rules

When using `macrodef`, distinguish between three stages:

1. Ant parses the build file and processes properties according to the configuration mechanism.
2. When a macro is invoked, attributes and elements are received from the call site.
3. The macro substitutes placeholders in its body and executes the resulting task sequence.

Understanding substitution rules helps avoid errors when passed values contain syntax resembling placeholders or properties.

### 6.1. Using @{...} in the right place

Example:

~~~xml
<macrodef name="show-path">
    <attribute name="directory"/>
    <sequential>
        <echo message="Directory is @{directory}"/>
    </sequential>
</macrodef>
~~~

Inside the macro body, `@{directory}` is a placeholder. When invoked:

~~~xml
<show-path directory="build/classes"/>
~~~

Ant replaces the placeholder with `build/classes`.

If you mistakenly write a dollar-brace reference for `directory`, Ant will look for a property named `directory`. That property is not automatically created by a macro attribute. Use the right syntax for the right data type.

### 6.2. Escaping placeholder syntax with @@{

If the macro body needs to output a literal string shaped like `@{name}`, you can escape the leading character by writing `@@{`:

~~~xml
<macrodef name="show-syntax">
    <sequential>
        <echo message="Use @@{attribute} to refer to a macro attribute"/>
    </sequential>
</macrodef>
~~~

This syntax lets the macro emit placeholder syntax as literal text instead of treating it as an attribute to be substituted.

### 6.3. doubleexpanding on attributes

An attribute in `macrodef` can have the `doubleexpanding` attribute. By default, an attribute value undergoes property expansion a second time when the macro is expanded. Set `doubleexpanding="false"` if you want to prevent that second expansion for the attribute value.

Example:

~~~xml
<property name="release.name" value="stable"/>

<macrodef name="print-value">
    <attribute name="value" doubleexpanding="false"/>
    <sequential>
        <echo message="Value: @{value}"/>
    </sequential>
</macrodef>
~~~

This attribute is useful when a passed value contains a string resembling property syntax and you need to preserve that string during macro expansion.

Only disable `doubleexpanding` when you understand the passed data. If the macro needs to continue expanding property references inside the attribute value, keep the default.

## 7. Practical example: reusable Java compilation macro

A build file often compiles multiple parts of an application. The basic steps are the same: create the output directory, invoke `javac`, set encoding, keep debug information, and add a classpath if needed.

You can define a macro that accepts source, destination, and an optional element containing dependencies:

~~~xml
<macrodef name="compile-java">
    <attribute name="src"/>
    <attribute name="dest"/>
    <attribute name="encoding" default="UTF-8"/>
    <attribute name="debug" default="true"/>
    <element name="dependencies" optional="true"/>

    <sequential>
        <mkdir dir="@{dest}"/>

        <javac
            srcdir="@{src}"
            destdir="@{dest}"
            encoding="@{encoding}"
            debug="@{debug}"
            includeantruntime="false">
            <dependencies/>
        </javac>
    </sequential>
</macrodef>
~~~

Declare a shared path:

~~~xml
<path id="main.compile.classpath">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>
~~~

Invoke the macro for main source code:

~~~xml
<compile-java
    src="src/main/java"
    dest="build/classes"/>
~~~

Invoke the macro for source code requiring libraries:

~~~xml
<compile-java
    src="src/integration/java"
    dest="build/integration-classes"
    debug="true">
    <dependencies>
        <classpath refid="main.compile.classpath"/>
    </dependencies>
</compile-java>
~~~

Both invocations use the same compilation workflow. The second invocation passes an additional classpath via the `dependencies` element; the first invocation omits this element.

## 8. Practical example: test-running macro with optional configuration

You can use `macrodef` to standardize how tests are executed across modules. For example, all modules need to fork the JVM, halt the build on test failure, and save reports to a dedicated directory.

~~~xml
<macrodef name="run-junit-tests">
    <attribute name="test-classes"/>
    <attribute name="report-dir"/>
    <element name="test-classpath"/>

    <sequential>
        <mkdir dir="@{report-dir}"/>

        <junit
            fork="true"
            forkmode="once"
            printsummary="yes"
            haltonfailure="true">
            <test-classpath/>
            <formatter type="plain"/>
            <batchtest todir="@{report-dir}">
                <fileset dir="@{test-classes}">
                    <include name="**/*Test.class"/>
                </fileset>
            </batchtest>
        </junit>
    </sequential>
</macrodef>
~~~

Declare the test classpath:

~~~xml
<path id="core.test.classpath">
    <pathelement location="build/classes"/>
    <pathelement location="build/test-classes"/>
    <fileset dir="lib/test">
        <include name="*.jar"/>
    </fileset>
</path>
~~~

Invoke the macro:

~~~xml
<target name="test-core">
    <run-junit-tests
        test-classes="build/test-classes"
        report-dir="build/reports/core">
        <test-classpath>
            <classpath refid="core.test.classpath"/>
        </test-classpath>
    </run-junit-tests>
</target>
~~~

Here the `test-classpath` element serves as an extension point for the caller to supply the appropriate classpath. If another module has its own set of libraries, simply declare a different path and pass it to the same macro.

Examples using Ant's `junit` task require the JUnit library and the corresponding Ant JUnit component on Ant's classpath. The macro only encapsulates the task invocation; it does not install test libraries on its own.

## 9. Complete example: multi-module build using macrodef

Suppose an application has two independent modules:

~~~text
project/
├── build.xml
├── src/
│   ├── core/
│   │   └── com/example/core/
│   └── cli/
│       └── com/example/cli/
└── build/
~~~

Define the `compile-java` macro at the project level and invoke it from targets:

~~~xml
<project name="macro-multi-module" default="compile-all" basedir=".">

    <property name="build.dir" location="build"/>

    <macrodef name="compile-java">
        <attribute name="src"/>
        <attribute name="dest"/>
        <attribute name="encoding" default="UTF-8"/>
        <element name="dependencies" optional="true"/>

        <sequential>
            <mkdir dir="@{dest}"/>
            <javac
                srcdir="@{src}"
                destdir="@{dest}"
                encoding="@{encoding}"
                includeantruntime="false"
                debug="true">
                <dependencies/>
            </javac>
        </sequential>
    </macrodef>

    <path id="cli.classpath">
        <pathelement location="${build.dir}/core"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="compile-core">
        <compile-java
            src="src/core"
            dest="${build.dir}/core"/>
    </target>

    <target name="compile-cli" depends="compile-core">
        <compile-java
            src="src/cli"
            dest="${build.dir}/cli">
            <dependencies>
                <classpath refid="cli.classpath"/>
            </dependencies>
        </compile-java>
    </target>

    <target name="compile-all" depends="compile-cli">
        <echo message="All modules compiled"/>
    </target>

</project>
~~~

Execution flow:

~~~text
clean (if invoked separately)
        |
        v
compile-core
        |
        v
compile-cli
        |
        v
compile-all
~~~

The `compile-cli` target depends on `compile-core` because CLI code needs the compiled classes of `core`. The macro only standardizes the `javac` operation; dependencies between stages are still expressed through target `depends`.

Running the build:

~~~bash
ant clean
ant compile-all
~~~

You can add a new module by adding a target that calls `compile-java` with the corresponding `src` and `dest`. If that module needs a classpath, pass the `dependencies` element.

## 10. Combining macrodef with shared build files

When multiple build files in the same project need to use a group of macros, you can place the definitions in a separate XML file and load that file with `import`.

Example structure:

~~~text
project/
├── build.xml
├── build/
│   └── macros.xml
└── src/
~~~

File `build/macros.xml`:

~~~xml
<project name="shared-macros">
    <macrodef name="ensure-dir">
        <attribute name="path"/>
        <sequential>
            <mkdir dir="@{path}"/>
        </sequential>
    </macrodef>

    <macrodef name="copy-resources">
        <attribute name="source"/>
        <attribute name="destination"/>
        <sequential>
            <mkdir dir="@{destination}"/>
            <copy todir="@{destination}">
                <fileset dir="@{source}"/>
            </copy>
        </sequential>
    </macrodef>
</project>
~~~

Main `build.xml` file:

~~~xml
<project name="application" default="prepare" basedir=".">
    <import file="build/macros.xml"/>

    <target name="prepare">
        <ensure-dir path="build/classes"/>
        <copy-resources
            source="src/main/resources"
            destination="build/resources"/>
    </target>
</project>
~~~

`import` loads macro and target definitions from another file into the current project. For shared macro libraries, use descriptive names and avoid task name collisions across imported files.

When splitting files, relative paths inside tasks must be resolved carefully. Use appropriate properties or `location` so the build runs reliably even when invoked from a different working directory.

## 11. How do macrodef, presetdef, and antcall differ?

All three mechanisms help reuse configuration or operations, but they solve different problems.

| Mechanism | Primary purpose | When to use |
|---|---|---|
| `macrodef` | Defines a new task consisting of a task sequence, with parameters and nested elements. | When multiple places need to execute the same task workflow. |
| `presetdef` | Creates a version of an existing task with some default attributes or configuration pre-set. | When you only need to standardize how an existing task is configured. |
| `antcall` | Calls another target in the same build using Ant's target invocation mechanism. | When you want to execute a build stage already modeled as a target. |

`presetdef` example:

~~~xml
<presetdef name="project-echo">
    <echo level="info" encoding="UTF-8"/>
</presetdef>

<target name="show">
    <project-echo message="Build started"/>
</target>
~~~

`presetdef` creates a pre-configured version of the `echo` task. It does not encapsulate a sequence of multiple tasks like `macrodef`.

`antcall` example:

~~~xml
<target name="prepare">
    <mkdir dir="build"/>
</target>

<target name="compile">
    <antcall target="prepare"/>
    <echo message="Compile sources"/>
</target>
~~~

When you only need to invoke a prerequisite target, using `depends` is usually clearer than `antcall`. `macrodef` is suitable when you want to encapsulate a small sequence of operations into a parameterized task for reuse in many places.

## 12. Limitations and considerations when designing macros

### 12.1. Macros do not create a separate property scope

Tasks inside a macro run within the current project. Properties set inside a macro still obey Ant's property rules, including the rule that regular properties can only be set once.

Do not treat macro attributes as local variables that can override global properties. Attributes are simply values substituted into the macro body upon invocation.

### 12.2. Avoid fixed IDs that may collide

If a macro declares a task with a fixed `id`, multiple invocations can cause ID collisions or hard-to-manage references.

Example of why you should not repeat a fixed ID inside a macro:

~~~xml
<macrodef name="create-path">
    <sequential>
        <path id="temporary.path">
            <pathelement location="build/classes"/>
        </path>
    </sequential>
</macrodef>
~~~

If an ID is needed, pass the ID through an attribute:

~~~xml
<macrodef name="create-path">
    <attribute name="path-id"/>
    <attribute name="location"/>
    <sequential>
        <path id="@{path-id}">
            <pathelement location="@{location}"/>
        </path>
    </sequential>
</macrodef>
~~~

Invocation:

~~~xml
<create-path path-id="core.path" location="build/core"/>
<create-path path-id="web.path" location="build/web"/>
~~~

Ensure every generated ID is unique within the project.

### 12.3. Do not overuse macros for a single simple operation

If you only need to call `mkdir` once, a macro can make the build file longer and harder to follow. Macros are valuable when the same workflow is used repeatedly or when you want to provide a stable interface over complex steps.

### 12.4. Name attributes and elements by role

Names like `arg1`, `arg2`, `item`, or `extra` do not help readers understand the data. Use meaningful names such as `source`, `destination`, `classpath`, `compiler-options`, or `after-copy`.

Element names should also reflect the group of tasks being inserted. For example, `test-setup` and `test-cleanup` are clearer than `task1` and `task2`.

### 12.5. Keep macros short with a clear single responsibility

A macro that simultaneously compiles, packages, runs tests, deploys, and sends notifications will be difficult to reuse. Split it into smaller macros such as `compile-java`, `copy-resources`, `run-tests`, and `package-jar`. Targets are responsible for composing them into the larger workflow.

### 12.6. Do not replace the dependency graph with arbitrary nested tasks

Macros help reuse task sequences inside a target. They do not replace Ant's dependency model. If `compile-cli` requires `compile-core`, express that with `depends` so readers can see the build order.

## 13. How to build maintainable macrodefs

When abstracting a group of tasks, you can follow this sequence:

1. Find repeated task blocks and identify what stays the same.
2. Extract varying values into attributes, such as `source`, `destination`, `encoding`, or `module`.
3. Extract flexible XML configuration into required or optional elements.
4. Use an implicit element if the macro only wraps a group of tasks provided by the caller.
5. Use `text` when the input is plain text rather than XML tasks.
6. Set `default` values for common, safe options.
7. Keep the logic in a clear order inside `sequential`.
8. Invoke macros from targets and maintain dependencies between targets using `depends`.
9. Avoid fixed IDs, generic names, and macros that do too many things.
10. If multiple build files share macros, place the definitions in a separate file and import it in an organized manner.

When designing a macro's interface, think about the callers: what must they pass, what can they omit, and which steps do they need to see in the build file? A good macro makes invocations shorter while still clearly expressing intent.

## 14. Key takeaways

- **macrodef** defines a new task from a sequence of Ant tasks.
- **attribute** passes single values; inside the macro body, use the `@{name}` syntax to reference them.
- **default** supplies a fallback value for an attribute when omitted by the caller.
- **element** accepts nested tasks or XML structures; a placeholder with the same name is placed in the macro body.
- **optional="true"** allows omitting an element.
- **implicit="true"** captures direct child tasks of the macro invocation.
- **text** captures plain text and can use `trim` to strip leading/trailing whitespace.
- **doubleexpanding** controls whether property expansion runs a second time on attribute values.
- Macros run in the current project and do not create a separate property scope.
- Use **presetdef** to standardize an existing task, **antcall/depends** to coordinate targets, and **macrodef** to reuse task sequences.
- A macro should have one clear responsibility, meaningful parameter names, and no duplicate IDs.

With `macrodef`, you can turn repetitive task sequences into tasks with clear interfaces, making Apache Ant build files shorter, more consistent, and easier to change as development workflows grow.
