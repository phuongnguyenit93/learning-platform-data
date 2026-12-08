# Building a DefaultTask Class and @TaskAction Behavior in Gradle

## Lesson Objectives

When Gradle does not provide a built-in task that fits your needs, you can define **a custom task type** by creating a class extending **DefaultTask**, declaring inputs/outputs, and writing a method annotated with **@TaskAction** so Gradle knows what work to perform. This is the foundation for writing tasks that generate code, create reports, transform resources, run quality checks, or package project-specific outputs.

After this lesson, you will be able to:

1. Distinguish **task instance**, **task type**, and **task action**; know when to use **doLast** and when to create a class extending **DefaultTask**.
2. Write a **DefaultTask** class in Groovy DSL or Java 17+, placing **@TaskAction** in the right position.
3. Declare inputs/outputs using **Property<T>**, **RegularFileProperty**, **@Input**, **@InputFile**, **@OutputFile**, and appropriate annotations.
4. Register tasks via **tasks.register(...)**, configure values using Provider/Property, and run tasks via the Gradle Wrapper.
5. Verify output files, observe **UP-TO-DATE**, and identify the conditions under which a task can use the build cache.
6. Move shared task code into **buildSrc** or build logic/convention plugins instead of duplicating it across scripts.
7. Troubleshoot common errors related to annotations, getters, **@TaskAction** signatures, execution order, and the configuration cache.

This lesson uses Gradle **Groovy DSL** as the primary hands-on path and includes Java **17+** class examples. When a project uses **Kotlin DSL**, the API structure is similar, though task registration syntax differs; the final section provides a comparison.

## 1. Understanding three concepts before writing code

### 1.1. Task type, task instance, task action

| Concept | Meaning | Example |
| --- | --- | --- |
| **Task type** | Class describing the structure and shared behavior of a task | **DefaultTask**, **Copy**, **Test**, **WriteGreetingTask** |
| **Task instance** | A specific task with a name and configuration in a project | **:writeGreeting**, **:generateReport** |
| **Task action** | Unit of work running in the **execution phase** when the task executes | Method with **@TaskAction** or **doLast { ... }** closure |
| **Task input/output** | Data and artifacts used by Gradle to check changes, order dependencies, and optimize builds | **@Input Property<String>**, **@OutputFile RegularFileProperty** |

**DefaultTask** is Gradle's standard base class. A **DefaultTask** instance does no meaningful work on its own unless you add an action. You can attach an action with **doLast** or define a custom **task type** containing a method annotated with **@TaskAction**.

Simple example, without needing a new class:

~~~groovy
// build.gradle
tasks.register('hello') {
    doLast {
        println 'Hello from doLast'
    }
}
~~~

That is a task of type **DefaultTask** with an action attached from the build script. It makes sense for short operations or demonstrations, but if you need multiple inputs/outputs, validation, and reuse across modules, you should create a dedicated class.

### 1.2. Flow from configuration to execution

~~~text
Gradle initialization
        ↓
Gradle configuration
  • reads build scripts
  • registers tasks and configures Property/Provider
  • determines task types, inputs/outputs, task relationships
        ↓
Gradle execution (selected tasks only)
  • checks skip / UP-TO-DATE / cache conditions
  • runs @TaskAction or added actions if needed
  • records input/output state
~~~

**Note:** the body of a **@TaskAction** method does not run merely because Gradle is reading the build script. It runs when the corresponding task is actually executed and not skipped. A task may be concluded by Gradle as **UP-TO-DATE**, **FROM-CACHE**, **SKIPPED**, or **NO-SOURCE**, depending on conditions.

## 2. First example: a DefaultTask class in build.gradle

Create a practice project with a valid Gradle Wrapper. **`settings.gradle`** file:

~~~groovy
rootProject.name = 'custom-task-lab'
~~~

**`build.gradle`** file:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class SayHelloTask extends DefaultTask {

    @Input
    abstract Property<String> getRecipient()

    @TaskAction
    void sayHello() {
        println "Hello, ${recipient.get()}!"
    }
}

tasks.register('sayHello', SayHelloTask) {
    recipient.convention('Gradle')
}
~~~

On Linux/macOS:

~~~bash
./gradlew sayHello
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat sayHello
~~~

**Line printed by the action** under the default configuration:

~~~text
Hello, Gradle!
~~~

Gradle also prints task and build status information, so the line above is just the stdout produced by our code.

Explanation:

1. **abstract class SayHelloTask extends DefaultTask** creates a new **task type**. **SayHelloTask** is the class name; **sayHello** at the bottom of the script is the registered task name.
2. **@Input** marks the **recipient** property as a value input. Gradle can track changes to this input.
3. **abstract Property<String> getRecipient()** is a getter for which Gradle provides an implementation in managed-property task types. Therefore, you do not need to write a field and setter yourself.
4. **@TaskAction** marks **void sayHello()** as an action of the task. The method name does not have to be **execute**, **run**, or **action**.
5. **recipient.get()** retrieves the value when the action runs; avoid retrieving it early at the top level of the build script.
6. **tasks.register('sayHello', SayHelloTask)** registers the task lazily and returns a **TaskProvider<SayHelloTask>**.
7. **recipient.convention('Gradle')** sets a **default value**; a value set later by whoever configures the task can override the convention.

