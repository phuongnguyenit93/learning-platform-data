# Default Bindings by Packaging and Conditions for a Phase to Have Work in Maven

## 1. Why Do Projects Do Different Things With the Same Maven Command?

Consider two projects both running:

~~~bash
mvn package
~~~

A project with **packaging=jar** typically compiles Java, processes resources, runs appropriate tests, and creates a JAR file. A project containing only a parent POM with **packaging=pom** can finish this exact same command **without compiling Java and without creating a JAR**. There is no contradiction: both projects share the same **lifecycle and phases**, yet Maven chooses **bound plugin goals** according to the packaging type and effective configuration of each project.

**Binding** is the association between a **plugin goal** (a concrete task) and a **lifecycle phase** (a milestone in the build workflow).

Three concepts to distinguish (plus two related terms):

| Concept | Meaning | Example |
| --- | --- | --- |
| **Lifecycle** | An ordered sequence of phases executed by Maven. | **default**, **clean**, **site**. |
| **Phase** | A milestone in a lifecycle; does not itself define an execution action. | **validate**, **compile**, **test**, **package**, **verify**. |
| **Plugin goal** | A specific task provided by a plugin. | **compiler:compile**, **surefire:test**, **jar:jar**. |
| **Binding** | Specifies which goal runs when Maven passes through which phase. | **compiler:compile** is bound to **compile** for **jar** packaging. |
| **Packaging** | Project/artifact type; affects the default binding set of the default lifecycle. | **jar**, **war**, **pom**, **ear**, **maven-plugin**. |

**Key conclusion:** A phase existing in a lifecycle **does not mean that phase automatically runs an operation**. A phase only performs plugin work when **at least one goal is bound** at that phase; goals may come from packaging, POM configuration, or appropriate extension mechanisms.

## 2. Which Lifecycles Does Maven Have?

Maven provides three built-in lifecycles:

- **default**: workflow for building, testing, packaging, and distributing artifacts.
- **clean**: workflow for cleaning build results, notably the **clean:clean** goal at the **clean** phase.
- **site**: workflow for generating and publishing reports/documentation sites, typically via **site:site** and **site:deploy**.

Key phases of the **default lifecycle** in order:

~~~text
validate
   |
initialize
   |
generate-sources
   |
process-sources
   |
generate-resources
   |
process-resources
   |
compile
   |
process-classes
   |
generate-test-sources / process-test-sources
   |
generate-test-resources / process-test-resources
   |
test-compile
   |
process-test-classes
   |
test
   |
prepare-package
   |
package
   |
pre-integration-test
   |
integration-test
   |
post-integration-test
   |
verify
   |
install
   |
deploy
~~~

The diagram preserves the order of key milestones; to look up all phases and exact ordering, consult the Lifecycle Reference for your exact Maven version.

When invoking:

~~~bash
mvn verify
~~~

Maven processes phases of the **default lifecycle** from the beginning **up to and including verify** in order, executing goals bound to each phase. It **does not automatically run install or deploy**, because those two phases sit after verify.

When invoking:

~~~bash
mvn clean verify
~~~

Maven runs phases up to **clean** in the **clean** lifecycle, then phases up to **verify** in the **default** lifecycle. The two words **clean** and **verify** belong to **two different lifecycles**; running clean does not automatically happen just by invoking verify.

**Do not confuse phase names with goals:** **compile** is a phase; **compiler:compile** is a goal. **package** is a phase; **jar:jar** or **war:war** is a packaging goal depending on project type.

## 3. Default Bindings Are Determined From Packaging

In the POM, the **packaging** element selects the packaging type; if omitted, Maven defaults to **jar**:

~~~xml
<packaging>jar</packaging>
~~~

Maven defines default bindings for common packaging types. The table below describes typical goals of the **default lifecycle** according to Maven documentation:

| Phase | packaging **jar** | packaging **war** | packaging **pom** |
| --- | --- | --- | --- |
| **process-resources** | **resources:resources** | **resources:resources** | No default goal |
| **compile** | **compiler:compile** | **compiler:compile** | No default goal |
| **process-test-resources** | **resources:testResources** | **resources:testResources** | No default goal |
| **test-compile** | **compiler:testCompile** | **compiler:testCompile** | No default goal |
| **test** | **surefire:test** | **surefire:test** | No default goal |
| **package** | **jar:jar** | **war:war** | No default goal |
| **install** | **install:install** | **install:install** | **install:install** |
| **deploy** | **deploy:deploy** | **deploy:deploy** | **deploy:deploy** |

