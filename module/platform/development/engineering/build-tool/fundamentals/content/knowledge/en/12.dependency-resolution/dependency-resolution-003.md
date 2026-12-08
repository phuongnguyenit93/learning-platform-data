# When a Library Appears Through Multiple Dependency Paths

In a Java project, a library can be introduced into the build through multiple different dependencies. For example, an application depends on a UI library, which in turn depends on a logging library. At the same time, an HTTP library also depends on that same logging library, but requests a different version. In that situation, the logging library appears through multiple paths in the dependency graph.

This is a transitive dependency scenario and is commonly referred to as a dependency version conflict. The build tool must decide which version is placed on the classpath while ensuring that components are compiled and executed with a compatible set of libraries.

Understanding how a library appears through multiple paths explains why a particular version is chosen, how to inspect the dependency tree, how to manage versions centrally, and when to exclude a dependency. Do not look solely at the library name in a POM or build script; examine every path leading to that library.

## 1. Direct dependencies and transitive dependencies

A dependency is direct when the project declares that it uses it. A transitive dependency is introduced through another dependency.

For example, the application declares:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>reporting-client</artifactId>
            <version>2.1.0</version>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>http-adapter</artifactId>
            <version>1.4.0</version>
        </dependency>
    </dependencies>

Suppose the two libraries have the following dependencies:

    reporting-client:2.1.0
        +----> com.example:shared-utils:1.8

    http-adapter:1.4.0
        +----> com.example:shared-utils:2.0

The application does not declare `shared-utils` directly, yet the library is requested via both `reporting-client` and `http-adapter`. The dependency tree looks like:

    application
       |----> reporting-client:2.1.0
       |          +----> shared-utils:1.8
       |
       +----> http-adapter:1.4.0
                  +----> shared-utils:2.0

Both paths lead to a module with the same `groupId` and `artifactId` coordinates, but they request two different versions. The build tool must apply resolution rules to determine the shared version.

## 2. Identifying a module in the dependency graph

In Maven, an artifact is typically identified by:

- **groupId:** the group or organization that owns the artifact.
- **artifactId:** the artifact name.
- **version:** the version.
- **type/packaging:** the artifact type, such as `jar` or `pom`.
- **classifier:** an additional variant qualifier, if any.

In Gradle, an external module is typically identified by `group`, `name`, and `version`. When analyzing conflicts, first determine whether the paths actually request the same module.

Two libraries with similar names are not necessarily the same module. For example:

    org.example:json-core
    org.example:json-adapter

are two different artifacts. Conversely, the requests:

    com.example:shared-utils:1.8
    com.example:shared-utils:2.0

both target the same module `com.example:shared-utils` at different versions.

If `groupId` or `artifactId` differs, version selection rules for the same module do not automatically apply between them, even if the two libraries provide similar functionality or contain Java classes with the same names.

## 3. Why can a library appear through multiple paths?

Libraries are built in layers. A library exposing its API often relies on other libraries to perform its work. When a project uses that library, its published dependencies can be pulled in along with it.

Common causes include:

### Multiple libraries share a common foundation

Logging, JSON, HTTP, annotation, collections, or utility libraries are frequently used by many components. Each component may have been developed at a different time and declare a different version.

### Libraries are upgraded out of sync

Library A has upgraded a dependency to a newer version, while library B has not updated yet and still requests an older version. When an application uses both A and B, the graph can contain multiple requests for the same module.

### Multi-level transitive dependencies

Conflicts do not necessarily sit immediately beneath direct dependencies. A library may appear at the third or fourth level:

    application
       +----> client-a
       |          +----> protocol
       |                     +----> shared-core:1.6
       |
       +----> client-b
                  +----> transport
                             +----> shared-core:2.1

If you read only direct dependencies in the POM, you will not see which paths request `shared-core`.

### Dependencies declared by multiple internal modules

In a multi-module build, a web module and a batch module may both depend on a foundational library. When packaging the combined application, dependency paths can converge and must be resolved according to the build tool's rules.

## 4. How Maven selects a version: nearest definition

Maven uses dependency mediation to resolve cases where the same artifact is requested at multiple versions. The core rule is **nearest definition**: the version declared on the shortest path from the root project is generally chosen.

For example:

    application
       +----> client-a
       |          +----> shared-core:1.6
       |
       +----> client-b
                  +----> transport
                             +----> shared-core:2.1

