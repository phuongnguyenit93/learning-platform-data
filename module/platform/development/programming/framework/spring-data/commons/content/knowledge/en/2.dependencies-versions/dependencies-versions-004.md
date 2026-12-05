# Inspecting the Dependency Tree and Detecting Version Skew

## Lesson Objectives

In a Spring Data application, declaring a starter or a single dependency does not reveal all libraries and versions that will be used. Spring Data JPA, MongoDB, and other modules can bring Spring Data Commons in transitively. BOMs, dependency management, direct dependencies, and conflict-resolution rules all influence the final version.

This lesson belongs to the **Dependencies and Versions** chapter of the SPRING_DATA_COMMONS module. The goal is to read the dependency tree, find why a given Commons version was selected, and detect cases where the actual library set diverges from the intended version set.

After this lesson, you will be able to:

- Distinguish between requested, managed, resolved/selected, and actually loaded runtime versions.
- Use Maven or Gradle reports to trace direct and transitive dependencies.
- Identify overrides, constraints, or resolution rules that cause version skew.
- Propose fixes based on a compatible version set instead of tweaking individual JARs by guesswork.
- Inspect the exact module, classpath scope, and environment where the error occurs.

The commands below are practical guides for the learner's project. Use the command set matching your project's build tool; there is no need to switch between Maven and Gradle to do the same task. Windows examples assume the project includes the corresponding wrapper.

## 1. Why Inspect Commons in the Dependency Tree?

Spring Data Commons provides shared contracts and infrastructure such as repositories, CRUD, pagination, sorting, query handling, projections, Query by Example, auditing, and metadata. Store modules use that foundation to integrate with specific technologies.

For example, an application may declare Spring Data JPA without declaring Commons directly:

~~~text
Application
  -> Spring Data JPA starter or module
       -> Spring Data Commons
       -> JPA-supporting dependencies
~~~

An extension library can also pull Commons in through a different path:

~~~text
Application
  -> repository extension library
       -> Spring Data Commons
~~~

When two paths request different versions, the build tool must decide which version is used on the classpath under evaluation. The selected version can be influenced by a BOM or an overriding declaration located elsewhere from the starter declaration.

Consequences may appear right at repository startup, when creating projections, or only when invoking a specific auditing or metadata feature. An application compiling successfully does not prove all infrastructure components can link and run properly at runtime.

Still, two differing version requests in the graph do not by themselves prove the application is broken. You must inspect the selected version, the management source, and the compatibility of components actually using it.

## 2. Four Layers of Information to Distinguish

| Layer | Question to answer | Source of evidence |
| --- | --- | --- |
| Requested version | Which version does a direct or transitive dependency ask for? | Dependency declarations and paths in the graph. |
| Managed or constrained version | What do BOMs, dependency management, constraints, or rules specify? | Effective POM, platform config, constraints, and resolution rules. |
| Selected version | Which version did the resolver choose for the classpath under inspection? | Dependency tree, dependencies report, and dependency insight. |
| Actually loaded version | From which JAR or source does the running process load the class? | Deployment artifact and class-loading details of that process. |

These four layers can differ without contradiction. For example, a library requests an older Commons, a BOM manages Commons at another version, the resolver picks the BOM-managed version, while the deployment environment happens to be running an artifact packaged from an earlier build.

Therefore, the question "which version of Commons does the project use?" is meaningful only with context: which module, which configuration or scope, which profile, and which deployment artifact.

### Version Skew Relative to What?

In this lesson, **version skew** refers to cases where the selected or loaded version differs from the version set the project intends to use and verify.

The baseline for comparison is typically the Spring Boot-managed dependency set, a Spring Data BOM explicitly chosen by the project, or a version configuration already confirmed for the project.

Do not apply a rule that "every Spring artifact must share the same version number." Spring Boot, Spring Framework, Spring Data Commons, and Spring Data modules have independent versioning schemes and lifecycles. Even within Spring Data, a release train/BOM name or number is not a requirement that every artifact bear the same version string.

## 3. Understand Dependency Paths Before Reading Reports

### 3.1. Direct and Transitive Dependencies

