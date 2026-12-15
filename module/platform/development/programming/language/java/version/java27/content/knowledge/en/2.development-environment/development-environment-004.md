# Configuring SDK, Language Level, and Build Tools in an IDE

When opening a Java project, an IDE may show no errors in the source code while the terminal build command fails, or the project may build on one machine but fail on another. The cause is often that different components are using different Java versions: the project's JDK, the language level allowed by the editor, the target API and bytecode version, or the JDK running the build tool itself.

With Java 27, you need to configure these components consistently and let the Maven or Gradle configuration act as the single source of truth for both developer machines and CI. The IDE is responsible for recognizing the JDK, providing syntax assistance, and delivering the editing experience; the build tool is responsible for reproducibly compiling, testing, and packaging.

The content below is updated to reflect tool status as of **November 27, 2026**. Java 27 was officially released on September 15, 2026; update JDK 27.0.1.1 was released on November 17, 2026. Java 27 is the latest feature release, while Java 25 remains the latest LTS release. Therefore, use Java 27 when the project or curriculum requires this version; if the project's deployment policy requires an LTS release, choose a project-supported LTS version and specify that exact version in the build. Refer to the [Oracle Java Downloads page](https://www.oracle.com/java/technologies/downloads/) and [JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html).

## 1. Distinguishing Java Configuration Layers

Similarly named fields in IDEs and build tools serve different purposes. Before changing a configuration, determine accurately which component controls the version.

| Component | Meaning | Example with Java 27 |
| --- | --- | --- |
| Project JDK (Project SDK or Project JDK) | The Java toolkit that the IDE attaches to the project, including compiler, runtime, and development tools | JDK 27 |
| Language level | The syntax and language features that the IDE permits in source code | Java 27; select Preview only if the project actually uses preview features |
| Target compilation version (release) | Limits the syntax, Java SE APIs, and class file format produced by the compiler | 27 if running on Java 27; 25 if the artifact must be Java 25 compatible |
| JDK running the build tool | The JVM used to launch the Gradle daemon or Maven process | Can be JDK 27 if supported by the build tool version |
| Java toolchain | The specific JDK selected by the build tool for compile, test, run, or javadoc tasks | JDK 27, independent of the JDK launching Gradle/Maven in appropriate configurations |
| IDE's own runtime | The Java runtime used by the IDE to run its UI and internal services | Managed by the IDE distribution; not the application's Project SDK |

For example, a team can run Gradle with JDK 27, compile with a JDK 27 toolchain, yet set **release** to 25 to ensure the application uses only Java 25 syntax and APIs. In that case, having JDK 27 installed does not automatically permit the application to depend on Java 27 APIs.

Conversely, if the project needs to use Java 27 APIs, both the selected compiler and **release** must support Java 27. Changing only the Language level in the IDE is not enough to change the build configuration.

## 2. Preparing the JDK and Checking Java 27 Support

### 2.1. Installing JDK 27

Choose a JDK distribution matching your operating system and organizational policy. You can use Oracle JDK, Eclipse Temurin, Amazon Corretto, Azul Zulu, Microsoft Build of OpenJDK, Red Hat Build of OpenJDK, or an OpenJDK distribution approved by your organization. Whichever vendor you choose, standardize the vendor and update version across machines if the project requires strict reproducibility.

At the time of updating this article, Oracle's download page lists JDK 27.0.1.1. During installation, select the package matching your operating system and CPU architecture; install the **JDK** to get the compiler and development tools, rather than just installing an end-user runtime.

After installing, verify in the terminal:

~~~~bash
java -version
javac -version
~~~~

Both commands should point to the expected installation. If the results do not match, check which JDK the terminal is finding before changing the IDE. The SDK setting in an IDE can point directly to a JDK folder, so the IDE and terminal may be using two different installations.

### 2.2. Checking That the IDE Supports Java 27

Not every IDE version understands the syntax of a new JDK as soon as the JDK is installed on the machine. You need an IDE version or Java support component capable of parsing the project's version accurately.

| IDE | Confirmed Java 27 Support | Configuration Notes |
| --- | --- | --- |
| IntelliJ IDEA | IntelliJ IDEA 2026.3 lists Java 27 and preview features | Set Project SDK and Language level in Project Structure |
| Eclipse IDE | Eclipse 2026-09 (4.41) has a stable Java 27 support package | Install Java 27 Support, then select execution environment JavaSE-27 |
| Visual Studio Code | Red Hat's Java extension supports Java 27 | Declare project JDKs via **java.configuration.runtimes**; Maven/Gradle projects still need matching build configuration |