If `application` does not declare `shared-core` directly, the path through `client-a` has depth 2, while the path through `client-b` and `transport` has depth 3. Under the nearest definition rule, Maven chooses `shared-core:1.6` because it appears at a shallower depth.

This can be surprising: the higher version number is not necessarily chosen. Maven prioritizes graph distance under its mediation rules rather than simply picking the newest version.

### When two versions are at the same depth

If two requests are at the same depth, Maven chooses the dependency declared first in declaration order within the POM at that level. Therefore, changing dependency order can alter the resolution outcome when depths are tied.

Do not rely on declaration order for long-term version management. A clearer approach is to specify the desired version with `dependencyManagement` or declare the dependency directly when the application needs to control that version.

### Declaring directly to control the version

If the application directly declares:

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>shared-core</artifactId>
        <version>2.1</version>
    </dependency>

then the direct dependency at depth 1 is closer than transitive requests. Maven will normally select version `2.1` for `shared-core` in that graph.

This is a way to steer mediation, but it also means the application actively takes responsibility for the compatibility of the selected version with dependent libraries.

## 5. Managing versions with dependencyManagement

Maven allows centralized version management via the **dependencyManagement** section. This configuration defines the versions and dependency attributes the project wants applied when the corresponding dependencies are declared or pulled in.

For example:

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>shared-core</artifactId>
                <version>2.1</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

Important point: `dependencyManagement` by itself does not add `shared-core` to the classpath. It provides management rules for the dependency when that dependency is declared directly or appears through the dependency tree.

When a transitive dependency has coordinates matching a managed entry, Maven can apply the managed version to control the resolved version. This is useful when multiple modules need to use the same version of a foundational library.

### Difference between dependencies and dependencyManagement

| POM Section | Role |
| --- | --- |
| **dependencies** | Declares dependencies that the project actually needs. |
| **dependencyManagement** | Manages versions and dependency attributes, typically inherited or applied to dependencies declared elsewhere. |

For example, a parent POM may manage the version:

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>shared-core</artifactId>
                <version>2.1</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

A child module's POM still needs to declare the dependency if that module's source code uses it directly:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>shared-core</artifactId>
        </dependency>
    </dependencies>

The version can be inherited from `dependencyManagement`.

## 6. Using a BOM to manage a group of versions

A BOM (Bill of Materials) is a POM that acts as a collection of version management rules for multiple related dependencies. Using a BOM helps modules share a controlled set of versions.

For example:

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example.platform</groupId>
                <artifactId>platform-bom</artifactId>
                <version>5.2.0</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

After importing the BOM, the project can declare dependencies managed by the BOM without repeating their versions:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>shared-core</artifactId>
        </dependency>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>http-client</artifactId>
        </dependency>
    </dependencies>

A BOM does not automatically add every library to the application. It supplies versions and management metadata. The project still declares the dependencies it actually needs to use.

When multiple modules import a compatible BOM, upgrading the platform version can be done centrally, reducing the chance of each module picking a different version.

## 7. Exclusion: removing a dependency on a path

Sometimes a library pulls in an unnecessary or conflicting dependency. Maven supports **exclusions** to remove a transitive dependency from a specific dependency.

For example:

    <dependency>
        <groupId>com.example</groupId>
        <artifactId>reporting-client</artifactId>
        <version>2.1.0</version>
        <exclusions>
            <exclusion>
                <groupId>com.example</groupId>
                <artifactId>shared-core</artifactId>
            </exclusion>
        </exclusions>
    </dependency>

The exclusion applies to the path through `reporting-client`. If `shared-core` is still pulled in through `http-adapter`, that dependency can still appear in the tree.

After excluding it, if the application needs `shared-core`, explicitly declare a compatible version:

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>shared-core</artifactId>
            <version>2.1</version>
        </dependency>
    </dependencies>

Do not use exclusions solely to shorten the dependency tree. Before removing a dependency, verify that the parent library can function without it, or that the dependency is replaced by another compatible version. Incorrect exclusions can cause `NoClassDefFoundError` or `NoSuchMethodError` at runtime.

## 8. Dependency scope affects the classpath

A dependency may have its version selected yet still not appear on every classpath. Maven scope determines which phases a dependency is used in and whether it is propagated transitively.

Common scopes include:

| Scope | Main source compilation | Running the application | Testing | Transitive propagation |
| --- | --- | --- | --- | --- |
| **compile** | Yes | Yes | Yes | Yes |
| **provided** | Yes | Usually provided by environment | Yes | Not propagated like regular compile |
| **runtime** | Not used for main compilation | Yes | Yes | Yes |
| **test** | No | No | Yes | Not propagated |