The table shows default bindings provided by packaging. **Additionally configured plugin executions can introduce work at any valid phase**, including cells marked “No default goal” in the table.

Points to understand clearly:

- **jar** by default compiles main Java sources, compiles tests, calls Surefire, and packages a JAR when reaching the corresponding phases. Phases without dedicated bindings like **initialize**, **generate-sources**, **prepare-package**, or **verify** may still remain empty.
- **war** resembles jar in Java/test processing phases, yet at **package** calls **war:war** to package a web application instead of **jar:jar**.
- **pom** is commonly used for parents, BOMs, or aggregators. By default it does not compile Java sources and does not create a JAR/WAR when invoking **package**. Nonetheless it still has default goals **install** and **deploy** to install/publish the POM if executing to those phases with suitable config.
- When **packaging** is absent from the POM, the default is **jar**, **not pom**. A parent or aggregator should explicitly declare **<packaging>pom</packaging>**.
- Default bindings may differ for **ear**, **ejb**, **rar**, **maven-plugin**, or custom packagings from extensions. Do not generalize from jar to all project types.

**Specific plugin versions are not determined solely from phase names.** They depend on Maven, Super POM, pluginManagement, parent POM, and effective configuration. If reproducible builds are needed, control plugin versions deliberately.

## 4. Other Packagings: ear and maven-plugin

Not every packaging type merely swaps the goal at **package**.

**ear packaging** is for Java Enterprise Application Archives. Per typical binding tables in Maven documentation:

- **generate-resources**: **ear:generate-application-xml**;
- **process-resources**: **resources:resources**;
- **package**: **ear:ear**;
- **install/deploy**: corresponding goals of Install/Deploy Plugin.

Thus do not automatically assume EAR runs the full **compiler:compile** and **surefire:test** of jar packaging. Those behaviors require checking actual bindings and project configuration.

**maven-plugin packaging** is for a Maven plugin. It may have **plugin:descriptor** bound at **generate-resources**, familiar compilation/testing goals, and add **plugin:addPluginArtifactMetadata** at **package** alongside **jar:jar**. The goal is creating a JAR containing suitable plugin descriptors/metadata for Maven to use as a plugin.

**Custom packagings** can be provided by build extensions. Some non-core packagings require declaring plugins/extensions with **extensions=true** or an equivalent mechanism for Maven to recognize them. If Maven reports **Unknown packaging**, inspect extensions and versions; it cannot be fixed by running a different phase.

## 5. Exact Conditions for a Phase to Have Work

This can be expressed through three consecutive questions:

1. **Does the phase fall within the requested portion of the lifecycle?** For example, **mvn compile** does not consider **test**, **package**, or **verify** because they sit after compile. A goal bound to a later phase has not run.
2. **Is there a goal bound at that phase?** Maven combines packaging default bindings with executions activated by POM/parent/profile configs and related Maven mechanisms. If no goal exists, that phase executes no plugin task.
3. **Does the bound goal actually perform work?** A goal may run and report “No sources to compile”, “No tests to run”, skip via a **skip** parameter, or produce no new outputs. This **differs** from a phase having no goal.

Illustration:

~~~text
mvn package (packaging jar)
       |
       +-- validate               no default goal at this phase
       +-- generate-sources       no default goal
       +-- process-resources      resources:resources
       +-- compile                compiler:compile
       +-- process-test-resources resources:testResources
       +-- test-compile           compiler:testCompile
       +-- test                   surefire:test
       +-- prepare-package        no default goal
       +-- package                jar:jar
~~~

**Phases without goals are not treated as errors.** They are extension points designed for plugins to attach tasks when a project needs them.

For example, a **jar** project with an empty **src/main/java**: Maven still has **compiler:compile** bound at the **compile** phase, yet Compiler Plugin may report no sources to compile. That is **a goal invoked with no inputs**, not Maven dropping the compile phase binding.

Another example: a jar project with no tests still has **surefire:test** bound by default to the **test** phase; Surefire may report finding no tests and execute zero test cases, depending on config. Build success **does not prove tests actually ran**.

## 6. Complete Java 17 Example: Adding Work to the validate Phase

Let's create a **jar** project with runnable Java code, then bind **antrun:run** to the **validate** phase. Because **validate** has no default goal in the jar table, this example shows how an empty phase can receive work.

