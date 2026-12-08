# Change Detection Limitations of javac and the Role of depend

Apache Ant supports incremental Java compilation. When re-running a build, the **javac** task can skip source files that Ant considers unnecessary to recompile. This default check is fast and suits many projects, but it primarily relies on the existence and timestamps of pairs of source files and their corresponding class files.

A limitation arises when a class needs recompilation because another class it depends on has changed, even though that class's own source file is not newer than its corresponding class file. Ant's **depend** task partially addresses this issue by analyzing relationships between class files and deleting affected class files so javac recompiles them.

Distinguish three concepts:

- **Default javac** selects sources to compile based on filename and timestamp.
- **The depend task** analyzes class dependencies and deletes class files depending on outdated classes.
- **The depend="true" attribute on javac** is an option specific to certain older compilers like Jikes and classic. It is not the depend task and does not enable Ant's dependency analysis mechanism for the modern javac compiler.

## 1. How javac Decides Which Files Need Compilation

When the javac task executes, Ant scans the source directory tree and destination directory. For each Java file, Ant looks for the corresponding class file. A source file is added to the compilation list if:

- No corresponding class file exists yet.
- The corresponding class file is older than the source.

Example:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false"/>
~~~

Suppose the project has:

~~~text
src/main/java/
└── com/example/
    ├── App.java
    ├── Service.java
    └── Model.java

build/classes/
└── com/example/
    ├── App.class
    ├── Service.class
    └── Model.class
~~~

If **Service.java** is newer than **Service.class**, Ant adds **Service.java** to the compilation pass. If the class files of App and Model are still newer than or as recent as their respective sources, Ant can skip those two sources.

| Source | Corresponding Class | Decision by Timestamp |
|---|---|---|
| **App.java** | No App.class | Compile |
| **Service.java** | Service.class is older | Compile |
| **Model.java** | Model.class is newer | Skip |

This check is based on modification times, not a byte-by-byte comparison of sources and classes. Ant does not parse all Java code to infer every affected class.

## 2. Limitation: javac Does Not Automatically Analyze All Dependency Relationships

Ant's default source selection relies primarily on source/class names and timestamps. It does not scan source code to construct a dependency graph across classes. Consequently, situations can arise where a class needs recompiling yet its own source/class pair does not indicate it.

Example:

~~~java
// Model.java
package com.example;

public class Model {
    public String getCode() {
        return "A";
    }
}
~~~

~~~java
// Service.java
package com.example;

public class Service {
    public String describe(Model model) {
        return model.getCode();
    }
}
~~~

~~~java
// App.java
package com.example;

public class App {
    public static void main(String[] args) {
        Model model = new Model();
        System.out.println(new Service().describe(model));
    }
}
~~~

Dependency relationships:

~~~text
App ───────► Service
 │              │
 └────────────► Model
                ▲
                │
             Service
~~~

Suppose Model.java changes the signature of the getCode() method or a public data type. Model.java is newer than Model.class, so Ant recognizes that Model.java must be compiled.

However, Service.java and App.java may remain unchanged. If their corresponding class files are still newer than their sources, Ant's timestamp scanner does not necessarily add them to the compilation list, even though their bytecode may no longer be compatible with the new Model class.

The two checks answer two different questions:

- **Timestamp check:** Is this source newer than its corresponding class?
- **Dependency check:** Which classes reference the changed class and therefore may need recompilation?

## 3. Cases Default javac Can Miss

### API Changes in a Class Used by Other Classes

If a class changes a method, return type, constructor, or member used by other classes, consumer classes may need recompilation. However, their sources may not be newer than their corresponding classes.

For example, Model changes from:

~~~java
public String getCode()
~~~

to:

~~~java
public int getCode()
~~~

Service.java still calls model.getCode() as before. Service's source has not changed, yet it needs recompiling to verify and produce bytecode compatible with the new API. Timestamp checks alone cannot infer this relationship.

### Nested Classes and Class Names Differing from Source Names

A single source file can produce multiple class files:

~~~java
public class Report {
    static class Row {
    }
}
~~~

The compiler may generate Report.class and Report$Row.class. Ant's default check relies on matching source/class filenames rather than parsing sources to understand every nested class or class named differently from its source file.