- **Direct dependencies** are declared on the application module itself.
- **Transitive dependencies** appear because another dependency requires them.
- **Dependency management or platforms** supply version management or constraint metadata; merely managing a dependency does not place that JAR onto the classpath.

For instance, a BOM can manage Commons even if the application uses no Spring Data module yet. To have Commons in the actual graph, a direct or transitive dependency leading to it is still required.

### 3.2. The Same Artifact Appearing Multiple Times in the Tree

A dependency graph can have multiple paths leading to the same artifact. Tree-shaped reports often represent repeated paths using abbreviated notation.

~~~text
Application
  +-> JPA module ----------+
  |                        +-> spring-data-commons
  +-> extension library ---+
~~~

Two paths to Commons do not automatically mean two copies of Commons are placed onto the same classpath. The resolver may pick one shared version and annotate the remaining requests as omitted or superseded.

Three phenomena must be separated:

1. Having multiple paths to the same artifact.
2. Having multiple version requests for that artifact.
3. Actually having multiple JARs or duplicate class names in the runtime environment.

The dependency tree mainly helps observe the first two phenomena. The third may require inspecting the packaged artifact, classloaders, or libraries supplied by the runtime container.

## 4. Inspecting with Maven

### 4.1. Start from the Exact Module and Configuration

From within the application module to analyze, run:

~~~powershell
.\mvnw.cmd dependency:tree
~~~

This outputs the project's dependency report under the active Maven configuration. In a multi-module project, identify the module producing the failing application. A shared library module's report does not necessarily reflect all dependencies of the final application.

If the error occurs only when a profile is active, pass that same profile during analysis:

~~~powershell
.\mvnw.cmd -Pproduction dependency:tree
~~~

The profile name here is only an example and must be replaced with the actual profile. Do not invent a nonexistent profile and treat its output as representative of the deployment environment.

### 4.2. Narrow Down to Spring Data Artifacts

~~~powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.springframework.data:*" -Dverbose
~~~

To focus specifically on Commons:

~~~powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.springframework.data:spring-data-commons" -Dverbose
~~~

A filtered report helps locate key versions and paths faster. When you need full visibility into surrounding dependencies, return to an unfiltered report. Do not treat something absent from a filtered report as proof that the dependency does not exist at all.

Depending on the Maven Dependency Plugin version and output format, verbose mode can reveal omitted dependencies or managed versions. Exact formatting may vary, yet the goal remains identifying which requests were superseded and which version remains selected.

### 4.3. Reading a Conflict Scenario

The snippet below is simplified illustrative data. Version numbers are used solely to explain resolution mechanics, not as a recommended version set for a project.

~~~text
com.example:customer-app:jar:1.0
+- com.example:repository-extension:jar:1.0:compile
|  \- (org.springframework.data:spring-data-commons:jar:3.2.5:compile
|      - omitted for conflict with 3.3.1)
\- org.springframework.data:spring-data-commons:jar:3.3.1:compile
~~~

How to read it:

- The application depends directly on the extension library.
- The extension library requests Commons 3.2.5.
- The application also directly declares Commons 3.3.1.
- In this scenario, the resolver picks 3.3.1; the 3.2.5 request does not add an extra Commons copy onto the inspected classpath.

In Maven, standard dependency mediation favors paths closer to the project; when paths have equal depth, declaration order can affect the outcome. Dependency management can also govern transitive versions. Therefore, do not infer that Maven always picks the highest version number.

Even when a single version is selected, verify whether the extension library is compatible with that Commons version. Selecting a single version is the output of dependency resolution; binary and behavioral compatibility is the next question.

### 4.4. Use Effective POM to Find the Management Source

~~~powershell
.\mvnw.cmd help:effective-pom -Dverbose
~~~

Effective POM lets you inspect the configuration aggregated from the current POM, parent, active profiles, and related dependency management. Depending on plugin capabilities, verbose mode can add provenance details for configuration elements.

When Commons differs from expectations, check:

- Whether `spring-data-commons` is declared directly with an explicit version.
- Which version dependency management specifies for Commons.
- Whether multiple BOMs or parents jointly influence the Spring set.
- Whether an active profile modifies dependencies, properties, or dependency management.
- Whether project properties are being used to override versions.

Example of a direct declaration with a version:

~~~xml
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-commons</artifactId>
    <version>3.3.1</version>
</dependency>
~~~

In this example, the version on the direct dependency can pin Commons to a separate release even if the project already has version management at another level. If the project intends to follow the managed version set, evaluate removing the overriding version or removing the direct dependency if it is already pulled in properly.

Do not delete a direct dependency merely because it also appears transitively. If the module's code directly uses Commons APIs, the project may intentionally declare that dependency to express the requirement clearly while letting the BOM manage the version.

### 4.5. Check the Scope Relevant to the Error

~~~powershell
.\mvnw.cmd dependency:tree "-Dscope=runtime"
~~~

This command helps focus on dependencies under the runtime scope reported by Maven. Combine this with the application's actual packaging, especially when there are `provided`-scope dependencies, test-only dependencies, or container-supplied libraries.

A test passing with extra test dependencies does not prove the deployment artifact has the same classpath. Similarly, a compile-time dependency does not guarantee presence in the final runtime environment.

## 5. Inspecting with Gradle

### 5.1. Choose the Right Configuration

For a Java application using standard Gradle configuration:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
~~~

In a multi-module project, target the application module:

~~~powershell
.\gradlew.bat :app:dependencies --configuration runtimeClasspath
~~~

`:app` is an illustrative module name. Configurations may differ in Android, multiplatform, or custom plugin setups; do not assume every project has the exact same set of configurations.

Configurations commonly compared in a Java application include:

| Configuration | When to inspect |
| --- | --- |
| compileClasspath | Inspect dependencies used to compile main code. |
| runtimeClasspath | Inspect dependencies used to run main code per the build model. |
| testRuntimeClasspath | Inspect dependencies when running tests and compare with the application runtime. |

If the error occurs at runtime, start with the runtime configuration of the exact module. Only then compare compile or test configurations if there are signs of divergence.

### 5.2. Use Dependency Insight to Ask "Why Was This Version Selected?"

~~~powershell
.\gradlew.bat :app:dependencyInsight --dependency org.springframework.data:spring-data-commons --configuration runtimeClasspath
~~~

The `dependencies` report gives the overall picture of a configuration. The `dependencyInsight` report focuses on a single dependency, the requests leading to it, and the selection rationale.

A report may show reasons such as conflict resolution, constraints, rules, or force. The exact labels and layout depend on the Gradle version and dependency-management mechanism used by the project.

Do not stop at the line displaying Commons. Read the selection reasons and the paths beneath it to locate the dependency or policy introducing that version.

### 5.3. Understanding Common Symbols

Condensed example, continuing with illustrative version numbers:

~~~text
+--- com.example:repository-extension:1.0
|    \--- org.springframework.data:spring-data-commons:3.2.5 -> 3.3.1
\--- org.springframework.data:spring-data-commons:3.3.1
~~~

The line `3.2.5 -> 3.3.1` means the dependency requested 3.2.5, yet this configuration selected 3.3.1. It does not state that Gradle will load both versions sequentially.

Other commonly seen symbols:

| Symbol | How to interpret |
| --- | --- |
| A -> B | A request for version A resolved to version B. |
| (*) | This dependency branch was already displayed elsewhere and is omitted here. |
| (c) | A dependency constraint; the line itself does not represent adding a JAR. |

Under Gradle's default resolution, when multiple version requests conflict, the higher version is usually selected. However, constraints, platforms, strict versions, forces, and resolution rules can alter the outcome or cause resolution to fail.

Therefore, do not mechanically apply Maven's "nearest path" rule to Gradle, nor conclude that Gradle always picks the largest number regardless of configuration.

### 5.4. Trace the Source of Constraints or Overrides

When `dependencyInsight` yields unexpected results, inspect the active configuration:

- Direct dependency declarations with versions.
- Platforms/BOMs added via `platform(...)` or the corresponding dependency-management mechanism.
- Constraints with `strictly(...)` or other version requirements.
- `enforcedPlatform(...)`, `resolutionStrategy.force(...)`, or custom rules.
- Convention plugins, shared configs, or version catalogs used by the project.

A version catalog helps centralize coordinates and versions, yet declaring an alias does not automatically guarantee the entire Spring graph is managed compatibly. Nor does it replace inspecting resolution results for the target configuration.