Requires JDK 17+ and compatible Maven. Create structure:

~~~text
binding-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── vn/example/binding/Main.java
~~~

### 6.1. The pom.xml File

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>binding-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.2.0</version>
                <executions>
                    <execution>
                        <id>prove-validate-binding</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo message="VALIDATE_GOAL_RAN"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Explanation of what is bound:**

- **packaging=jar** creates default bindings for phases like compile, test, and package.
- **maven-compiler-plugin** has an explicit version to compile Java per **maven.compiler.release=17**.
- **maven-antrun-plugin** is declared with **executions/execution**; inside this execution, **phase=validate** and **goal=run** bind a task to validate.
- **echo** inside **target** is an Ant task executed by Antrun Plugin. A line containing **VALIDATE_GOAL_RAN** appears in the log when the corresponding goal succeeds.

### 6.2. The src/main/java/vn/example/binding/Main.java File

~~~java
package vn.example.binding;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Maven lifecycle binding OK");
    }
}
~~~

### 6.3. Run Phase by Phase to Observe

From the **binding-demo** directory:

~~~bash
mvn -B -ntp validate
~~~

This command runs the execution bound at **validate** and the log will show **VALIDATE_GOAL_RAN**. However, it **has not requested compiling** Java and **has not packaged** a JAR.

Next:

~~~bash
mvn -B -ntp compile
~~~

Maven passes through validate so **Antrun also runs**, followed by process-resources and compile to create **target/classes/vn/example/binding/Main.class**. **Does not automatically compile tests** because the command stops at compile.

Finally:

~~~bash
mvn -B -ntp clean package
java -cp target/binding-demo-1.0.0.jar vn.example.binding.Main
~~~

During the build, Maven runs the clean lifecycle first, then up to the package phase of the default lifecycle. **Antrun at validate is invoked again**; compiler compiles code; Surefire is invoked at test and may find no tests; **jar:jar** creates **target/binding-demo-1.0.0.jar**.

**Exact standard output of the final Java command alone:**

~~~text
Maven lifecycle binding OK
~~~

Use **java -cp** instead of **java -jar** because this POM has not declared **Main-Class** in the manifest. This is a standalone Java 17+ program requiring no extra runtime libraries.

When running **mvn clean package**, inspecting the log will show goals formatted similarly to **maven-antrun-plugin:...:run (prove-validate-binding)**, **maven-compiler-plugin:...:compile (default-compile)**, and **maven-jar-plugin:...:jar (default-jar)**. Exact execution/log names depend on Maven/plugin versions; read the actual log instead of relying on a fixed version string.

## 7. Comparing With pom Packaging

Now consider **another standalone project** used solely as a parent or aggregator, with POM:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>binding-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
</project>
~~~

The POM above uses coordinates **vn.example:binding-parent:1.0.0** and **pom** packaging. To use the most standard namespace/XSD structure, you can add **xsi:schemaLocation** and full namespace as in section 6's example; the packaging element is the focal comparison point here.

Run in the directory containing the standalone POM:

~~~bash
mvn -B -ntp package
~~~

Maven traverses phases up to package, yet with **pom** packaging, per default bindings **there is no compiler:compile, surefire:test, or jar:jar**. The command can return **BUILD SUCCESS** without generating **target/binding-parent-1.0.0.jar**. Maven still read and built the POM model; “having no package goal” **is not an error**.

If running:

~~~bash
mvn -B -ntp install
~~~

`pom` packaging binds **install:install** at the install phase so the POM artifact can be installed into the Maven local repository (when the build passes and plugins work). If this POM contains **modules**, the Maven reactor can continue building child modules with their own packagings; therefore read logs **module by module**, without concluding the entire reactor will not produce JARs.

**Key takeaway:** **pom** packaging does not forbid adding custom goals at **validate** or **package**. If a plugin execution is declared in those phases, the phase will have work even though `pom` packaging binds no default goal there.

## 8. Adding Work via Plugin Executions

Besides built-in packaging bindings, we can bind a goal to a phase using the **build/plugins** section in the POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-antrun-plugin</artifactId>
    <version>3.2.0</version>
    <executions>
        <execution>
            <id>announce-verify</id>
            <phase>verify</phase>
            <goals>
                <goal>run</goal>
            </goals>
            <configuration>
                <target>
                    <echo message="VERIFY_GOAL_RAN"/>
                </target>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **POM snippet**, which must be placed inside **build/plugins** of a valid POM. When running **mvn verify**, Maven proceeds to verify and executes **antrun:run** per this execution. When running only **mvn package**, the execution at verify **does not run** because verify comes after package.

