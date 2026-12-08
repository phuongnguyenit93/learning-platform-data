# Project Root, Repository Root, and Current Working Directory

When working with a Java project, we often hear the terms *project root*, *repository root*, and *current working directory*. All three can be referred to simply as the "root directory" in everyday conversation, yet they represent three different reference points. Confusing them can prevent Git from finding the repository, cause Gradle or Maven to pick the wrong build, make scripts read the wrong configuration file, or cause an application to run inside an IDE but fail in the terminal/CI.

To determine a path correctly, first ask: which reference point is that path resolved from? Does that reference point belong to Git, the build structure, or the running process? Once you answer this question, you can choose the right command and configuration for each tool.

## 1. Three Concepts to Distinguish

### 1.1. Repository Root

The **repository root** is the root directory of a code repository managed by a version control system. In Git, it is the root of the working tree. This directory typically contains the `.git` directory or marker, along with the directories, files, and documentation tracked within the same repository.

For example, a repository can contain multiple projects or multiple independent builds:

```text
company-workspace/             # Git repository root
├── .git/
├── README.md
├── java-learning/
│   ├── settings.gradle
│   ├── gradlew
│   ├── build.gradle
│   └── module/
├── learning-platform/
│   ├── package.json
│   └── src/
└── scripts/
```

In this example, `company-workspace/` is the Git repository root. It is the reference point Git uses to manage files in the working tree. The `java-learning/` directory can still be the root of a Gradle build located inside that repository.

The repository root does not necessarily have to contain `build.gradle`, `settings.gradle`, or `pom.xml`. A repository can be a monorepo containing multiple applications, libraries, documentation, and tools. It is also possible for a repository to contain only a single project, in which case the repository root and the project root directory happen to coincide.

In Git, you can query the location of the working tree root with:

```bash
git rev-parse --show-toplevel
```

On PowerShell, you run the same Git command:

```powershell
git rev-parse --show-toplevel
```

This command must be invoked inside the repository's working tree. If the current directory does not belong to any repository, Git reports an error. The `-C` option allows you to specify a directory for Git to execute the command without changing the terminal's working directory:

```bash
git -C /work/company-workspace/java-learning status
```

```powershell
git -C 'D:\work\company-workspace\java-learning' status
```

Git searches for the repository starting from the specified location and its parent directories according to its rules. Therefore, running `git status` in a subdirectory can still operate on the parent repository. Path output may be presented relative to the current directory or as Git chooses, but the identified repository remains the same working tree.

### 1.2. Project Root or Build Root (project/build root)

In general conversation, the **project root** is usually the directory containing a project's main configuration and structure. For a Gradle or Maven project, this is often where the corresponding build descriptor or settings file resides. However, you need to check the tool in use and the actual configuration to determine that reference point accurately.

With Gradle, there is a more specific concept: the **root project** of a build. In a multi-project build, the root project is the top-level project; subprojects are declared via `settings.gradle` or `settings.gradle.kts`. The build directory is commonly referred to as `rootDir`, while each individual project's directory is represented by `projectDir`.

Example:

```text
java-learning/                    # Gradle build root / root project directory
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── app/
│   └── build.gradle              # subproject :app
└── domain/
    └── build.gradle              # subproject :domain
```

In this example:

- `java-learning/` is the root directory of the Gradle build and the directory of the root project.
- `app/` is the directory of the `:app` subproject.
- `domain/` is the directory of the `:domain` subproject.
- `settings.gradle` describes the root project name and the projects participating in the build.

The contents of `settings.gradle` might be:

```groovy
rootProject.name = 'java-learning'

include 'app', 'domain'
```

The root project name (`rootProject.name`) and the root directory path (`rootDir`) are related, but they are not the same thing. Renaming a project does not mean moving the directory on disk. Similarly, the directory name `java-learning` does not automatically determine the project name if settings specify a different name.

With Maven, the project directory is usually the directory containing `pom.xml`. In a multi-module model, a parent POM can act as an aggregator, declaring child modules:

```text
shop-system/                      # aggregator directory (may also be the parent POM)
├── pom.xml
├── shop-api/
│   └── pom.xml
├── shop-domain/
│   └── pom.xml
└── shop-data/
    └── pom.xml
```

The POM in `shop-system/` may declare:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>shop-system</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>shop-api</module>
        <module>shop-domain</module>
        <module>shop-data</module>
    </modules>