For example, a logging library might be pulled in via a `runtime` dependency. If you inspect only the compile classpath, you may not see it even though it is present in the runtime dependency graph.

When investigating conflicts, examine both the selected version and the dependency scope. Two dependency paths may have different scopes; build tools apply specific scope combination rules. Do not conclude that a library is unused simply because it is absent from the compile classpath.

## 9. Viewing the Maven dependency tree

The essential command for investigating transitive dependencies is:

    mvn dependency:tree

This command displays the dependency structure along each path. When focusing on a specific library:

    mvn dependency:tree -Dincludes=com.example:shared-core

You can ask Maven to display additional details:

    mvn dependency:tree -Dverbose

Depending on the Maven Dependency Plugin version, verbose mode can reveal nodes omitted due to conflict and explain why a version was not selected.

Abbreviated example:

    application
    +- reporting-client:2.1.0
    |  - shared-core:1.8
    - http-adapter:1.4.0
       - shared-core:2.0

When reading the output, note:

- Which path pulls the library in.
- Which version is requested on each path.
- Which version is selected.
- Which nodes are omitted due to conflict.
- The scope of each dependency.
- Whether any dependencies are omitted due to exclusions or profiles.

You can save the output to a file to compare across builds:

    mvn dependency:tree -DoutputFile=dependency-tree.txt

This is a useful way to see how a library upgrade changes the dependency tree.

## 10. Conflict resolution in Gradle

Gradle also builds a dependency graph and has mechanisms to resolve multiple versions of the same module. By default behavior, Gradle typically picks the highest version among the requested versions for the same module, taking version constraints, rules, and configured metadata into account.

For example, an application has two dependencies:

    dependencies {
        implementation 'com.example:shared-core:1.8'
        implementation 'com.example:http-adapter:2.0'
    }

Suppose `http-adapter` pulls in `shared-core:2.1`. By default, Gradle can select `shared-core:2.1` when resolving that module.

This differs from Maven's nearest definition rule. Do not apply Maven reasoning to a Gradle build or vice versa. Check the rules of the tool in use.

### Viewing the dependency tree in Gradle

Gradle provides the `dependencies` task:

    ./gradlew dependencies

To inspect a specific configuration:

    ./gradlew dependencies --configuration runtimeClasspath

To explain why a module was selected:

    ./gradlew dependencyInsight --dependency shared-core --configuration runtimeClasspath

On Windows, replace `./gradlew` with `gradlew.bat`.

The `dependencyInsight` task typically displays requested versions, the selected version, and reasons such as conflict resolution, constraints, or rules. It is a useful tool when a library appears through multiple paths.

### Forcing versions and version constraints

Gradle has multiple mechanisms to guide versions:

- **constraints:** add version requirements or limits for a module.
- **platform/BOM:** align versions belonging to a platform.
- **strictly:** strictly restrict allowed versions under a constraint.
- **resolutionStrategy:** customize dependency resolution in special cases.

Example using a platform:

    dependencies {
        implementation platform('com.example:platform-bom:5.2.0')
        implementation 'com.example:shared-core'
        implementation 'com.example:http-client'
    }

The platform introduces dependency constraints from the BOM into the resolution process. Modules managed by the BOM can be aligned to a compatible set of versions.

Do not force a version merely to silence a conflict notice. A forced version may be incompatible with a library expecting a different API. Confirm compatibility and run tests before applying it.

## 11. Selecting a version does not guarantee compatibility

Mediation rules only determine which version is placed on the classpath. They do not prove that the version is compatible with every dependent library.

For example, `reporting-client` was compiled against `shared-core:1.x` and calls the method:

    sharedCore.legacyFormat()

The application selects `shared-core:2.x`, yet the newer version removed that method. The build may still compile if the application's source code does not directly call the removed method. When `reporting-client` executes, the JVM can throw:

    java.lang.NoSuchMethodError

Incompatibility-related errors can include:

- **NoSuchMethodError:** a method required by bytecode does not exist in the loaded class.
- **NoClassDefFoundError:** a needed class is absent from the runtime classpath or cannot be loaded.
- **AbstractMethodError:** an implementation does not provide an abstract method required by the calling code.
- **ClassCastException:** runtime types are incompatible with a type cast.

Therefore, after changing the selected version, run appropriate tests, especially integration tests or tests exercising code paths that use the affected library.

## 12. Preventing unintended multiple versions