Verification documentation: [IntelliJ IDEA supported Java versions](https://www.jetbrains.com/help/idea/supported-java-versions.html), [Java 27 in IntelliJ IDEA](https://blog.jetbrains.com/idea/2026/09/java-27-in-intellij-idea/), [Java 27 Support for Eclipse 2026-09](https://marketplace.eclipse.org/content/java-27-support-eclipse-2026-09-441), and [Java extension for Visual Studio Code](https://github.com/redhat-developer/vscode-java).

## 3. Configuring Project SDK and Language Level in IDEs

### 3.1. IntelliJ IDEA

IntelliJ IDEA 2026.3 supports Java 27. Follow these steps:

1. Open **File → Project Structure → Project**.
2. In **SDK**, select the installed JDK 27. If the JDK is not registered yet, select **Add JDK from Disk** and point to the installation directory; or download a JDK from the **Download JDK** dialog.
3. In **Language level**, choose **27 – No new language features** for standard Java 27 source code.
4. Open the **Modules** section and ensure modules use the Project SDK or an SDK matching the module's build configuration.
5. Check the Run/Debug configuration so the application process uses the right project JDK.
6. If the project uses Maven or Gradle, re-sync the project after updating the build file so the IDE picks up the new configuration.

For a standard Java 27 project, the standard Language level 27 option is sufficient. IntelliJ IDEA describes this level as having no new language features in the release; new language features still in preview status must be enabled separately. Do not choose the Preview level just to suppress an IDE warning.

Do not confuse Project SDK with the runtime used to launch IntelliJ IDEA. Changing the IDE's internal runtime is not how you configure the application's Java version.

### 3.2. Eclipse IDE

Eclipse 2026-09 (4.41) provides Java 27 support through the **Java 27 Support for Eclipse 2026-09 (4.41)** package. If JavaSE-27 does not appear in the execution environment list yet, install the support package from Eclipse Marketplace or the update site published by Eclipse:

~~~~text
https://download.eclipse.org/jdt/updates/4.41-P-builds/
~~~~

After installation:

1. Open **Window → Preferences → Java → Installed JREs**.
2. Add JDK 27 by selecting the JDK directory, then check that JDK if you want to set it as the workspace default.
3. Open **Project → Properties → Java Build Path → Libraries** and inspect the project's **JRE System Library**. Select execution environment **JavaSE-27** or the corresponding JDK 27.
4. Open **Project → Properties → Java Compiler** and set the compiler compliance level to 27.
5. For Maven or Gradle projects, refresh the project configuration from the build descriptor after updating the build configuration.

The Eclipse Marketplace page confirms the support package has Production/Stable status and the installation can be verified by creating a Java project with the default execution environment set to JavaSE-27. Do not use an older Eclipse version and merely swap the JDK on the machine expecting the editor to understand all Java 27 syntax.

### 3.3. Visual Studio Code

With VS Code, install Extension Pack for Java or the appropriate Java extension. The Java extension currently supports source code up to Java 27. To map an installed JDK into the workspace, open Settings JSON and add the following configuration; replace the example path with the actual path on your machine:

~~~~json
{
  "java.configuration.runtimes": [
    {
      "name": "JavaSE-27",
      "path": "C:\\Java\\jdk-27",
      "default": true
    }
  ]
}
~~~~

The **name** property must identify the execution environment accurately; **path** must point to the JDK root directory, not the **bin** directory. You can declare multiple JDKs in this array if the machine needs to open projects using different Java versions. Set only one runtime as the default for standalone Java folders not managed by Maven or Gradle.

For projects with **pom.xml** or **build.gradle**, the build descriptor is where compilation version and toolchain must be declared. After editing the build file, run **Java: Reload Projects** from the Command Palette so the Java Language Server reloads the configuration. The JDK running the Java Language Server is a separate component; platform-specific extension builds may bundle a runtime for this service, while the project JDK still needs to be declared separately.

## 4. Making the Build Configuration the Single Source of Truth

Setting the SDK and Language level helps the IDE understand source code, but the build file decides how the compiler runs on developer machines and in CI. Record the Java version in configuration managed alongside the source code, then let the IDE import or sync from that configuration.

### 4.1. Gradle Projects

Gradle 9.8.0 and newer support Java 27 for both the Gradle daemon and Java toolchains. You can declare the toolchain and restrict compilation APIs in **build.gradle.kts**:

~~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 27
}
~~~~

These two settings serve distinct roles:

- **toolchain** instructs Gradle to select JDK 27 for supported Java tasks, such as compilation and testing.
- **options.release** instructs the compiler to compile targeting Java SE 27: validating syntax, Java SE APIs, and generating class files suitable for that release.

If the project uses Gradle Groovy DSL (**build.gradle**), the equivalent configuration is:

~~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
}
~~~~

If the application must run on Java 25 LTS, you can keep the JDK 27 toolchain while setting **options.release = 25**, provided the related tasks and libraries are compatible with that choice. In that case, the compiler restricts source code and APIs to Java 25. The **release** setting does not automatically choose the JVM that runs the application or tests; add a test job or launcher configuration using JDK 25 to verify behavior on the actual deployment runtime. Do not set **release** higher than the actual JDK version used as the compiler.

The Gradle daemon is the process executing Gradle; the toolchain is the JDK dedicated to project tasks. These two versions can be managed separately. Check the wrapper version and compatibility before upgrading the JDK running the daemon. According to the current compatibility matrix, Java 27 is supported for running Gradle starting from 9.8.0; Gradle 9.8.0 also announces Java 27 support for both the daemon and toolchains. See [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html), and [Gradle 9.8.0 Release Notes](https://docs.gradle.org/9.8.0/release-notes.html).

For projects using the Gradle Wrapper, check the version in **gradle/wrapper/gradle-wrapper.properties** and update the wrapper following the project's upgrade process. The wrapper ensures developer machines and CI use the same Gradle version. Gradle supporting Java 27 also does not guarantee every third-party plugin already supports this JDK; check plugins involved in building, code analysis, or testing individually.

### 4.2. Maven Projects

With Maven, set the compilation version using the **maven.compiler.release** property and specify the Maven Compiler Plugin version explicitly in **pom.xml**. Example using JDK 27 to compile a Java 27 application:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
        </plugin>
    </plugins>
</build>
~~~~

**release** passes the corresponding option to the compiler, enabling the compiler to control language rules, available Java SE APIs, and bytecode format together. Therefore, it is preferable to setting only the language level and bytecode version separately. Plugin 3.16.0 is the stable version currently published by Apache Maven on the Compiler Plugin page; continue checking the plugin page when upgrading builds.

By default, Maven Compiler Plugin uses the **javac** belonging to the JDK running Maven. If Maven runs on a different JDK than the one you want to use for compilation, configure Maven Toolchains to select the appropriate compiler JDK. This is especially useful when an IDE starts Maven with a separate runtime or a team has multiple projects using different JDKs. Refer to [Maven Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html), [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/), and [Maven Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains).

In IntelliJ IDEA or Eclipse, after changing **pom.xml**, reload the Maven project. In VS Code, run **Java: Reload Projects** or trigger a Maven project update. When properly imported, the IDE obtains compiler settings from Maven and avoids maintaining two independent configurations.

### 4.3. Why You Must Distinguish the Build-Running JDK from the Compiling JDK

Suppose Maven is started with JDK 25, but the project requires compiling with JDK 27. Simply setting **maven.compiler.release** to 27 does not give JDK 25 a Java 27 compiler. Select JDK 27 via Maven Toolchains or run Maven with JDK 27.

Similarly, Gradle can run the daemon on a supported JVM and use a separate toolchain for compile/test tasks. Gradle recommends toolchains to explicitly specify the project's JDK, and recommends **--release** when strict cross-compilation is needed. **release** does not select a JDK; the toolchain determines which compiler JDK is used.

## 5. When Should You Enable Java 27 Preview Features?

By default, use the standard Java 27 language level. Preview features are only for trying out features that have not yet become a permanent part of the language. In Java 27, IntelliJ IDEA 2026.3 displays the **27 (Preview)** level for *Primitive types in patterns, instanceof, and switch (fifth preview)*. Do not enable preview for a project if the source code does not use this feature.

Preview must be enabled at both compilation and runtime. The compiler and JVM must come from the same Java release containing the corresponding preview. For example, compile Java 27 code using preview with:

~~~~bash
javac --enable-preview --release 27 Example.java
java --enable-preview Example
~~~~

If using Gradle, configure the compiler, test JVM, and JavaExec:

~~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
~~~~

If using Maven Compiler Plugin, the following property enables preview in the compiler:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <maven.compiler.enablePreview>true</maven.compiler.enablePreview>
</properties>
~~~~

The process running the application, tests, or Maven execution tool must also receive the **--enable-preview** VM option. For instance, when running directly with Java, add this option to the **java** command; when running from an IDE, add it to the VM options of the Run/Debug Configuration; when running tests with Maven, configure the VM arguments of the corresponding test runner. If the project already has **argLine** or other JVM arguments, append the option rather than overwriting existing parameters.

Preview features may change or be removed in future releases. Class files depending on a release's preview features are bound to that release, so code compiled with preview should not be treated as a long-term compatible output. Gradle also recommends restricting preview features to experimentation and avoiding publishing libraries using preview features to broad consumers. See [Oracle Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) and [Gradle: Enabling Java Preview Features](https://docs.gradle.org/current/userguide/building_java_projects.html).

## 6. Synchronizing the IDE, Build Tool, and Runtime Environment

After configuring, check in the following order:

1. **Check the installed JDK:** run **java -version** and **javac -version** in the terminal.
2. **Check the JVM running the build tool:** run **./gradlew -version** or **./mvnw -v** to see which JVM Gradle/Maven is using. On Windows PowerShell, use **.\gradlew.bat -version** or **.\mvnw.cmd -v**.
3. **Check toolchain and release:** inspect **toolchain** and **options.release** in Gradle, or **maven.compiler.release** and Maven Toolchains in Maven.
4. **Sync the IDE:** reload the Gradle/Maven project so the IDE reloads configuration from the build file.
5. **Check run configurations:** confirm Run/Debug and the test runner use a JDK compatible with the project; if using preview, these processes must also receive **--enable-preview**.
6. **Build from the terminal:** run the build task used by the project, such as **./gradlew clean test** or **./mvnw clean verify**. This step confirms the configuration managed in the repository works outside the IDE.

When a team collaborates across multiple machines, prefer committing the Gradle Wrapper or Maven Wrapper and the project's Java version configuration to the repository. Do not rely on a default JDK that exists only on a personal machine, because CI or a teammate's machine may choose a different version.

## 7. Troubleshooting Common Configuration Issues

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| IDE recognizes Java 27 syntax, but the build reports release 27 is not supported | The actual compiler is still running with an older JDK | Check the Maven/Gradle JVM and JDK toolchain; select a JDK 27 compiler |
| Terminal build succeeds, but the IDE reports syntax errors | The IDE does not yet support Java 27 or the project model is out of sync | Update the IDE/Java extension to a version supporting Java 27, then reload the Maven/Gradle project |
| Gradle fails to start with JDK 27 | The Gradle Wrapper has not reached a version supporting running on Java 27 | Use Gradle Wrapper 9.8.0 or newer and check plugin compatibility |
| Application compiles, but fails when running on Java 25 | Build allowed using APIs newer than the deployment environment | Set **release** to 25 and compile with a JDK/toolchain capable of producing that target |
| Preview code compiles, but fails at runtime | The JVM running the app or tests does not have preview enabled, or uses the wrong JDK version | Enable **--enable-preview** on the running process and use the exact JDK 27 |
| IDE and terminal display two different Java versions | Project SDK, build tool runtime, and PATH point to different JDKs | Compare Project SDK, Maven/Gradle JVM, toolchain, and verification command outputs |
| Local machine build passes, but CI fails | Local machine has a JDK or plugin missing in CI, or wrapper/build file has unpinned versions | Commit wrapper and toolchain/release configuration to the repository; use the same configuration in CI |

Do not resolve errors by arbitrarily raising the Language level. Read the error message to identify which compiler is running, which release is requested, and which process is launching the application.

## 8. Java 27 Project Configuration Checklist

- [ ] Development machine has a JDK 27 accepted by the organization or project installed.
- [ ] IDE is running a version that supports Java 27.
- [ ] Project SDK/Project JDK points to the right JDK.
- [ ] Language level is standard Java 27; enable Preview only when the source code explicitly requires it.
- [ ] Gradle Wrapper or Maven Wrapper is pinned in the repository.
- [ ] Build file declares toolchain and release version matching the deployment environment.
- [ ] Gradle Wrapper uses a version supporting running on JDK 27 if the daemon runs on JDK 27.
- [ ] Maven Compiler Plugin has an explicit version and Maven Toolchains are configured if the compiler JDK differs from the JVM running Maven.
- [ ] IDE has reloaded the project after build file changes.
- [ ] Run/Debug and test runners use an appropriate JDK; if using preview, preview is enabled at both compile and runtime.
- [ ] Terminal build succeeds using the project's wrapper.

When these items align, the IDE, build tool, and CI compile source code under the same Java version contract. This prevents machine-specific issues and helps the team accurately control Java 27 feature usage across the entire development lifecycle.