</project>
```

In Maven, you must distinguish between the currently selected POM, the base directory of the corresponding project, and the modules that an aggregator brings into the reactor. Having multiple `pom.xml` files in a repository does not mean they all belong to the same build; module relationships must be explicitly configured or selected.

Therefore, when saying "project root", be more specific whenever possible: the directory containing `settings.gradle`, the directory containing the aggregator POM, the directory of module `:app`, or the application's source directory. These reference points can differ in a large repository.

### 1.3. Current Working Directory

The **Current Working Directory (CWD)** is the directory that a process currently considers its active working location. This is a property of the process's state, not a fixed attribute of a repository or project.

When opening a terminal, the shell has a current directory. When the shell launches Java, Gradle, Maven, or a script, the child process typically inherits the current directory from its parent process, unless the launch command or configuration changes it. A relative path such as `./config/application.yml` is usually interpreted relative to the CWD of the process opening the file.

Check the CWD in a shell:

```bash
pwd
```

In PowerShell:

```powershell
Get-Location
```

In Java, you can observe the JVM's working directory:

```java
public class WorkingDirectoryExample {
    public static void main(String[] args) {
        System.out.println(System.getProperty("user.dir"));
    }
}
```

`user.dir` typically reflects the working directory the JVM received at startup. It is not necessarily the location containing `.java` files, `.class` files, JAR files, or build configuration files.

For example, the same program might be run from two locations:

```text
/work/shop-system
    └── config/application.yml

/work
```

If the CWD is `/work/shop-system`, the relative path `config/application.yml` points to `/work/shop-system/config/application.yml`. If the CWD is `/work`, the exact same path string points to `/work/config/application.yml`. The program does not automatically know whether the author intended to read a file next to the JAR or next to the source; that must be defined in the application or in how it is launched.

## 2. Relationships Among the Three Reference Points in the Same Workspace

A real-world structure might place the build deep inside a repository:

```text
workspace/                              # repository root
├── .git/
├── README.md
├── java-learning/                      # Gradle build root
│   ├── settings.gradle
│   ├── gradlew
│   ├── build.gradle
│   └── module/
│       └── sample-app/
│           └── build.gradle            # Gradle subproject :sample-app
└── tools/
    └── local-check.ps1
```

Suppose the terminal is currently in `workspace/tools/`. Then:

| Concept | Location | Tool / Meaning |
|---|---|---|
| Repository root | `workspace/` | Git manages the working tree |
| Gradle build root | `workspace/java-learning/` | Gradle looks for settings and root build configuration |
| Subproject directory | `workspace/java-learning/module/sample-app/` | Directory of project `:sample-app` |
| Current working directory | `workspace/tools/` | Default base for relative paths in the current shell and process |

There is nothing wrong with these four reference points being different. Problems only arise when a command or configuration file is written with an incorrect assumption about the reference point.

A repository can contain multiple independent builds:

```text
workspace/                         # one Git repository
├── .git/
├── backend/
│   ├── settings.gradle            # Gradle build A
│   └── gradlew
├── admin-tool/
│   ├── settings.gradle            # Gradle build B
│   └── gradlew
└── documentation-site/
    └── package.json               # a frontend project
```

In this case, Git has one repository root, but there are multiple project/build roots. You cannot infer which build to run solely from the repository root location; you must select the right build directory or specify it explicitly to the tool.

## 3. Absolute Paths and Relative Paths

The three concepts above often cause confusion when combined with paths. A path can be absolute or relative.

### 3.1. Absolute Paths

An absolute path describes a location starting from the root of the file system or a volume/drive. For example:

```text
/work/company-workspace/java-learning/settings.gradle
```

On Windows:

```text
D:\work\company-workspace\java-learning\settings.gradle
```

An absolute path does not depend on the shell's CWD. However, it depends on the operating system, drive letter, mount point, and machine directory layout. An absolute path on a developer's machine may not exist in CI or on a teammate's machine.

### 3.2. Relative Paths

A relative path describes a location calculated from a base directory. In a shell, the base directory is typically the CWD.

Two basic symbols:

- `.` represents the current directory.
- `..` represents the parent directory.

For example, if the CWD is `/work/company-workspace/tools/`:

```bash
cd ..
cd ../java-learning
ls ./module
```

The `cd ..` command moves the shell up to the parent directory. `cd ../java-learning` switches to the `java-learning` directory next to `tools`. `ls ./module` lists `module` inside the current CWD.

PowerShell uses similar concepts:

```powershell
Set-Location ..
Set-Location ..\java-learning
Get-ChildItem .\module
```

One point to remember: the meaning of a relative path depends on the API or tool processing it. For a shell, relative paths are usually resolved from the CWD. However, Gradle's `Project.file(...)` usually resolves relative paths against the corresponding project's directory; Maven also has many expressions and configurations resolved against `project.basedir`/the POM base directory. Therefore, do not assume every path string in every configuration file is resolved from the CWD.

### 3.3. Normalizing and Inspecting Paths

When debugging, convert a relative path into an absolute path to see where the program is actually looking. In Java NIO:

```java
import java.nio.file.Path;