### 2.1. When wanting to change the greeting content

Update the registration block to:

~~~groovy
tasks.register('sayHello', SayHelloTask) {
    recipient.set('Lan')
}
~~~

The line printed by the action upon execution will be:

~~~text
Hello, Lan!
~~~

**set(...)** sets a specific value, while **convention(...)** sets a default value. For this exercise, use one or the other depending on intent; you do not need to declare a task constructor yourself.

### 2.2. Why a console-printing example is not enough for production tasks

A task that only prints to the console has no output artifact for Gradle to check whether it needs to rerun. The **@Input** annotation is useful for the task model, but **UP-TO-DATE** requires other conditions, especially tracked outputs or mechanisms appropriately supported by Gradle. Do not treat a console-printing example as a cacheable task just because it has **@Input**.

When a task actually generates files or directories, you need to declare outputs and write files to locations managed by Gradle. The next section builds such a task in Java.

## 3. @TaskAction: contract and lifecycle of an action

**@TaskAction** is a Gradle annotation in the **org.gradle.api.tasks** package. It marks the instance method that Gradle will call when executing the task.

Shortened Java example illustrating syntax:

~~~java
import org.gradle.api.DefaultTask;
import org.gradle.api.tasks.TaskAction;

public abstract class SimpleTask extends DefaultTask {
    @TaskAction
    public void runTask() {
        getLogger().lifecycle("Executing SimpleTask");
    }
}
~~~

This is a **task type definition**; to run it, you also need the **Gradle API classpath**, a source location, and a task registration statement. A complete example with all files is in section 4.

Several rules:

- A normal action method has a **void return type** and **no parameters**; if implementing a task with **incremental inputs**, it may accept an **InputChanges** parameter per the Gradle API. Do not pass arbitrary String, Project, Task, or File parameters to a **@TaskAction** method.
- **@TaskAction** annotates a **method**, not a class, field, input getter, or **tasks.register(...)** call.
- The method defines the behavior of the **task type**; each task instance of the same type executes that behavior using **that instance's** inputs/outputs.
- If the action throws an unhandled exception, the task fails and Gradle reports an error. Do not mask failures by swallowing exceptions and claiming success.
- Additional actions can be added via **doFirst/doLast**, but when a task type already has **@TaskAction**, keep core logic inside the type and only add hooks with a clear purpose; avoid creating unpredictable execution sequences with scattered actions.
- **@TaskAction** does not mean it is called during the configuration phase. The distinction between configuration and execution is key when placing I/O statements.

### 3.1. Differences from constructors and task configuration

These have distinct responsibilities:

| Code location | Should do | Avoid |
| --- | --- | --- |
| Constructor/injected properties | Set conventions independent of external state, initialize task model | Reading runtime files, running processes, or writing outputs |
| **tasks.register { ... }** | Wire Providers, set inputs/outputs, group/description | Forcing early retrieval of another task's results with get() |
| **@TaskAction** | Perform work: read declared inputs, produce declared outputs | Relying on mutable Project state, writing undeclared files |
| **doLast** | Simple actions or justified supplementary hooks | Duplicating entire business logic of a shared task type |

A self-check rule: **if you are configuring the destination filename**, use **outputFile.set(...)** during registration; **if you are actually writing bytes to the file**, that belongs in **@TaskAction**.

## 4. Complete Java 17+ example: generating a greeting file

Goal: implement a **WriteGreetingTask** class with **@Input** for the recipient's name and **@OutputFile** for the result file. When run, the task creates **build/greetings/hello.txt** with the exact content **Hello, Lan!** followed by a newline character.

### 4.1. File structure

~~~text
custom-task-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── buildSrc/
    ├── build.gradle
    └── src/main/java/org/example/build/WriteGreetingTask.java
~~~