Similarly, seeing the Spring Boot plugin in a Gradle build is not enough to infer how every version is managed. Identify whether the project uses the dependency-management plugin, a BOM via `platform`, or another mechanism, then verify against actual reports.

## 6. Use a BOM as the Reference Point Instead of Guessing Version Numbers

### 6.1. Applications with Spring Boot Managing Dependencies

If the project intentionally uses the Boot-managed dependency set, that is the baseline explaining why a Spring Data version is selected. Upgrading Commons independently can detach Commons from the store modules using it.

When inspecting, ask three questions:

1. Has Boot's dependency-management mechanism actually been applied?
2. Are application dependencies overriding that management result?
3. Is any library or rule forcing the resolver to pick a different version?

With Maven, merely using `spring-boot-maven-plugin` for packaging does not mean Boot's dependency management is inherited. Distinguish the build plugin from a dependency-managing parent or BOM.

### 6.2. Applications Self-Managing the Spring Data Set

A non-Boot project can choose the Spring Data BOM to manage a compatible set of modules. However, the Spring Data BOM does not configure databases, register repositories, or replace ensuring compatibility with the rest of the application.

Regardless of management approach, read actual management results instead of assuming:

- Commons' version must equal Spring Boot's version.
- JPA, MongoDB, and every other module must always carry the exact same version string.
- Simply picking the latest Commons guarantees every library is compatible.

The chosen BOM or version set is a technical reference point; choosing which reference point to adopt belongs to the project's versioning decision.

## 7. Recognizing Common Version Skew Patterns

| Observed pattern | Possible causes | Investigation steps |
| --- | --- | --- |
| Commons differs from the version managed by the intended dependency set. | Direct dependency with a version, active profile, or override. | Inspect effective POM or dependency insight and locate the declaration source. |
| Multiple Commons requests exist, yet only one version is selected. | Libraries depend on different version lines. | Check all paths and compatibility of libraries using Commons. |
| One Spring Data module was upgraded individually while others stayed unchanged. | Local dependency edit outside the BOM mechanism. | Compare the entire Spring Data set against the intended version set. |
| Compiles cleanly, yet method-linkage fails at runtime. | Compile and runtime classpaths differ, or components are incompatible. | Compare configurations/scopes and identify the JAR actually loaded. |
| Works on dev machine, fails in CI or production. | Different profile, build parameters, dynamic dependencies, deployment artifact, or environment. | Collect reports from the exact failing context and inspect the deployment artifact. |
| Direct dependency removed, yet Commons remains. | Another module still pulls Commons in transitively. | Trace the remaining paths in the graph. |
| Version fixed, yet process still throws the old error. | Running an outdated artifact or another class source exists at runtime. | Confirm the exact deployment build and class-loading origin before changing versions further. |

A superseded line in the tree is a clue to investigate, not an order to immediately delete the dependency producing it. Remediation must match the root cause and application needs.

## 8. Connecting to Real Errors

### 8.1. Linkage Errors Do Not Automatically Point to the Skewed Dependency

For example, a stack trace may contain:

~~~text
java.lang.NoSuchMethodError: ...
~~~

This error typically indicates running code references a method that the loaded class definition does not provide with the required signature. In Spring Data, incompatibility between Commons and a component using it is one possibility to check.

A sound analysis workflow:

1. Identify the class and method signature in the error.
2. Identify the calling component and the component providing the target class.
3. Check the selected versions of those components on the runtime classpath.
4. Cross-check against the intended version set.
5. If the tree looks right yet the error persists, verify the actual class origin in the running process.

Do not assume Commons is the culprit just because the stack trace mentions a repository. The error may come from a specific Spring Data module, an extension library, Spring Framework, or another component.

### 8.2. Symptoms to Distinguish

| Symptom | What to inspect |
| --- | --- |
| NoSuchMethodError | Whether the method or signature required by caller code exists in the loaded class; whether components are binary-compatible. |
| AbstractMethodError | Whether the contract and loaded implementation match. |
| ClassNotFoundException | Whether the class is present and discoverable by the active classloader. |
| NoClassDefFoundError | Whether the class is missing, one of its dependencies is missing, or class initialization previously failed. |
| Unable to create repository bean | Could be config, mapping, query naming, or dependencies; read the root cause. |