public class PathExample {
    public static void main(String[] args) {
        Path relative = Path.of("config", "application.yml");
        Path absolute = relative.toAbsolutePath().normalize();

        System.out.println("Relative: " + relative);
        System.out.println("Absolute: " + absolute);
        System.out.println("Exists: " + java.nio.file.Files.exists(absolute));
    }
}
```

`toAbsolutePath()` prepends the current CWD to create an absolute path. `normalize()` removes redundant components such as `.` or `folder/..` pairs at the syntactic level. It does not guarantee that the file exists, nor does it necessarily resolve symbolic links to their real physical path. To check for a file, use `Files.exists(...)` or appropriate verification APIs.

On Windows, the path separator is usually `\`; on Linux/macOS, it is usually `/`. Java's `Path.of(...)` and `Paths.get(...)` help handle paths according to the running operating system. Avoid concatenating path strings by manually inserting `/` or `\` when you can use the `Path.resolve(...)` API.

## 4. How Build Tools Determine the Project Root

The shell, Git, Gradle, and Maven have different goals, so the ways they choose their root directory also differ. You should not treat the output of one tool as sole proof of another tool's reference point.

### 4.1. Gradle: Settings, Root Project, and Project Directory

Gradle uses a settings file (`settings.gradle` or `settings.gradle.kts`) to define the structure of a multi-project build. In typical configurations, the directory containing the settings file is used as the build's root directory. From there, Gradle knows the root project and the subprojects.

Example:

```groovy
// settings.gradle
rootProject.name = 'shop-system'
include 'app', 'domain'
```

With the structure:

```text
shop-system/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
└── domain/
    └── build.gradle