If an auxiliary generated class file is deleted or becomes outdated while the class file matching the source name remains new, basic name/timestamp checks may fail to recognize the full state requiring rebuild.

### Changes to Dependent Classes in Project Libraries

If a class in the project depends on an internal JAR that gets updated, the consuming class's source does not change. Ant does not automatically deduce every class file needing recompilation merely from the JAR being newer.

The depend task can additionally check dependencies against classes or JARs declared in its classpath.

### Files Created or Modified Outside Normal Timestamp Rules

Certain outputs such as native headers, resources generated by other tools, or class files produced by separate processes may not be fully reflected in the Java source/class pairs Ant uses for source selection.

With native headers generated via the **nativeheaderdir** attribute, javac documentation notes that source selection logic does not account for native header timestamps. If a class is newer than its source yet its native header needs updating, the task may not recompile the source solely because the header is stale.

## 4. What Does the depend Task Do?

The **depend** task adds a dependency analysis step across class files. It operates in the following general sequence:

1. Identifies which classes are outdated relative to their corresponding sources using timestamps.
2. Reads class files to extract references to other classes recorded in bytecode by the compiler.
3. Determines which classes depend on outdated classes.
4. Deletes the class files of affected classes from the destination directory.
5. When javac runs afterward, sources whose class files were deleted are treated as having no output and are recompiled.

The depend task **does not compile Java sources**. It only analyzes class relationships and deletes class files that need to be regenerated. Therefore, it is typically placed before the javac task in the compile target.

Example processing flow:

~~~text
Model.java newer than Model.class
             │
             ▼
       depend checks
             │
             ▼
  Detects Service.class depends on Model
             │
             ▼
       Deletes Service.class
             │
             ▼
        javac runs
             │
       ┌─────┴─────┐
       ▼           ▼
   Compile     Compile
  Model.java   Service.java
~~~

The modified class and dependent classes are brought back into the compilation list via the absence of their corresponding class files.

## 5. Basic depend Task Configuration

A common configuration:

~~~xml
<depend srcdir="src/main/java"
        destdir="build/classes"
        cache="build/depend-cache"
        closure="false"/>

<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false"/>
~~~

Key attributes:

| Attribute | Role |
|---|---|
| **srcdir** | Root directory containing Java sources to inspect |
| **destdir** | Root directory containing compiled class files |
| **cache** | Directory storing dependency information for reuse across builds |
| **closure** | Whether to check transitive dependencies or only direct ones |
| **classpath** | Additional classes/JARs to check dependencies against declared libraries |
| **dump** | Logs dependency information at debug log level |
| **warnOnRmiStubs** | Controls warnings for files appearing to be RMI stubs/skeletons without matching sources |

If there are multiple source roots, srcdir can accept a Path of multiple directories. Include/exclude can be used to restrict inspected sources:

~~~xml
<depend srcdir="src/main/java"
        destdir="build/classes"
        cache="build/depend-cache">
    <include name="**/*.java"/>
    <exclude name="**/generated/**"/>
</depend>
~~~

The source scope inspected by depend should match the scope compiled by javac. If the two tasks use different source sets, a class might be deleted while its source is excluded from javac, or a required dependency might go unchecked.

## 6. Role of closure

The **closure** attribute determines whether depend deletes only directly dependent classes or continues following transitive dependencies.

Suppose:

~~~text
A depends on B
B depends on C
~~~

When C's source becomes outdated:

- **closure="false"**: depend deletes the class directly depending on C, namely B.class.
- **closure="true"**: depend follows transitive relationships and deletes both B.class and A.class.

Diagram:

~~~mermaid
flowchart LR
    A["A.class"] --> B["B.class"]
    B --> C["C.class"]
    C --> D["C.java changed"]
~~~

With closure false, only classes directly adjacent to C are invalidated. With closure true, Ant walks back along the entire relevant dependency chain to delete indirectly affected classes.

Configuration:

~~~xml
<depend srcdir="src"
        destdir="build/classes"
        cache="build/depend-cache"
        closure="true"/>
~~~

The default for closure is false. Enabling closure can delete more class files, causing more sources to be recompiled by javac. This increases invalidation coverage but can also make builds take longer.

In many projects, direct relationships suffice because dependent classes typically hold direct references to the types they use. Choose true when you need to follow the entire indirect dependency chain and accept increased recompilation volume.