A dependency tree can be valid from a resolution standpoint yet still contain unwanted versions. Projects should have a policy to detect and prevent critical conflicts.

### Maven Enforcer Plugin

The Maven Enforcer Plugin has a **dependencyConvergence** rule to detect cases where the same dependency is requested at different versions in the tree.

For example:

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.5.0</version>
                <executions>
                    <execution>
                        <id>enforce-dependency-convergence</id>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <dependencyConvergence/>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>

When the rule is enabled in the lifecycle, the build can fail if non-convergent versions are detected under the rule. The team must decide whether to permit certain exceptions and how to handle them.

### Gradle conflict checking

Gradle normally resolves conflicts by selecting a version under default rules. If you want the build to fail when a conflict occurs instead of automatically picking a version, you can configure:

    configurations.configureEach {
        resolutionStrategy.failOnVersionConflict()
    }

This setting can be useful in projects that want strict version consistency and want developers to handle conflicts explicitly. Evaluate its scope carefully because some dependency ecosystems are designed expecting Gradle to pick the higher version under default rules.

## 13. Workflow when a library appears through multiple paths

When you detect the same module requested at multiple versions, you can proceed in sequence:

1. **Identify the module:** compare `groupId`/`artifactId` or `group`/`name` to be sure the nodes represent the same module.
2. **Inspect all paths:** use `dependency:tree` or `dependencyInsight` to see which dependencies pull the library in.
3. **Record requested versions:** do not record only the final selected version.
4. **Understand tool rules:** Maven uses nearest definition; Gradle defaults to selecting the highest version while considering constraints and rules.
5. **Check compatibility:** review release notes, API changes, and version requirements of dependent libraries.
6. **Choose management approach:** use `dependencyManagement`/BOM, platform/constraints, or direct version declaration when appropriate.
7. **Exclude only when needed:** remove unwanted dependency paths and ensure required dependencies remain provided.
8. **Test:** run compile, unit tests, and integration tests related to the library whose version changed.
9. **Maintain long-term policy:** add convergence checks or a dependency review process if conflicts recur frequently.

## 14. Combined example: investigating shared-core

Suppose the application has the following dependency tree:

    application
    +- com.example:reporting-client:2.1.0
    |  - com.example:shared-core:1.8
    - com.example:http-adapter:1.4.0
       - com.example:shared-core:2.0

With Maven, if both paths have equal depth, dependency declaration order can determine the selected version. If one path is shorter, nearest definition prioritizes the version on the closer path.

The team decides to use `shared-core:2.0`. This version can be declared directly or managed via `dependencyManagement`:

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.example</groupId>
                <artifactId>shared-core</artifactId>
                <version>2.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

After updating, run:

    mvn dependency:tree -Dincludes=com.example:shared-core
    mvn clean verify

Checking the tree shows which version actually resolved, and `verify` executes configured verification steps. If `reporting-client` is incompatible with `2.0`, upgrade `reporting-client` to a compatible version or choose a `shared-core` version supported by both libraries. Simply forcing `2.0` does not fix an API incompatibility.

## 15. Common mistakes

### Assuming Maven always selects the highest version

Maven uses nearest definition, not a highest-version-number rule. Inspect path depth and the dependency tree.

### Assuming Gradle and Maven resolve identically

The two tools have different default rules. Use the right inspection tool and read the version selection reasons.

### Inspecting only direct dependencies

Conflicts often lie deep inside transitive dependencies. Use the dependency tree or `dependencyInsight` to find full paths.

### Adding an exclusion without replacing a needed dependency

Removing a node from one path can cause missing classes at runtime. Check all remaining paths and declare a replacement dependency if the application needs it.

### Forcing a version without checking APIs

A single version does not equal compatibility. Check release notes and run tests after making changes.

### Confusing dependencyManagement with dependencies

`dependencyManagement` only manages versions and attributes; it does not automatically add libraries to the project.

## 16. Conclusion

When a library appears through multiple dependency paths, the build graph contains multiple requests for the same module. Maven and Gradle apply resolution rules to determine the version used, but the two tools' default rules differ. Maven prioritizes nearest definition; Gradle defaults to selecting the highest version among requests, accounting for version constraints and rules.

Dependency tree and `dependencyInsight` help trace the source of each request. `dependencyManagement`, BOMs, platforms, and constraints help manage versions consistently; exclusions remove a specific dependency path when there is a clear reason. After resolving a conflict, check API compatibility and run relevant tests, because successfully selecting a single version does not by itself prove that every library works properly with that version.