Do not treat every startup error as version skew. For instance, a derived query using a misspelled property name can prevent repository initialization even when the dependency set is completely consistent.

### 8.3. When You Need to Identify the Loaded Class Origin

In a specific diagnostic scenario, you can observe the Commons class origin directly from the failing process:

~~~java
import java.security.CodeSource;
import org.springframework.data.repository.Repository;

Class<?> type = Repository.class;
CodeSource source = type.getProtectionDomain().getCodeSource();

System.out.println("class=" + type.getName());
System.out.println(
    "origin=" + (source == null ? "unknown" : source.getLocation())
);
System.out.println(
    "version=" + type.getPackage().getImplementationVersion()
);
~~~

This is a diagnostic snippet meant to be placed in an appropriate Java context, not a complete application class. The version value may be null if the manifest omits it; the origin URL also depends on packaging and the classloader.

The output reveals only the origin of the inspected class. If the error involves another class, check that exact class's origin; one class coming from the right origin does not prove all classes in the process come from the expected JAR set.

## 9. Evidence-Based Remediation Workflow

### Step 1: Lock Down the Reproduction Context

Record the application module, profile or build arguments, configuration/scope, and failing environment. Generate reports within that exact context.

### Step 2: Lock Down the Intended Version Set

Confirm whether the project follows Boot dependency management, the Spring Data BOM, or an independently managed version set. Without this reference point, there is insufficient basis to judge whether a lower or higher version is "wrong."

### Step 3: Find the Selected Version and Requesting Sources

Locate Commons first, then the store modules and extension libraries using it. Read both the paths and the selection rationale.

### Step 4: Locate What Caused Divergence from Expectations

That point may be a direct version, profile dependency management, another platform, or a resolution rule. Fix the controlling source rather than adding a second override to fight the first override.

### Step 5: Choose a Minimal, Meaningful Change

Possible approaches depending on the cause:

- Remove unnecessary version overrides to return to the managed dependency set.
- Upgrade or replace an extension library to match the active Spring Data set.
- Adjust the shared managed version set if the project intentionally moves to a different Spring Data line.
- Narrow or remove a rule forcing the wrong version.

An exclusion only removes one dependency path under the applied configuration; it does not supply a compatible replacement and may not remove other paths. Do not exclude Commons from a module that needs it just to make a report look "conflict-free."

Similarly, `force` can make the resolver pick a version, yet does not prove that version provides every API required by all libraries.

### Step 6: Verify After the Change

Regenerate reports with the same module, profile, and classpath; compare the selected version and management source against expectations. Next, test relevant behavior—such as creating repositories, calling paginated queries, or running the auditing flow that previously failed.

If the issue happened in a deployment, verify the fixed artifact actually reached that environment. Do not change versions further just because an old process is still running.

## 10. Report Reading Exercise

An application is intended to use a Spring Data set confirmed by the project. The `repository-extension` library requests Commons 3.2.5, yet the application's report shows 3.3.1 was selected.

Continuing to treat these as illustrative version numbers, answer:

1. Is it certain both copies of Commons are placed into runtime?
2. Can we conclude 3.3.1 is compatible merely because the build succeeds?
3. If 3.3.1 differs from the intended set, where should we look?
4. If the tree matches expectations yet production still throws method-linkage errors, what is the next step?

Analysis hints:

| Question | Evidence-based conclusion |
| --- | --- |
| Are both versions present at runtime? | Cannot be concluded from two requests; check the selected version and inspect actual runtime if needed. |
| Is a successful build sufficient? | No; the extension library might invoke an incompatible API when that feature branch executes. |
| Where to look for the unexpected version selection? | Maven: direct dependencies, effective POM, and profiles; Gradle: dependency insight, platforms, constraints, and rules. |
| What if the tree is right yet production still fails? | Verify the exact deployment artifact, process classpath, and loaded class origin related to the error. |

A useful investigation log should capture: the dependency under inspection, requested version, selected version, management source, classpath context, and corrective action. With this evidence in place, detecting version skew becomes a verifiable procedure instead of endless version-number trial and error.