The **gradlew**, **gradlew.bat**, and **gradle/wrapper/** files belong to a **valid Gradle Wrapper** for the project. You can generate them from an initialized Gradle project or use the wrapper command following your team's workflow; do not hand-craft a Wrapper JAR.

The **buildSrc** directory is automatically recognized by Gradle as separate build logic. Java sources there are compiled before the main build script needs to use the **WriteGreetingTask** class.

### 4.2. settings.gradle

~~~groovy
rootProject.name = 'custom-task-lab'
~~~

### 4.3. buildSrc/build.gradle

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation gradleApi()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

- The **java** plugin compiles Java classes in buildSrc.
- **gradleApi()** puts Gradle APIs on the build logic compile classpath; sources can import **DefaultTask**, **Property**, **TaskAction**.
- The toolchain requires Java 17 to compile classes in the example. Gradle itself needs a compatible JDK to run, and Java 17 must be supplied for the toolchain (installed or configured via a provisioning mechanism).
- If the project already uses convention plugins/build logic with another organization, apply the equivalent in that build; there is no need to create a second buildSrc.

### 4.4. WriteGreetingTask.java

Create at the exact path **buildSrc/src/main/java/org/example/build/WriteGreetingTask.java**:

~~~java
package org.example.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.TaskAction;

public abstract class WriteGreetingTask extends DefaultTask {

    @Input
    public abstract Property<String> getNameToGreet();

    @OutputFile
    public abstract RegularFileProperty getDestinationFile();

    @TaskAction
    public void writeGreeting() throws IOException {
        String name = getNameToGreet().get();
        Path destination = getDestinationFile()
                .get()
                .getAsFile()
                .toPath();

        Path parent = destination.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        String text = "Hello, " + name + "!\n";
        Files.writeString(
                destination,
                text,
                StandardCharsets.UTF_8
        );
    }
}
~~~

Explanation of key points:

1. **package org.example.build** must match the directory path under **src/main/java**.
2. **extends DefaultTask** makes the class a task type; **abstract** allows Gradle to generate implementations for the abstract managed-property getters.
3. **@Input** sits on **getNameToGreet()**, of type **Property<String>**. Gradle tracks the configured string value.
4. **@OutputFile** sits on **getDestinationFile()**, of type **RegularFileProperty**. Gradle tracks the output file the task declares it will create.
5. **@TaskAction** sits on **writeGreeting()**. The method takes no parameters, returns **void**, and declares **throws IOException** so I/O errors are reported properly.
6. **getNameToGreet().get()** and **getDestinationFile().get()** reside in the execution action, avoiding forced input/output retrieval in the configuration phase.
7. **Files.createDirectories(parent)** ensures the destination directory exists.
8. **Files.writeString(...)** is a Java API (available since Java 11, compatible with Java 17); uses explicit UTF-8.
9. The result string uses a fixed **\n** so output is deterministic and independent of operating system; the file ends with one LF.
10. The action only performs declared work; it does not read **project.file(...)**, use untracked **System.getenv(...)**, or write an unannotated side file.

This is a valid Java class when compiled **in a buildSrc environment with the Gradle API**. Running **javac WriteGreetingTask.java** standalone outside without supplying the Gradle API on the classpath will fail to compile — that is different from a class syntax error.

### 4.5. Root build.gradle and task registration

~~~groovy
import org.example.build.WriteGreetingTask

tasks.register('writeGreeting', WriteGreetingTask) {
    group = 'documentation'
    description = 'Generate a greeting into build/greetings/hello.txt'

    nameToGreet.set(
        providers.gradleProperty('who').orElse('Lan')
    )
    destinationFile.set(
        layout.buildDirectory.file('greetings/hello.txt')
    )
}
~~~

Analysis:

- **tasks.register('writeGreeting', WriteGreetingTask)** registers an instance named **writeGreeting**, of custom task type **WriteGreetingTask**.
- **group/description** assist display in **./gradlew tasks**; they are not task inputs.
- **nameToGreet.set(provider)** passes a **Provider<String>** to the Property without calling **get()** during configuration.
- **providers.gradleProperty('who')** reads an optional property from **-Pwho=...**; **orElse('Lan')** supplies a default.
- **layout.buildDirectory.file('greetings/hello.txt')** is a Provider for a file path inside the build directory, usually **build/greetings/hello.txt**.
- **destinationFile.set(...)** wires the output location to the **RegularFileProperty**.
- Registration does not execute the task automatically; Gradle only runs the task when selected directly or required by the dependency graph.

### 4.6. Running and verifying output

Linux/macOS:

~~~bash
./gradlew writeGreeting
cat build/greetings/hello.txt
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat writeGreeting
Get-Content .\build\greetings\hello.txt
~~~

**Displayed content of the file** (not the full Gradle console log):

~~~text
Hello, Lan!
~~~

The actual file ends with an **LF**, matching the string **"Hello, Lan!\n"** in Java.

Try changing the input:

~~~bash
./gradlew writeGreeting -Pwho=Mai
cat build/greetings/hello.txt
~~~

Windows:

~~~powershell
.\gradlew.bat writeGreeting -Pwho=Mai
Get-Content .\build\greetings\hello.txt
~~~

Resulting file content:

~~~text
Hello, Mai!
~~~

Gradle detects that the **nameToGreet** input changed from **Lan** to **Mai** and can run the task to update the output. When run again with identical inputs, implementation, and outputs unchanged, Gradle has the basis to report the task as **UP-TO-DATE**. Exact status depends on build conditions; do not assume every second run always yields identical logs or cache behavior.

## 5. Writing a task type in Groovy instead of Java

If you only have a simple build, you can define the task type directly in **build.gradle** as a Groovy class:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class EchoTask extends DefaultTask {

    @Input
    abstract Property<String> getMessage()

    @TaskAction
    void echo() {
        println "Message: ${message.get()}"
    }
}

tasks.register('echoMessage', EchoTask) {
    message.set('Hello from Groovy task')
}
~~~

Run:

~~~bash
./gradlew echoMessage
~~~

Line printed by action:

~~~text
Message: Hello from Groovy task
~~~

This is **another standalone example**; do not add it to the Java project in section 4. Both approaches create a class extending DefaultTask and use **@TaskAction**. With Java classes having explicit packages, reusable build logic and tests are usually easier to organize as a project grows; for short lessons, Groovy classes in the script make syntax easy to observe.

Note that **Groovy script classes** and **Java classes** differ in syntax: Groovy omits semicolons, allows string interpolation, and getters can be written **abstract Property<String> getMessage()**. Java requires **public**, **;**, imports, and full method syntax.

## 6. Registering one task type multiple times

One **task type** can create multiple instances with different inputs/outputs. Following the Java example in section 4, add to **build.gradle**:

~~~groovy
tasks.register('writeGreetingForTeam', WriteGreetingTask) {
    group = 'documentation'

    nameToGreet.set('Team')
    destinationFile.set(
        layout.buildDirectory.file('greetings/team.txt')
    )
}
~~~

From root:

~~~bash
./gradlew writeGreeting writeGreetingForTeam
~~~

With two tasks:

| Task instance | Input **nameToGreet** | Output |
| --- | --- | --- |
| **writeGreeting** | **Lan** by default or value of **-Pwho** | **build/greetings/hello.txt** |
| **writeGreetingForTeam** | **Team** | **build/greetings/team.txt** |

The team file contains:

~~~text
Hello, Team!
~~~

**Same class**, yet each task instance has its own input/output. Do not register two tasks writing to **the exact same output file**, unless your model truly handles that sharing. Two tasks overwriting each other's output easily leads to validation errors, unclear ordering, or unreliable UP-TO-DATE status.

## 7. Input/output annotations: what does Gradle need to know?

If a task writes files, Gradle needs to know what data affects the result and where outputs are generated. Annotations sit on **getters/properties** of the task type, not on the **@TaskAction** method except for TaskAction itself.

| Annotation | Applies to | Example meaning |
| --- | --- | --- |
| **@Input** | Simple input values like String/Number/Boolean/enum, typically wrapped in Property | Recipient name, target version, build mode |
| **@InputFile** | A single existing input file | Template file |
| **@InputFiles** | Collection of input files | List of sources/assets |
| **@InputDirectory** | A single input directory | Directory containing templates |
| **@Classpath** | Files/directories belonging to a runtime classpath | Library artifacts requiring content tracking |
| **@CompileClasspath** | Classpath for Java compilation | Compile dependencies in Gradle-understood form |
| **@OutputFile** | A single file created by the task | **greetings/hello.txt** |
| **@OutputDirectory** | An output directory | Directory containing generated files |
| **@Optional** | Combined with a compatible input when it may be absent | Optional secondary template |
| **@Nested** | Complex object with annotated inputs inside | Nested generator configuration |
| **@Internal** | Property not participating in the input/output model | Auxiliary state derived from other properties |
| **@TaskAction** | Task's action method | **writeGreeting()** |

**Do not use @Input for every type regardless of semantics.** File inputs should use **@InputFile/@InputFiles** and consider **@PathSensitive(PathSensitivity.RELATIVE)** when build portability requires path normalization. For file-generating tasks, use **@OutputFile** or **@OutputDirectory** instead of just marking an output path string as **@Input**.

### 7.1. Why must annotations be placed on getters?

With Java managed properties:

~~~java
@Input
public abstract Property<String> getNameToGreet();

@OutputFile
public abstract RegularFileProperty getDestinationFile();
~~~

These are the getter signatures of the task type. Gradle queries these getters to identify task properties. Placing **@Input** on a **setter** or a Java field without an annotated getter can be ignored by Gradle or produce validation errors. Placing **@TaskAction** on a getter also does not turn it into a tracked input.

For a field used internally that should not be tracked, use **@Internal** appropriately if Gradle requires classifying that getter. Avoid using @Internal to hide real inputs, because when values change Gradle may skip rerunning the task.

### 7.2. What if an input value is missing?

If **getNameToGreet()** is a Property that has not been set and has no convention, **getNameToGreet().get()** inside the action will throw an error. For mandatory inputs, this is a sensible failure: the task is insufficiently configured.

If an input is optional, use **@Optional** appropriately and handle absence via **getOrElse(...)** or checking logic; do not just omit the annotation to avoid errors. For file inputs, **@InputFile** by default checks that the file exists and has the right type when the task runs; use **@Optional** when a missing file is a valid case.

## 8. Connecting one task's output to another task's input

An advantage of annotated task types is that Gradle can infer **task dependencies** when a downstream task's input takes the output Provider of an upstream task.

Suppose we add a **ReadGreetingTask** type, saved at **buildSrc/src/main/java/org/example/build/ReadGreetingTask.java**:

~~~java
package org.example.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.tasks.InputFile;
import org.gradle.api.tasks.TaskAction;

public abstract class ReadGreetingTask extends DefaultTask {

    @InputFile
    public abstract RegularFileProperty getSourceFile();

    @TaskAction
    public void printFile() throws IOException {
        String text = Files.readString(
                getSourceFile().get().getAsFile().toPath(),
                StandardCharsets.UTF_8
        );
        getLogger().lifecycle(text.trim());
    }
}
~~~

Add to **build.gradle** after registering **writeGreeting**:

~~~groovy
import org.example.build.ReadGreetingTask

def producer = tasks.named('writeGreeting', WriteGreetingTask)

tasks.register('showGeneratedGreeting', ReadGreetingTask) {
    sourceFile.set(
        producer.flatMap { task -> task.destinationFile }
    )
}
~~~

Command:

~~~bash
./gradlew showGeneratedGreeting
~~~

Message logged by **ReadGreetingTask**'s action at **lifecycle** level:

~~~text
Hello, Lan!
~~~

If Gradle task logging is included, you will also see both **:writeGreeting** and **:showGeneratedGreeting**. Things to note:

- **producer** is a TaskProvider, not forcing immediate task realization.
- **flatMap** extracts the **@OutputFile**-annotated **RegularFileProperty** from the producer.
- **sourceFile.set(...)** passes that Provider into the consumer's **@InputFile**.
- Gradle can infer the necessary dependency so the producer creates the file before the consumer reads it; there is no need to manually add **dependsOn('writeGreeting')** when the output/input relationship is fully modeled.
- The two tasks have **different types**, yet both extend DefaultTask and each has its own @TaskAction method.

**Condition:** the dependency relationship is inferred only when you genuinely pass the output Provider properly. If replaced by an independent path string:

~~~groovy
// Path-only form: does not automatically carry producer metadata.
sourceFile.set(layout.projectDirectory.file('build/greetings/hello.txt'))
~~~

Gradle cannot know from that filename alone which task must run first. In this case it can also get the root location wrong when the project configures a custom buildDirectory. Connect via **producer.flatMap { it.destinationFile }**.

### 8.1. Distinguishing dependsOn, mustRunAfter, and finalizedBy

- **dependsOn**: creates a dependency relationship; the depended-on task is added to the task graph when the main task is selected.
- **mustRunAfter**: ordering constraint **if both tasks are already in the graph**; does not pull the other task into the graph.
- **finalizedBy**: declares a finalizer task per Gradle semantics, e.g., cleanup after a task.
- Connecting a Provider from **@OutputFile** to **@InputFile** expresses both **data** and enables Gradle to infer task relationships reliably.

When a dependency stems from data, Provider wiring is the natural choice. Use explicit **dependsOn** for lifecycle relationships or work that cannot be described via inputs/outputs.

## 9. UP-TO-DATE, build cache, and incremental execution

### 9.1. How does up-to-date checking work?

If a task declares proper inputs/outputs and no other factor forces a rerun, Gradle can store fingerprints and compare them across runs.

- **First run:** output does not exist yet, task normally executes and creates the file.
- **Next run with unchanged inputs and intact output:** Gradle can report **UP-TO-DATE**, skipping @TaskAction.
- **Change -Pwho=Mai:** **nameToGreet** input changed, Gradle has reason to rerun the task.
- **Delete output file:** output is missing, Gradle may need to execute to regenerate it.

Observation commands:

~~~bash
./gradlew writeGreeting --info
./gradlew writeGreeting --info
./gradlew writeGreeting --rerun-tasks
~~~

**--rerun-tasks** instructs Gradle to re-execute tasks rather than reusing UP-TO-DATE status. It is useful for testing actions, not a fix for wrong input/output design.

**UP-TO-DATE does not mean the task is definitely cacheable.** Gradle can skip the action because the output is already current, but storing/restoring outputs via the **build cache** requires separate conditions. For custom tasks, you can opt in with **@CacheableTask** when the implementation is deterministic and satisfies caching rules.

### 9.2. @CacheableTask is not just a speed switch

Before marking cacheable, verify:

1. Inputs are completely declared, including options affecting the output file.
2. Outputs are accurately declared and no external files are written.
3. Action is deterministic with respect to declared inputs: same inputs → same meaningful outputs.
4. No timestamps, personal machine paths, or changing secrets are embedded into outputs unless properly modeled.
5. Shared mutable state and undeclared side effects are avoided.

If a task only prints to the console or calls uncontrolled external systems, **@CacheableTask** is usually inappropriate. For file-producing tasks, verify UP-TO-DATE first before deciding whether caching is needed.

### 9.3. Incremental execution is a different capability

A task with annotated inputs/outputs can be evaluated by Gradle as **up-to-date**; that **does not automatically make the code process only changed files individually**.

To process incremental file changes, Gradle provides **InputChanges** to the action method along with corresponding annotations such as **@Incremental** or **@SkipWhenEmpty** on appropriate input file collections. The task implementation must then handle added/modified/removed files as well as non-incremental runs. This is an advanced step after understanding task types, actions, and the input/output model.

## 10. Task configuration avoidance: lazy registration and query timing

Prefer:

~~~groovy
def greetingTask = tasks.register('writeGreeting', WriteGreetingTask) {
    nameToGreet.set(
        providers.gradleProperty('who').orElse('Lan')
    )
    destinationFile.set(
        layout.buildDirectory.file('greetings/hello.txt')
    )
}
~~~

**tasks.register** returns a TaskProvider. Configuration operations are handled lazily by Gradle, avoiding realizing tasks unnecessary for the current invocation.

Avoid operations like:

~~~groovy
// Should not force task realization just to read output during configuration phase.
def path = tasks.named('writeGreeting', WriteGreetingTask)
    .get()
    .destinationFile
    .get()
    .asFile
~~~

The issue is that calling **.get()** on TaskProvider/Property can force early task realization and value evaluation; moreover, the output file may **not exist yet**. If you want to pass output to another task, keep the Provider chain:

~~~groovy
def producer = tasks.named('writeGreeting', WriteGreetingTask)
def generatedFile = producer.flatMap { task ->
    task.destinationFile
}
~~~

Then wire **generatedFile** into the consumer task's input Property, rather than checking File.exists() directly during configuration.

### 10.1. convention and set

~~~groovy
// Inside the task configuration closure
nameToGreet.convention('Lan')
nameToGreet.set(providers.gradleProperty('who').orElse('Lan'))
~~~

- **convention** sets a default value; external configuration can set another value.
- **set** assigns a new value from a literal or Provider; derived values remain wired lazily.
- Do not assign both just to look "complete"; use according to need. For example, production code often sets conventions inside the task class/plugin, while the build script decides environment-specific overrides.

### 10.2. Task type vs task name

You can have:

~~~groovy
tasks.register('prepareNotes', WriteGreetingTask) {
    nameToGreet.set('Notes')
    destinationFile.set(layout.buildDirectory.file('greetings/notes.txt'))
}
~~~

**prepareNotes** is the task instance name; **WriteGreetingTask** is its type; **writeGreeting()** inside Java is the action method name. Those are three names with different roles that do not need to match.

## 11. Configuration cache and keeping actions within their responsibilities

The configuration cache lets Gradle reuse configuration state when a build meets the requirements. A good task type must avoid secretly depending on mutable Project state in its execution action.

**Prefer:**

- Passing data into the task via **@Input Property<T>** or appropriate file inputs.
- Choosing outputs via **@OutputFile/@OutputDirectory** and **layout.buildDirectory**.
- Putting business logic and file I/O inside the **@TaskAction** method.
- Accessing **getNameToGreet().get()** / **getDestinationFile().get()** inside the action.
- Using **getLogger()** to log messages; no need to grab the entire **Project** in the action.
- Using plain Java standard library APIs for file transformation logic when suitable.

**Avoid:**

~~~groovy
// Bad design example: action reads Project directly to look up config.
@TaskAction
void executeWork() {
    println project.findProperty('who')
}
~~~

This example only illustrates a design flaw, not a complete task class. Reading mutable Project in an execution action can violate configuration cache requirements or leave actual inputs undeclared. Replace it with a pre-configured **Property<String>** as in the Java example.

Similarly, calling **System.getenv(...)** or reading from the network in an action without declaring inputs can prevent Gradle from detecting changes. If an environment variable is needed, supply it via **providers.environmentVariable(...)** and attach it to an annotated Property. If needing to run external tools, look at injected **ExecOperations** APIs or corresponding Gradle task types; do not spawn processes lacking an input/output model.

## 12. When to use doLast vs @TaskAction?

| Criterion | **tasks.register('x') { doLast { ... } }** | **class X extends DefaultTask { @TaskAction ... }** |
| --- | --- | --- |
| Goal | Small jobs, experiments, simple hooks | Structured behavior needing reuse |
| Encapsulation | Logic lives in the build script | Logic lives in the task type |
| Inputs/outputs | Can be declared via **inputs/outputs** APIs, but easily scattered | Easily expressed via typed getters + annotations |
| Isolated testing | Often requires assembling scripts or integration tests | Can unit/TestKit-test the class/task |
| Use across projects | Prone to code duplication | Can be placed in **buildSrc** or convention plugins |
| Configuration cache | Easy to accidentally capture Project/script state | Easier to avoid when using task properties and input-only actions |

**doFirst/doLast** are not "wrong"; they are valid Gradle APIs. For output-producing logic with multiple inputs, a separate class makes the task contract clearer and easier to maintain.

If Gradle already has **Copy**, **Delete**, **Sync**, **Exec**, **JavaExec**, or an appropriate plugin, consider using the built-in type rather than recreating generic behavior. A custom task should solve work that existing APIs do not directly provide or that needs custom control.

## 13. Groovy DSL and Kotlin DSL: syntax comparison

### 13.1. Groovy DSL

~~~groovy
abstract class PrintMessage extends DefaultTask {
    @Input
    abstract Property<String> getMessage()

    @TaskAction
    void printMessage() {
        println message.get()
    }
}

tasks.register('printMessage', PrintMessage) {
    message.set('Hello')
}
~~~

This is an **illustrative snippet** requiring appropriate imports in a Groovy build.gradle; the principles match the earlier example.

### 13.2. Kotlin DSL

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class PrintMessage : DefaultTask() {
    @get:Input
    abstract val message: Property<String>

    @TaskAction
    fun printMessage() {
        println(message.get())
    }
}

tasks.register<PrintMessage>("printMessage") {
    message.set("Hello")
}
~~~

In Kotlin DSL:

- The task type is **abstract class PrintMessage : DefaultTask()**.
- The input property has **@get:Input** on the Kotlin property's getter.
- **@TaskAction fun printMessage()** is the task action.
- **tasks.register<PrintMessage>("printMessage")** registers the task using type-safe syntax.
- Do not copy **id 'java'** or **tasks.register('x', Type)** directly from Groovy into Kotlin DSL.

When running the task, the code prints:

~~~text
Hello
~~~

This is the action's stdout, excluding Gradle task logs.

## 14. Common errors and how to fix them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Task is listed but does nothing | Type only extends DefaultTask without an action | Add a valid **@TaskAction** or **doLast** |
| **WriteGreetingTask** not found in build.gradle | Java file placed in wrong package/path or buildSrc failed to compile | Check **package**, **src/main/java**, **buildSrc/build.gradle**, imports |
| **Cannot create task of type ...** | Task class not public/valid, invalid abstract getter/constructor | Use **public abstract class** in Java, valid Property getters, avoid arbitrary constructors |
| Gradle reports **@TaskAction invalid method** | Method has unsupported return type/arguments | Use **public void action()**, or InputChanges per incremental mechanism |
| Task action does not run the second time | Task qualified for **UP-TO-DATE** or restored from cache | Check task status and output; **--rerun-tasks** if needing verification |
| **Cannot query the value ... because it has no value** | Input Property not set and has no convention | Configure **set/provider/convention**, or mark optional properly |
| Output file not created where expected | Actual path does not match destinationFile | Use **layout.buildDirectory.file(...)**, verify Property value and file-writing code |
| Input changed but task did not rerun | Input not properly annotated/declared | Place **@Input** on getter, do not use @Internal for real inputs |
| Gradle warns annotation on setter/field | Annotation placed in wrong location | Move annotation to getter in Java or getter target in Kotlin |
| **@InputFile** validation failed | Input file missing or wrong type | Wire producer output, fix path, or use **@Optional** if absence is valid |
| Task B reads file before task A creates it | Raw path passed without dependency relationship | Wire A's output Provider to B's input Property or declare proper dependency |
| Slow build configuration | Eager **tasks.getByName/TaskProvider.get()** used | Prefer **tasks.register/named**, Provider/flatMap |
| Configuration cache fails due to Project access | Task action reads **project** or holds disallowed captured state | Convert state to annotated task inputs, avoid calling Project during execution |
| Two tasks contend over an output file | Both write to the same output path | Choose separate outputs or design clear relationships and ownership |
| Task uses @CacheableTask but results are non-reproducible | Missing inputs or action has side effects | Complete input/output model and deterministic behavior before caching |

### 14.1. Systematic quick debugging

1. Check **task name/type**: **./gradlew tasks --all** or **./gradlew help --task writeGreeting** if the task belongs to root.
2. Check **buildSrc** build logic compilation errors before analyzing the task action.
3. Verify **@TaskAction** is placed properly on a valid method and the task class is registered with the right type.
4. Check whether **@Input/@Output** getters have values and proper annotations.
5. Run the task with **--info** to see why Gradle executed or skipped it.
6. Once the action has been verified, use **--rerun-tasks** when needing to confirm re-execution.
7. Inspect actual output files and compare against inputs rather than relying solely on **BUILD SUCCESSFUL** logs.
8. If configuration cache errors occur, check whether the action reads Project/Gradle model objects or captures unsupported variables.

## 15. Practice exercises

### Exercise 1 — Identifying the three names

Given:

~~~groovy
tasks.register('makeGreeting', WriteGreetingTask) {
    nameToGreet.set('Mai')
    destinationFile.set(layout.buildDirectory.file('greetings/mai.txt'))
}
~~~

Question: What are **makeGreeting**, **WriteGreetingTask**, and **writeGreeting()** in the Java file respectively?

**Answer:** the **task instance** name, the **task type/class** name, and the **action method** name. When calling **./gradlew makeGreeting**, Gradle runs the action belonging to this task type unless the task is skipped.

### Exercise 2 — What belongs to configuration, and what to execution?

~~~groovy
tasks.register('writeGreeting', WriteGreetingTask) {
    nameToGreet.set('An')
    destinationFile.set(layout.buildDirectory.file('greetings/an.txt'))
}
~~~

**Answer:** the two **set(...)** calls belong to the task configuration closure. Reading the name and **Files.writeString** inside the **@TaskAction** method belong to execution. Registering a task does not automatically write the file.

### Exercise 3 — Why is a task without @OutputFile unlikely to be UP-TO-DATE?

A task only calls **println** and declares **@Input**. **Answer:** Gradle has no tracked output file/directory to verify artifacts are current; this should not be used to demonstrate caching or up-to-date checks for file-generating tasks.

### Exercise 4 — Writing a second task instance

Create a task named **writeGreetingForTeam**, using **WriteGreetingTask**, input **Team**, output **build/greetings/team.txt**. **Answer:** see the full **tasks.register('writeGreetingForTeam', WriteGreetingTask)** snippet in section 6. The file content must be **Hello, Team!** plus one LF character.

### Exercise 5 — Fixing an invalid method signature

Suppose a task class has:

~~~java
@TaskAction
public String generate(String name) {
    return name;
}
~~~

**Answer:** this action method has an invalid signature; use **void generate()**, turn **name** into **@Input Property<String> getNameToGreet()**, and read **getNameToGreet().get()** inside the action.

### Exercise 6 — Connecting producer and consumer

Task **writeGreeting** has output **destinationFile**. Task **showGeneratedGreeting** has input **sourceFile**. **Answer:** **sourceFile.set(producer.flatMap { it.destinationFile })** preserves the Provider and task dependency; do not replace it with an identical path string.

### Exercise 7 — Verifying input changes

Run sequentially:

~~~bash
./gradlew writeGreeting -Pwho=Lan
./gradlew writeGreeting -Pwho=Lan
./gradlew writeGreeting -Pwho=Mai
~~~

**Expected result:** the first run creates the file, the second run can be **UP-TO-DATE** if conditions remain unchanged, and the third run updates the content to **Hello, Mai!**. Exact statuses still depend on build/cache state and actual outputs.

## 16. Checklist when writing a DefaultTask

- Have you chosen the right problem for a **custom task** instead of a built-in task?
- Does the class have **extends DefaultTask**, valid visibility, and a matching package?
- Do **Property<T>**, **RegularFileProperty**, and **DirectoryProperty** getters have proper types so Gradle provides implementations?
- Are all inputs that genuinely affect outputs declared with the right annotations?
- Are all files or directories created by the action declared as outputs?
- Is the **@TaskAction** method an instance method with a Gradle-supported signature doing the right work?
- Does reading inputs/outputs happen in the action without forcing Provider.get() too early?
- Is **tasks.register** used for lazy registration?
- Are producer outputs wired to consumers via Providers or clear dependencies?
- Can output files and UP-TO-DATE reasons be inspected via Wrapper commands?
- Does the logic avoid accessing mutable Project state during execution and undeclared side effects?
- If intended for multiple modules, have you considered placing the type in **buildSrc** or a convention plugin?

## Official References

- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): creating classes extending DefaultTask, task actions, and inputs/outputs.
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): tasks.register, DefaultTask, doFirst/doLast.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): annotations, UP-TO-DATE checks, inferred dependencies.
- [Gradle — Custom Tasks / Advanced Tasks](https://docs.gradle.org/current/userguide/custom_tasks.html): InputChanges and incremental task actions.
- [Gradle — Sharing Build Logic using buildSrc](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): organizing buildSrc, shared code.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): TaskProvider, register/named, and lazy configuration style.
- [Gradle — Provider API](https://docs.gradle.org/current/userguide/properties_providers.html): Property, Provider, and output/input wiring.
- [Gradle API — TaskAction](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/TaskAction.html): action method annotation.

**Core takeaway:** the **DefaultTask** class describes *the type of work*, inputs/outputs describe *the data of the work*, **tasks.register** creates the *task instance* lazily, and **@TaskAction** describes *the execution action*. When these four parts are designed consistently, Gradle has enough information to order tasks, check for changes, and run builds reliably.