## 7. Checking Dependencies Against External JARs or Classes

The depend task can take a **classpath** to inspect classes/JARs that project source code depends on. This is useful when the project has internal libraries built in another step.

For example, an application uses an internal API JAR:

~~~xml
<path id="project.api.path">
    <pathelement location="lib/company-api.jar"/>
</path>

<depend srcdir="src/main/java"
        destdir="build/classes"
        cache="build/depend-cache">
    <classpath refid="project.api.path"/>
</depend>

<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <classpath refid="project.api.path"/>
</javac>
~~~

If company-api.jar is updated, depend can detect application class files depending on the outdated classpath element and delete affected class files so javac recompiles them.

The classpath for depend does not need to be identical to the compile classpath. Include libraries likely to change that the project needs to track, such as team-built JARs. There is no need to include stable libraries like the JDK runtime or every third-party JAR not expected to change, as doing so increases analysis time without commensurate benefit.

## 8. Placing depend Before javac in the Build Process

A compile target can be structured as follows:

~~~xml
<project name="inventory" default="compile" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="depend.cache" location="${build.dir}/depend-cache"/>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare"
            description="Check dependencies and compile Java">

        <depend srcdir="${src.dir}"
                destdir="${classes.dir}"
                cache="${depend.cache}"
                closure="true">
            <include name="**/*.java"/>
            <exclude name="**/generated/**"/>
        </depend>

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false">
            <include name="**/*.java"/>
            <exclude name="**/generated/**"/>
        </javac>

    </target>

</project>
~~~

Ordering matters:

1. **prepare** creates the classes directory.
2. **depend** inspects sources/classes and inter-class relationships, deleting affected class files.
3. **javac** scans sources and compiles files lacking class files or having classes older than sources.
4. Class files deleted by depend cause their corresponding sources to enter the compilation pass.

It is important to keep include/exclude scopes consistent between depend and javac. If depend tracks a different source set from javac, invalidation results may not reflect the compiled source set accurately.

### Using a Separate Target for Dependencies

You can split this into two targets for readability:

~~~xml
<target name="check-dependencies">
    <depend srcdir="${src.dir}"
            destdir="${classes.dir}"
            cache="${depend.cache}"
            closure="true"/>
</target>

<target name="compile" depends="prepare,check-dependencies"
        description="Compile sources after resolving dependencies">
    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           includeantruntime="false"/>
</target>
~~~

This approach works well when build steps need to reuse the dependency check step. However, ensure prepare runs before check-dependencies if depend requires the destination directory to exist, and keep target order explicit via the depends attribute.

## 9. Distinguishing the depend Task from javac's depend Attribute

These two configurations have similar names yet different roles.

### The depend Task

~~~xml
<depend srcdir="src"
        destdir="build/classes"
        cache="build/depend-cache"/>
~~~

This is a dedicated Ant task. It analyzes class files to determine which classes depend on outdated classes, then deletes class files of affected classes. This task is normally placed before javac.

### The depend="true" Attribute on javac

~~~xml
<javac srcdir="src"
       destdir="build/classes"
       depend="true"/>
~~~

This attribute requests enabling dependency tracking in compilers that support it. According to Ant documentation, supported compilers are **Jikes** and **classic**. It does not invoke the depend task and does not provide Ant's dependency analysis mechanism for the **modern/javac** compiler.

With modern compilers, do not rely on:

~~~xml
<javac depend="true"/>
~~~

to bridge dependency gaps in the timestamp mechanism. If Ant's class dependency analysis step is needed, configure the standalone depend task before javac.

| Criterion | depend Task | javac depend="true" Attribute |
|---|---|---|
| Form | Standalone task | Attribute of the javac task |
| How it works | Analyzes class files and deletes affected classes | Enables the compiler's dependency tracking option |
| Compiler | Ant's mechanism | Only supporting compilers like Jikes and classic |
| Position in build | Before javac | Inside the javac declaration |
| Use with modern javac | Can be used as a standalone task if available | Not a dependency tracking mechanism of modern javac |

## 10. Limitations of the depend Task Itself

The depend task extends checking but cannot detect every source relationship. It analyzes class files, not Java source code. Therefore, results depend on references recorded into bytecode by the compiler.