```

Gradle can display the project structure with:

```bash
./gradlew projects
```

To explicitly select a build directory from any CWD, use `-p` or `--project-dir`:

```bash
gradle -p /work/company-workspace/java-learning projects
```

If using the Wrapper, you can invoke the Wrapper file using an appropriate path and pass the project directory:

```bash
../gradlew -p .. projects
```

The example above assumes the CWD is an immediate subdirectory inside the Gradle build root and the Wrapper is in the parent directory. `-p ..` specifies the parent directory as the Gradle build root; the path to `../gradlew` is how the shell locates the Wrapper script. These two paths serve two different purposes.

Values in Gradle can be printed from a build script for inspection:

```groovy
tasks.register('showProjectLocations') {
    doLast {
        println "rootProject.name = ${rootProject.name}"
        println "rootDir          = ${rootDir}"
        println "project.name     = ${project.name}"
        println "projectDir       = ${projectDir}"
    }
}
```

When running the task on the root project, `rootDir` is the build root directory and `projectDir` is the current project directory. If the task is registered in a subproject, `projectDir` will be that subproject's directory; `rootDir` still points to the shared build root.

The Gradle Wrapper and the Gradle build root are also two different things. The Wrapper is the script and Gradle distribution configuration, usually located in the repository/build root. The shell needs to find that script to launch it. Once launched, Gradle determines which build to process based on the selected directory, settings, and options like `-p`. You can invoke a Wrapper using an absolute path when the CWD is elsewhere.

### 4.2. Maven: Selected POM and Project Base Directory

Maven usually looks for `pom.xml` in the CWD if the user does not specify another file. Thus, running:

```bash
mvn package
```

in a given directory causes Maven to look for a POM in that directory by default. If the current directory does not contain `pom.xml`, the command may fail with a message stating that no POM was found.

You can specify a POM with `-f` or `--file`:

```bash
mvn -f /work/company-workspace/shop-system/pom.xml package
```

Or from a subdirectory:

```bash
mvn -f ../pom.xml package
```

In this case, Maven uses the specified POM as the entry project. In a multi-module build, an aggregator POM can bring child modules into the reactor according to the `<modules>` section. If you invoke only a child module's POM, the build scope may differ from invoking the aggregator POM.

Maven provides the `${project.basedir}` property to reference the current project's directory. In an aggregator POM, it corresponds to the directory containing the aggregator POM; in a module POM, it corresponds to that module's directory. When writing Maven configuration, using Maven-semantic properties is usually more reliable than assuming the process CWD always matches the directory containing the POM.

### 4.3. Build Root Is Not Inferred Solely from Repository Root

A Git repository can contain multiple `settings.gradle` files, multiple `pom.xml` files, or multiple build tools. The fact that Git finds `.git` in a parent directory does not mean Gradle/Maven must select a build in that exact directory.

Example:

```text
monorepo/
├── .git/
├── service-a/
│   ├── settings.gradle
│   └── gradlew
├── service-b/
│   ├── pom.xml
│   └── mvnw
└── shared-docs/
```

Here, the Git root is `monorepo/`; the Gradle build root is `service-a/`; the selected Maven project root is `service-b/`. This is a valid and common structure in repositories containing multiple components.

## 5. How Does CWD Affect Commands, Scripts, and Applications?

### 5.1. The Shell Resolves Paths Before Running the Program

When you type:

```bash
./gradlew build
```

the shell looks for the `gradlew` file relative to the current CWD, then launches the script. If the script does not exist at that location, the shell reports an error before Gradle has a chance to process the build.

Similarly, the command:

```bash
./scripts/build.sh
```

requires the path `scripts/build.sh` to exist relative to the CWD. The path to the script and the CWD after the script starts are two separate concepts. The script itself can `cd` to another directory, or spawn a child process with a separately configured working directory.

To invoke the script using an absolute path:

```bash
/work/company-workspace/java-learning/gradlew -p /work/company-workspace/java-learning build
```

Invoking the Wrapper by an absolute path helps the shell find the right file; the `-p` option helps Gradle select the right build root. When needing to operate from a script that may be run from anywhere, you can determine the directory of the script itself and pass that path rather than assuming the CWD.

### 5.2. Java Applications Reading Files Relative to Working Directory

Example:

```java
String configPath = "config/application.yml";
Path path = Path.of(configPath);
System.out.println(path.toAbsolutePath());
```

If the program reads a file using a relative path, the file is resolved according to the API's rules and the process's working directory. When run from an IDE, the working directory is usually stored in the Run Configuration. When run via `java -jar`, the working directory is usually the directory the terminal is in when the command is invoked, unless the launch setup specifies otherwise.

Example:

```bash
cd /opt/shop
java -jar shop-service.jar
```

If the application reads `./config/application.yml`, it will look under `/opt/shop/config/application.yml`. If you invoke the JAR using an absolute path while the CWD is `/tmp`, the relative file will be looked up under `/tmp/config/application.yml`, not automatically shifted to the directory containing the JAR.

In a Spring Boot application, configuration location is also affected by Spring Boot's configuration loading mechanism, command-line arguments, environment variables, and configuration properties. Therefore, when a configuration file is not found, check the working directory, the declared configuration path, and how Spring Boot is launched.

### 5.3. IDEs Can Set Their Own CWD

IDEs typically store a Run Configuration for each application or task. A configuration can specify:

- Main class or module classpath.
- JDK used to run.
- Program arguments and VM options.
- Environment variables.
- Working directory.

Therefore, clicking Run in an IDE does not guarantee the same CWD as the terminal. Both runs might use the same class and the same JDK yet read different configuration files because their working directories differ.

When an application runs in the IDE but fails when run from the terminal, print `System.getProperty("user.dir")` in both runs to compare. Then inspect the relative path the application is opening. If that path represents data needed during deployment, design an explicit configuration mechanism rather than relying on an accidental terminal location.

### 5.4. CI/CD Also Has a Working Directory

A CI runner typically checks out the repository into a system-managed directory. A job may run at the repository root by default, or set `working-directory` for a step. If the build resides in a subdirectory, the pipeline must change into the right directory or pass options to select the build root.

Example of the configuration concept in a workflow:

```yaml
steps:
  - name: Build backend
    working-directory: java-learning
    run: ./gradlew build