Three easily confused points:

1. **Declaring a plugin does not automatically mean every goal of the plugin runs.** Packaging may bind certain default goals; for custom lifecycle tasks, declare an execution with an explicit goal/phase.
2. **Simply placing a plugin in pluginManagement does not automatically create an activated execution.** PluginManagement mainly manages version/config when the plugin is used or has applicable bindings; defining executions in pluginManagement requires understanding inheritance/application rules and should not be treated as a standalone auto-running build step.
3. **If a goal has a default phase in its plugin descriptor**, an execution declaring the goal without **phase** may use that default phase. If the goal has no default phase and is not bound otherwise, it **does not automatically run** in the lifecycle. Specifying **phase** explicitly helps readers understand intent, especially for custom goals.

One plugin can contain multiple **execution** blocks to run multiple goals/phases. Each execution should have a unique **id** within the same plugin/POM. Do not create two **plugin** blocks with duplicate groupId/artifactId in the same **build/plugins** list merely to add another execution.

## 9. Multiple Goals in One Phase: Execution Order

A phase can contain **0, 1, or multiple goals**. When multiple goals sit in the same phase, Maven must run the goals in a defined order.

Under the traditional Maven 3 model and lifecycle documentation:

- Goals bound by default from **packaging** execute before goals additionally configured in the POM at the same phase.
- Goals configured in **plugin executions** at that phase run in their corresponding declaration order in the POM, accounting for parent/profile merging.
- Exact ordering in a complex build can be influenced by inheritance, execution id, and Maven version; **use actual logs to confirm**.

For example, wanting to add a post-compile step at the **compile** phase requires understanding that **compiler:compile** bound by default for jar packaging normally runs before a goal added to the compile phase. However, if your plugin needs source code before compile or only operates on files after packaging, the right phase might be **generate-sources**, **process-classes**, or **verify**, depending on actual inputs/outputs.

**Do not arbitrarily bind a goal to an early phase just to make it run earlier.** Doing so can make the goal access files not yet created, causing errors or flaky results between developer machines and CI.

## 10. Why Is a Goal Invoked Yet Performs No Visible Work?

Distinguish an **empty phase** from a **goal that runs yet skips its operation**:

| Symptom | Proper Interpretation |
| --- | --- |
| **mvn validate** on a jar POM without custom executions | Maven reads/validates the model, yet the validate phase has no plugin goal by default. |
| **mvn generate-sources** on a jar project with no code generation configured | The generate-sources phase may have no goals, even though the lifecycle passes through that milestone. |
| **mvn compile** with empty src/main/java | **compiler:compile** is still bound; the plugin may report nothing to compile. |
| **mvn test** on a project without tests | **surefire:test** may be invoked yet find no matching tests to execute. |
| **mvn -DskipTests test** | Surefire may be invoked yet skip running tests per the skip flag; test compilation may still happen. |
| **mvn package** with pom packaging | No default package goal exists, so no JAR is generated from pom packaging. |
| **mvn verify** without extra verification config | Maven runs goals bound in earlier phases; the verify phase itself may have no goals. |
| **mvn install** with pom packaging | **install:install** is bound, capable of installing the POM into the local repository. |

**Do not use “BUILD SUCCESS” as proof that every phase did work or every test ran.** Maven can satisfy the request while empty phases pass through or plugins have no inputs.

Nor should you force every phase to have a goal. A clean build system normally binds goals only at the phases needed for real inputs/outputs.

## 11. Commands to Inspect Bindings and Actual Order

In real projects, verify using evidence from Maven instead of guessing solely from packaging:

**Step 1 — inspect packaging and source configuration:**

~~~bash
mvn --version
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

**Effective POM** shows effective configuration after inheritance/management/profiles, yet should not be viewed as a pre-printed table of all default bindings. **Packaging-to-lifecycle mappings** belong to Maven core and extensions, so execution logs or the mapping docs for your Maven version remain essential evidence.

**Step 2 — run up to the exact phase and read goals appearing in the log:**

~~~bash
mvn -B -ntp validate
mvn -B -ntp compile
mvn -B -ntp package
~~~

The commands above illustrate **separate** verification milestones. If outputs already exist from a previous run, Maven may reuse files and logs won't reflect the difference between incremental re-runs and a clean build. When needing to eliminate stale output effects, choose:

~~~bash
mvn -B -ntp clean verify
~~~

**Step 3 — only when deep investigation is needed, turn on debug:**

~~~bash
mvn -X -B package
~~~

Debug logs show plugins, executions, configurations, and much more detail; they can be long, so filter for the exact parts needed and check for environment info before sharing. For projects with parents/profiles, also use **mvn help:active-profiles** if needing to verify active profiles.

**Step 4 — check the exact module in the reactor:** in a multi-module build, each module has its own packaging and plugin executions. Use module-selecting commands like **mvn -pl app package** when you know the exact module name and reactor layout. Do not use the build log of a `pom`-packaged parent to infer bindings of a `jar`-packaged child module.

**Step 5 — read corresponding mapping docs:** Apache Maven's **Introduction to the Build Lifecycle**, **Lifecycles Reference**, and **Plugin Bindings for Default Lifecycle Reference** provide phase/binding lists. When using Maven 3.x, reference Maven 3 mappings; with Maven 4, consult documentation for the running version as lifecycle structure and mappings may change.

## 12. Common Design Mistakes

**Confusing a phase with a specific command.** Saying “the compile phase always runs compiler:compile” is wrong for `pom` packaging which has no such default binding. The accurate statement is: **compiler:compile is bound by default to compile for packagings such as jar/war**.

**Thinking an empty phase fails the build.** Empty phases are normal; Maven continues to subsequent phases if requested. To give a phase work, bind an appropriate goal via packaging or plugin configuration.

**Thinking a goal with a phase-like name runs automatically.** The name **jar:jar** does not run automatically merely because the POM includes the jar plugin. Maven needs a mapping from packaging or an execution. Invoking a goal directly like **mvn jar:jar** also differs from calling the **mvn package** phase: direct goals do not automatically run all preceding phases.

**Thinking pluginManagement always activates plugins.** It mainly manages versions/configuration; verify whether the goal is actually bound by packaging or declared in appropriate executions.

**Calling integration-test directly to verify everything.** Some plugins stand up environments at **pre-integration-test**, run tests at **integration-test**, and clean up environments at **post-integration-test**. Calling **integration-test** alone may not reach cleanup/verify and leave the environment running. Usually call **verify** for configured integration test workflows.

**Reading BUILD SUCCESS and claiming tests ran.** There might be zero tests, tests were skipped, or `pom` packaging does not bind Surefire. Read the appearing goals, test counts, and test reports.

**Changing packaging just to “add a feature”.** Switching from pom to jar can make Maven create compile/package targets for a module meant only as a parent; switching from jar to war changes the target artifact and imposes specific layout requirements. Choose packaging according to module purpose, then add plugins where needed.

**Hardcoding plugin version numbers into log expectations.** Plugin versions can come from Super POM, pluginManagement, or parent. Keep versions centrally managed when reproducibility is needed; cross-check against logs from the running Maven.

**Declaring the same plugin multiple times in build/plugins.** Maven 3 may warn, and Maven 4 is stricter. Merge configurations/executions into a single plugin declaration.

## 13. Step-by-Step Process to Determine Whether a Phase Has Work

When taking over a new Maven project, proceed in order:

1. **Identify POM, packaging, and module** being built. If packaging is omitted, default is jar. Check parent and extensions if present.
2. **Identify the requested lifecycle/phase**, e.g., package or verify; note which phases precede the stopping point.
3. **Look up packaging default bindings** for the exact Maven version, especially compile, test, and package phases.
4. **Check additional plugin executions** from POM, parent, profiles; distinguish pluginManagement from active plugins.
5. **Run Maven and read goal/execution logs**. A phase without goals differs from a goal that ran without sources/tests or was skipped.
6. **Check actual outputs and test reports** as needed. Do not use the presence of stale files as proof the current run generated them.
7. **Adjust bindings purposefully** if work is missing: pick a phase where inputs are ready, pin plugin versions, keep clear execution IDs, and verify with **mvn clean verify**.

A maintainable Maven project is one where **every plugin goal has a clear reason to run at the right phase**, and packaging default operations are leveraged when suitable.

### Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference (Packaging)](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven 3 — Lifecycles Reference](https://maven.apache.org/ref/3-LATEST/maven-core/lifecycles.html)
- [Apache Maven 3 — Plugin Bindings for Default Lifecycle](https://maven.apache.org/ref/3-LATEST/maven-core/default-bindings.html)