Several cases may go undetected:

- The compiler optimizes away a class relationship from bytecode even though the original source contained that relationship.
- Non-public classes make linking class files to source files difficult. The depend task cannot always determine the class file corresponding to a source.
- Changing a compile-time primitive constant declared in another class may not cause the consuming class to be recognized as dependent, because the constant value may have been inlined directly into the consuming class's bytecode.
- Missing non-public classes may not be fully detected by the depend task or compiler task.
- Dependencies outside the configured source, destdir, and classpath scope will not be checked.

Example of a compile-time constant:

~~~java
public final class BuildFlags {
    public static final boolean DEBUG = false;
}
~~~

Another class using **BuildFlags.DEBUG** may have the value false embedded directly into its bytecode by the compiler. If the value in BuildFlags changes to true, the consuming class's class file does not necessarily contain a reference to BuildFlags for depend to detect and delete it. Hence, the consuming class may need recompiling even though the depend task does not recognize this relationship.

For such cases, a clean build, recompiling the entire module, or designing clearer build workflows when APIs/constants change may be required.

## 11. Performance and Strategy Selection

The depend task must read class files and build relationship metadata. Overhead depends on class count, graph complexity, and the number of outdated classes.

| Strategy | Advantages | Limitations |
|---|---|---|
| javac timestamp only | Simple, fast, minimal configuration | May miss consumer classes needing recompilation when dependencies change |
| depend then javac | Handles more class dependency changes | Adds analysis time and may delete many classes |
| Clean then javac | Fresh build output from scratch, avoids stale classes | Time-consuming full recompilation |
| Build tool with its own dependency graph | Can model inputs/outputs and module relationships more clearly | Requires different configuration or tool; does not automatically bypass every compiler limitation |

For small projects, a clean build may be simpler and more reliable than maintaining a dependency cache. For large projects with significant compilation time, depend can reduce the risk of stale consumer classes in incremental builds. Measure actual timings before enabling closure or adding many libraries to depend's classpath.

## 12. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Editing a class API does not recompile using classes | javac sees consumer sources are not newer than their classes | Run depend before javac |
| depend does not delete expected classes | Dependency absent from bytecode or source/destdir does not match package layout | Check source/class layout and bytecode analysis limitations |
| javac recompiles too many classes | closure true enabled or classpath has many changing elements | Review closure and narrow monitored classpath |
| depend misses changes in internal JAR | JAR not declared in depend's classpath | Add project JAR to nested classpath |
| javac depend true has no effect | Compiler in use does not support this attribute | Use standalone depend task with modern javac |
| Class file deleted but source not compiled | Include/exclude of depend and javac are inconsistent | Align source scope between both tasks |
| Constant changed yet consumer class still uses old value | Compiler inlined constant into bytecode; dependency no longer visible | Clean or recompile consuming classes |
| Build slows down after enabling depend | Graph analysis overhead or closure deletes many classes | Measure performance, tune closure/cache and monitored scope |

## 13. Usage Principles

- Understand that default javac selects sources by existence and timestamps of corresponding class files.
- Set the source root at the package root directory; use include/exclude to filter packages instead of stripping part of the package layout from srcdir.
- Use the depend task when you need to detect and invalidate consumer classes affected by outdated classes.
- Place depend before javac so deleted class files are recompiled in the same build pass.
- Keep source scopes of depend and javac consistent.
- Declare depend's classpath only for classes/JARs that may change and need monitoring.
- Choose closure based on desired coverage and recompilation cost.
- Do not confuse the depend task with javac's depend="true" attribute; that attribute applies only to Jikes and classic.
- Use clean builds when changes may fall outside timestamp or bytecode dependency analysis detection, especially for compile-time constants.

Incremental javac avoids recompiling unchanged sources, but timestamps do not fully describe relationships between classes. The depend task adds a class dependency analysis step, deleting affected class files so javac regenerates them. Understanding the limits of both mechanisms lets an Ant build balance incremental speed with compilation output reliability.

## References

- [Apache Ant — Javac Task](https://ant.apache.org/manual/Tasks/javac.html)
- [Apache Ant — Depend Task](https://ant.apache.org/manual/Tasks/depend.html)
- [Apache Ant — Overview of Tasks](https://ant.apache.org/manual/tasksoverview.html)