```

In this step, the shell runs inside `java-learning/`. Git still manages the repository root at the outer checkout directory. Setting `working-directory` only changes the CWD for that step; it does not move the repository root or alter Gradle's configuration contents.

With a PowerShell script, you can explicitly change directories before running:

```powershell
Push-Location 'D:\work\company-workspace\java-learning'
try {
    .\gradlew.bat build
}
finally {
    Pop-Location
}
```

`Push-Location` saves the previous location and switches to the build directory; `Pop-Location` restores the old location even if the block exits due to an error. This is useful when a script needs to run multiple tools in different directories.

## 6. How to Identify the Right Directories When Starting Work

Instead of guessing from folder names, identify each reference point using the tool that owns it.

### Step 1: Identify the Terminal's CWD

Linux/macOS:

```bash
pwd
```

PowerShell:

```powershell
Get-Location
```

This is where the shell's relative paths will start from.

### Step 2: Identify the Git Repository Root

```bash
git rev-parse --show-toplevel
```

If the command fails, the terminal may not be inside a Git working tree, the repository may not have been cloned/initialized yet, or you may be in a different location. Do not assume the current directory is the project root just because it contains source code.

### Step 3: Locate Build Descriptors/Settings

From the project structure, look for files such as:

```text
settings.gradle
settings.gradle.kts
build.gradle
build.gradle.kts
pom.xml
gradlew
mvnw
```

A repository may contain multiple files with the same name in subdirectories. Identify which file belongs to the build you want to run, and read the relevant module/settings relationships if needed.

### Step 4: Select the Build Root Explicitly

Gradle:

```bash
./gradlew -p /path/to/java-learning projects
./gradlew -p /path/to/java-learning :app:build
```

Maven:

```bash
mvn -f /path/to/shop-system/pom.xml validate
mvn -f /path/to/shop-system/pom.xml package
```

`projects` is a useful Gradle task for viewing the projects in a build. Maven has no equivalent default `projects` goal; the Maven example above uses the `validate` phase to illustrate specifying a POM. If you need to view Maven's reactor/modules, you can inspect Maven's logs or use a plugin suitable for the project environment.

### Step 5: Check the Process's Working Directory

If an error involves a file not found, print the CWD or the absolute path before reading the file. In Java, check `user.dir`; in a shell, use `pwd`/`Get-Location`; in an IDE, check the Working directory field in the Run Configuration.

## 7. Common Misunderstandings and How to Handle Them

| Symptom | Possible Misunderstanding | How to Check or Fix |
|---|---|---|
| `git status` works, but `./gradlew` is not found | Currently at the repository root while the Wrapper is in a subdirectory build | Change into the directory containing the Wrapper or invoke the Wrapper via an appropriate relative/absolute path |
| Gradle reports build/settings not found | CWD or `-p` points to the wrong build root | Locate the directory containing settings and pass `-p` |
| Maven reports no POM | CWD does not contain the selected `pom.xml` | Change directories or use `mvn -f path/to/pom.xml ...` |
| Application cannot read a configuration file | Relative path is resolved from a different CWD than expected | Print `user.dir`, normalize the path, and check Run Configuration |
| Runs in IDE but fails in CI | IDE and CI use different CWD, environment variables, or JDK | Compare working directory, JDK, arguments, and files present in the checkout |
| Script works when called from one directory but fails elsewhere | Script assumes CWD is always the directory containing the script | Determine the script's directory or pass input paths explicitly |
| Git root and Gradle root are different | Repository contains the build in a subdirectory or has multiple builds | Treat them as two independent reference points and use the right one for each command |

A common mistake is writing a script like this:

```bash
#!/usr/bin/env bash
./gradlew build
```

This script assumes the CWD when the script is invoked is the directory containing `gradlew`. If a user invokes the script from somewhere else, `./gradlew` may not exist. A more reliable approach is to determine the script's directory and use it to locate the Wrapper. In Bash:

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
"${SCRIPT_DIR}/gradlew" -p "${SCRIPT_DIR}" build
```

This example assumes the script is placed alongside `gradlew` and the build's settings. If the script resides in `scripts/` while the build root is in the parent directory, adjust `SCRIPT_DIR/..` according to the actual structure. The main idea is to use the script's location as a deliberate reference point rather than implicitly relying on the CWD.

## 8. Notes on Repository and Build Structure

### 8.1. Monorepos and Multiple Independent Builds

A monorepo is a single repository containing multiple components that can be developed or built independently. Therefore, the repository root is usually the shared reference point for source control, shared scripts, CI path filters, and documentation; each application/module may have its own project root or build root.

When writing CI, identify which component the pipeline needs to build. One step might run `git diff` from the repository root while running Gradle in `backend/`. These are two valid operations with two different working directories or two different ways of specifying paths.

### 8.2. Multi-Project Builds and Subprojects

In a Gradle multi-project build, the root project coordinates the subprojects. Each subproject can have its own `projectDir` and its own build script. Do not confuse a project subdirectory with an independent Gradle build: a directory containing `build.gradle` is not automatically an independent build if the parent build's settings already include it as a subproject.

Similarly, a Maven aggregator can coordinate child modules. A child module has its own POM, but when invoked from the aggregator, it participates in the parent build's Maven reactor. Invoking the child POM directly can produce a different scope and execution order.

### 8.3. Source Directories Are Not the Project Root

In Java, `src/main/java` is typically the source directory/source root by build convention. This is where packages and source code are placed, not the repository root or build root. `src/test/java` is the source root for tests. Gradle's `build/` directory or Maven's `target/` directory is the output directory generated by the build, and is also not the build root.

Distinguishing these reference points helps avoid placing configuration files in the wrong place or using incorrect relative paths. For example, `src/main/resources/application.yml` is a resource belonging to a source set; `build/resources/main/application.yml` is the processed/copied version in the output; where the application reads the file at runtime also depends on the classpath and runtime configuration.

### 8.4. `.git` May Not Be a Regular Directory

In a Git worktree or submodule, `.git` may be a file pointing to metadata in another location rather than a directory containing all Git data. Therefore, do not identify the repository root merely by looking for a directory named `.git` at the current level. Use `git rev-parse --show-toplevel` to ask Git.

In addition, a subdirectory can be a nested repository or a submodule with its own metadata. In that case, the subdirectory's Git root may differ from the outer workspace's Git root. Running the Git command at the appropriate location tells you which repository is being recognized.

## 9. Practical Example: Running the Right Build from Multiple Locations

Suppose the workspace has the following structure:

```text
workspace/
├── .git/
├── backend/
│   ├── settings.gradle
│   ├── gradlew
│   ├── build.gradle
│   └── app/
│       └── build.gradle
└── scripts/
    └── inspect.ps1
```

### Case A: Terminal Is at the Repository Root

PowerShell:

```powershell
Get-Location
git rev-parse --show-toplevel
Set-Location .\backend
.\gradlew.bat projects
```

After `Set-Location`, the CWD is `workspace/backend/`, which is the Gradle build root. Git still identifies the repository root as `workspace/`.

### Case B: Terminal Is in the `scripts` Directory

```powershell
Get-Location
git rev-parse --show-toplevel
..\backend\gradlew.bat -p ..\backend projects
```

Here the shell uses the path `..\backend\gradlew.bat` to locate the Wrapper. Gradle receives `..\backend` as the build root via `-p`. The CWD remains `workspace/scripts/` throughout the command, unless the script or process changes the working directory.

### Case C: Building a Specific Subproject

From `workspace/backend/`:

```powershell
.\gradlew.bat :app:build
```

`:app` is a project path within the Gradle build, not a shell relative path. Gradle locates the `:app` project according to the settings configuration. The project path and the physical directory may share a naming structure, but they are two different kinds of identifiers.

### Case D: Application Needs to Read a Relative File

If the application has the file `backend/app/config/local.yml` and reads the path `config/local.yml`, running from `workspace/backend/app/` may find the right file. However, running the same JAR from `workspace/` changes the CWD and may fail to find that file. Decide explicitly whether this file is external deployment configuration, a classpath resource, or data located next to a deployment directory, and choose the appropriate loading mechanism.

## 10. Practical Rules to Avoid Confusion

- When you need to know which repository Git is managing, use `git rev-parse --show-toplevel`.
- When you need to know where the shell is currently located, use `pwd` or `Get-Location`.
- When you need to know the Gradle build root, inspect `settings.gradle` and use `-p/--project-dir` if you want to specify it explicitly.
- When you need to select a Maven project, identify the POM and use `-f/--file` when the CWD is not the directory containing the POM to run.
- When you need to know where a Java application is resolving relative paths from, print `System.getProperty("user.dir")` and the absolute path after resolution.
- When configuring an IDE or CI, check the dedicated working directory of each Run Configuration/job step.
- When writing scripts, explicitly define whether paths are resolved from the CWD, from the script's location, or from an input argument; do not mix these reference points.
- When a repository contains multiple projects, always explicitly specify the build/module to operate on instead of assuming the repository root is the build root.

The repository root answers the question "Which code repository is Git managing?". The project/build root answers "Which project or build is the build tool processing?". The current working directory answers "Where is the current process standing to resolve relative paths?". Because these are three different questions, they can have three different answers. Identifying the right reference point before running a command or opening a file makes your build workflow, scripts, IDE, and CI behave consistently.
