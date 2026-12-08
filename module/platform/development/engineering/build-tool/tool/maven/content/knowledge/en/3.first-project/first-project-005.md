# Running compile, test, package and Observing the Outputs of Your First Maven Project

## 1. Practice Objectives

In a Java project using Apache Maven, the three commands `mvn compile`, `mvn test`, and `mvn package` are not three unrelated standalone steps. They ask Maven to execute up to three different **phases** of the same **default lifecycle**. When running a later phase, Maven also executes the required phases preceding it in that lifecycle.

After this lesson, you will be able to:

1. Create a plain Java project using Maven and JDK 17 from scratch, complete with application code and JUnit tests.
2. Run `compile`, `test`, and `package` from the terminal and read `BUILD SUCCESS` or `BUILD FAILURE`.
3. Observe the exact locations of `.class` files, test reports, and the `.jar` file inside the `target/` directory.
4. Explain why `mvn package` normally runs tests too, why a failing test blocks JAR creation, and why `mvn compile` does not produce a JAR yet.
5. Run the compiled or packaged program, and distinguish a plain JAR from an executable/fat JAR.

The example uses **Maven 3.9.x**, **JDK 17 or newer**, and **JUnit 5**. The goal is to observe the build process of a small project; no Spring Boot, application server, or database is needed. File inspection steps are performed after each command so you can verify the results on your own machine.

## 2. Understanding the Build Flow Before Typing Commands

For a project with `<packaging>jar</packaging>`, the major milestones of the default lifecycle can be pictured as follows:

~~~text
validate
   |
   v
compile            --> compile src/main/java --> target/classes
   |
   v
test-compile       --> compile src/test/java --> target/test-classes
   |
   v
test               --> run unit tests --> target/surefire-reports
   |
   v
package            --> create JAR --> target/<artifactId>-<version>.jar
~~~

This is a **simplified** diagram: Maven has many intermediate phases, such as resource processing. When running `mvn package`, Maven walks through the preceding phases (including `compile` and `test`) in the default lifecycle; Maven does not simply "package whatever happens to be lying around."

Distinguish three concepts:

- **Lifecycle:** a sequence of stages defined by Maven, such as `default` and `clean`.
- **Phase:** a milestone such as `compile`, `test`, or `package`. Running `mvn test` asks Maven to run the lifecycle up to the `test` phase.
- **Plugin goal:** a concrete task bound to a phase, such as `compiler:compile` compiling main code, `surefire:test` running unit tests, and `jar:jar` creating the JAR. With `packaging=jar`, Maven already provides standard bindings; in the POM, you can configure and pin plugin versions.

`clean` belongs to a **different** lifecycle from the default lifecycle. Thus `mvn clean package` means cleaning previous outputs first and then running the default lifecycle up to `package`.

## 3. Preparing and Setting Up the Project Structure

### 3.1. Verifying JDK and Maven

Run in Terminal, PowerShell, or CMD:

~~~bash
java -version
javac -version
mvn -version
~~~

A JDK is required, not just a Java runtime environment: the Maven Compiler Plugin uses the JDK's compiler. Look at both the `Java version` and `Java home` lines in `mvn -version`. If `java -version` is 17 but Maven is using an older JDK, compiling with release 17 may fail; fix `JAVA_HOME` and `PATH` before continuing.

On the first build, Maven may download plugins and libraries from repositories over the Internet. Downloading dependencies often makes the first run slower than subsequent ones; that is not an error in your program.

### 3.2. Creating Files at the Exact Paths

Create a directory named `maven-first`, then create four files:

~~~text
maven-first/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── vn/
    │           └── example/
    │               └── mavenfirst/
    │                   ├── App.java
    │                   └── Calculator.java
    └── test/
        └── java/
            └── vn/
                └── example/
                    └── mavenfirst/
                        └── CalculatorTest.java
~~~

Maven looks for main source code in `src/main/java` and tests in `src/test/java` by default. The `vn/example/mavenfirst` directory matches the `package vn.example.mavenfirst;` declaration in the Java files.

### 3.3. Writing the Complete `pom.xml`

Contents of `maven-first/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>maven-first</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

In this POM:

- `groupId`, `artifactId`, and `version` identify the artifact `vn.example:maven-first:1.0.0`. With `packaging=jar`, the default JAR name is `maven-first-1.0.0.jar`.
- `maven.compiler.release=17` requests compilation compatible with Java 17 APIs and bytecode. It does not install a JDK for you.
- The `junit-jupiter` dependency with `scope=test` serves only test code and does not enter the application's runtime classpath.
- Compiler Plugin, Surefire Plugin, and JAR Plugin handle compilation, testing, and packaging, respectively. Pinning versions makes results less dependent on Maven's default plugin versions.
- No plugin builds a fat JAR. This JAR contains only the project's own classes and resources, without embedding JUnit or external libraries.

### 3.4. Writing Main Source Code

File `src/main/java/vn/example/mavenfirst/Calculator.java`:

~~~java
package vn.example.mavenfirst;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return Math.addExact(left, right);
    }
}
~~~

`Math.addExact` returns the sum of two `int` integers or throws `ArithmeticException` on integer overflow. Using this method gives tests a clear failure scenario rather than testing only trivial addition.

File `src/main/java/vn/example/mavenfirst/App.java`:

~~~java
package vn.example.mavenfirst;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("2 + 3 = " + Calculator.add(2, 3));
    }
}
~~~

Both classes use only standard Java. When run successfully, the program prints a single line:

~~~text
2 + 3 = 5
~~~

### 3.5. Writing Two Unit Tests

File `src/test/java/vn/example/mavenfirst/CalculatorTest.java`:

~~~java
package vn.example.mavenfirst;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> Calculator.add(Integer.MAX_VALUE, 1));
    }
}
~~~

The first test checks the expected result; the second confirms that `Math.addExact` handles overflow by throwing an exception. The declared Surefire version detects classes whose names end in `Test` and runs JUnit Jupiter tests via the JUnit Platform.

**Point to observe:** `CalculatorTest.java` resides in `src/test/java`. It is compiled into `target/test-classes` and is not packaged into the product JAR under this default configuration.

## 4. Experiment A — Running Only `compile`

From the directory containing `pom.xml`, run:

~~~bash
mvn clean compile
~~~

Observe the log: Maven runs the clean step first, then processes main sources and compiles. When everything is valid, the end of the log contains:

~~~text
BUILD SUCCESS
~~~

Plugin messages, execution duration, and compiled file counts can vary across machines or runs; use the milestones above as criteria rather than expecting an exact line-for-line copy of a sample log.

After `mvn clean compile`, the key files appear:

~~~text
target/
└── classes/
    └── vn/
        └── example/
            └── mavenfirst/
                ├── App.class
                └── Calculator.class
~~~

Maven may create additional metadata folders under `target/`. The tree above lists only the key files to look for, not a guarantee that `target/` contains only two files.

Try running the newly compiled **class files** directly:

~~~bash
java -cp target/classes vn.example.mavenfirst.App
~~~

Application output:

~~~text
2 + 3 = 5
~~~

At this point, because we ran `clean` first and only requested `compile`:

- `target/classes` contains the compiled main Java classes.
- `target/test-classes` **does not exist** yet from this clean build.
- `target/surefire-reports` **does not exist** yet from this clean build.
- `target/maven-first-1.0.0.jar` **does not exist** yet, because the `package` phase has not run.

Check question: if someone hands you a `target/classes` directory containing `.class` files without a JAR, can you conclude that the build ran up to `package`? **No; `.class` files alone do not prove packaging ran.**

## 5. Experiment B — Running `test` and Reading Reports

From the root directory, run:

~~~bash
mvn clean test
~~~

After `clean`, Maven starts again from a clean state; this run goes through compiling main code, compiling test code, and running unit tests. If both tests pass, the log typically contains information like:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

The `Tests run: ...` line reports test execution summary; surrounding lines, formatting, and log order can differ by plugin and configuration. What you need to verify is that **2 tests ran** and **there were no failures or errors**. `BUILD SUCCESS` alone does not prove that the project actually ran any tests.

Milestones you can verify:

~~~text
target/
├── classes/
│   └── vn/example/mavenfirst/
│       ├── App.class
│       └── Calculator.class
├── test-classes/
│   └── vn/example/mavenfirst/
│       └── CalculatorTest.class
└── surefire-reports/
    ├── vn.example.mavenfirst.CalculatorTest.txt
    └── TEST-vn.example.mavenfirst.CalculatorTest.xml
~~~

`target/surefire-reports` holds Surefire reports in plain text and XML formats. Those paths reflect the defaults of this configuration; if a project overrides report settings, paths or filenames may differ.

The `.txt` file usually summarizes test counts, failures, and elapsed time; the XML file also includes per-test-case details. You can open the reports to verify:

- Both `addsTwoNumbers` and `rejectsOverflow` executed.
- Total tests is 2, failures 0, errors 0, and skipped 0.
- If a test fails, the report includes the test name and failure details for debugging.

**Note:** `mvn clean test` does not run up to `package`, so this clean build has not created `target/maven-first-1.0.0.jar` yet.

## 6. Experiment C — Running `package`, Inspecting the JAR, and Running the Program

Now run:

~~~bash
mvn clean package
~~~

You will see Maven go through the steps observed in the previous two experiments: compiling main code, compiling/running both tests, and only then creating the JAR. If successful, the log ends with:

~~~text
BUILD SUCCESS
~~~

This time `target/` includes:

~~~text
target/maven-first-1.0.0.jar
~~~

The filename comes from `artifactId=maven-first` and `version=1.0.0` in the POM. Because we started with `clean`, this JAR is the result of the current build.

### 6.1. Checking What Is Actually Inside the JAR

Use the `jar` utility included with the JDK:

~~~bash
jar tf target/maven-first-1.0.0.jar
~~~

The listing may include the manifest and Maven metadata; importantly, you will see these entries (order may vary):

~~~text
vn/example/mavenfirst/App.class
vn/example/mavenfirst/Calculator.class
~~~

You should **not** see `vn/example/mavenfirst/CalculatorTest.class` in the main JAR. Test classes and the JUnit dependency serve testing, not the contents of the application JAR in this example.

### 6.2. Running the Application from the JAR

Because the program uses only standard Java, the packaged JAR alone is sufficient on the classpath:

~~~bash
java -cp target/maven-first-1.0.0.jar vn.example.mavenfirst.App
~~~

**Exact** output:

~~~text
2 + 3 = 5
~~~

Do not assume `java -jar target/maven-first-1.0.0.jar` works with this POM: the JAR Plugin has not been configured with `Main-Class` in the manifest. `java -jar` requires a suitable entry point in the manifest, whereas `java -cp ... <class-name>` takes the class containing `main` directly. Projects with external runtime dependencies must also place them on the classpath or use another packaging/distribution approach.

### 6.3. Conclusions from the Three Clean Runs

| Command run from project root | `target/classes` | `target/test-classes` | `target/surefire-reports` | Main JAR |
| --- | --- | --- | --- | --- |
| `mvn clean compile` | Present | Absent | Absent | Absent |
| `mvn clean test` | Present | Present | Present | Absent |
| `mvn clean package` | Present | Present | Present | Present |

This table is based on this specific project, with two detected tests and no unusual plugin overrides. If you run `mvn compile` **without clean** after an earlier `package`, the old JAR may still sit in `target/`; the presence of a stale file does not prove the `compile` command created it.

## 7. Experiment D — Intentionally Failing a Test to Watch Maven Stop

A useful learning technique is introducing a controlled error and watching which phase fails.

Temporarily edit **just one line** in `CalculatorTest.java`:

~~~java
assertEquals(99, Calculator.add(2, 3));
~~~

Since `Calculator.add(2, 3)` actually returns 5, `addsTwoNumbers` will fail. Run:

~~~bash
mvn clean package
~~~

You should see `BUILD FAILURE`, along with the failing test name and details such as "expected 99, actual 5" (exact formatting may vary). Because the `test` phase failed, Maven by default **does not proceed to `package`**. With `clean` at the start, any old JAR was deleted beforehand, so this run does not produce `target/maven-first-1.0.0.jar`.

Open `target/surefire-reports`: the failure is recorded in the report, which is more reliable evidence than reading only the `BUILD FAILURE` line at the bottom of the terminal.

Restore the original line:

~~~java
assertEquals(5, Calculator.add(2, 3));
~~~

Then rerun:

~~~bash
mvn clean package
~~~

The result returns to two passing tests, a generated JAR, and `BUILD SUCCESS`. **Do not leave the expected value of 99 in your code after the exercise.**

Additionally, if you intentionally break syntax in `App.java` (e.g., omit a semicolon), the build stops **earlier**, at the `compile` phase. In that case, tests never run. These two kinds of errors help you pinpoint exactly where a pipeline breaks.

## 8. Reading Build Results Systematically

A solid answer to "what did that Maven command just do?" should rely on **three sources of evidence**:

1. **The command you invoked:** `compile`, `test`, or `package`, and whether `clean` was included.
2. **Maven's log:** which plugin goals executed, whether tests actually ran, and whether the reactor/build ended in success or failure. Do not treat elapsed time, line counts, or secondary log ordering as fixed outcomes.
3. **Post-build artifacts:** `target/classes`, `target/test-classes`, `target/surefire-reports`, and `target/*.jar`. After a command with `clean`, these files more clearly reflect the current run.

Questions to answer when observing:

- Does `BUILD SUCCESS` in Experiment A mean tests ran? **No**; A only reached `compile`.
- Does `mvn test` create a JAR? **No** with this POM, because it stops before `package`.
- Does `mvn package` run tests? **Yes** under default configuration, because it passes through the `test` phase.
- Where does a failing test stop `mvn package`? **At the `test` phase**, before JAR creation.
- Are `App.class` and `CalculatorTest.class` in the same directory? **No**; they are in `classes` and `test-classes`, respectively.
- Can the JAR be run with default `java -jar`? **Not yet**; it needs a manifest or an appropriate packaging configuration.

## 9. Common Mistakes and How to Handle Them

| Symptom | Common Cause and Verification Step |
| --- | --- |
| `mvn: command not found` or `mvn is not recognized` | Maven is not installed or missing from `PATH`; rerun `mvn -version` after configuring |
| `invalid target release: 17` or `release version 17 not supported` | Maven is running on too old a JDK; check `mvn -version` and `JAVA_HOME` |
| `package vn.example.mavenfirst does not exist`, `cannot find symbol` | Package name, directory, or class name mismatch; verify file paths and case sensitivity |
| `Tests run: 0` or no test report files | Tests not discovered, wrong directory/name, wrong annotation, or misconfigured Surefire/JUnit; check `CalculatorTest` and plugin versions |
| Tests run but report `Failures: 1` | Compare expected vs. actual values, inspect the stack trace and `surefire-reports` for that test |
| `BUILD FAILURE` before tests even run | Check the first plugin/phase that errored — usually POM syntax, dependency download, or compilation |
| No JAR found after `compile` or `test` | Those phases do not package; run `mvn package` after fixing all errors |
| JAR still present after `mvn compile` | Likely a leftover file from an earlier `package`; use `mvn clean compile` to compare accurately |
| `no main manifest attribute` on `java -jar` | No `Main-Class` declared in plain JAR; run `java -cp ... vn.example.mavenfirst.App` as shown |
| `ClassNotFoundException` on `java -cp` | Wrong classpath or fully qualified name `vn.example.mavenfirst.App`; inspect entries with `jar tf` |
| First run downloads many files | Plugins/dependencies not yet in local repository; check network and repository config if downloads fail |

Distinguish the ways to "skip tests" to avoid misunderstandings:

- `mvn -DskipTests package` normally still compiles tests while skipping test **execution**.
- `mvn -Dmaven.test.skip=true package` can skip both test **compilation and execution** (supported by Compiler/Surefire).

Both options may be needed in special cases, but **never use them to hide failures** in exercises: when tests are skipped, `BUILD SUCCESS` does not prove unit tests are passing. Never delete report files and assume tests passed.

## 10. Practice Exercises and Completion Criteria

### Exercise 1 — Reading Outputs per Phase

Run `mvn clean compile`, `mvn clean test`, and `mvn clean package` in order. After **each run**, fill in a checklist table noting: whether `App.class` exists, whether `CalculatorTest.class` exists, whether test reports exist, and whether the JAR exists. Afterward, compare against the table in section 6.3.

### Exercise 2 — Distinguishing Compilation from Program Execution

After `mvn clean compile`, run:

~~~bash
java -cp target/classes vn.example.mavenfirst.App
~~~

After `mvn clean package`, run:

~~~bash
java -cp target/maven-first-1.0.0.jar vn.example.mavenfirst.App
~~~

Both must print `2 + 3 = 5`. Explanation: the first reads bytecode from the classes directory; the second reads bytecode from the JAR file. Both specify the same class containing `main`.

### Exercise 3 — Verifying the Value of Unit Tests

Intentionally change `assertEquals(5, ...)` to `assertEquals(99, ...)` and run `mvn clean package`. Note which phase fails and which report file contains the reason. Restore the test, rebuild, and confirm the JAR exists and both tests PASS.

### Exercise 4 — Adding a Small Feature

Add the following method to `Calculator`:

~~~java
public static int multiply(int left, int right) {
    return Math.multiplyExact(left, right);
}
~~~

This is **a snippet added inside the `Calculator` class body**, not a standalone Java program. Add the test `assertEquals(12, Calculator.multiply(3, 4));` to `CalculatorTest`, run `mvn clean test`, and confirm the test count increases from 2 to 3. Then run `mvn package` and verify the JAR still contains `Calculator.class`.

### Self-Assessment

You have completed this lesson when you can rebuild the `maven-first` structure from scratch, run all three commands properly, point out the generated files, read Surefire reports, describe a build halted by a failing test, and explain in your own words:

> `compile` produces application bytecode; `test` compiles and runs tests; `package` runs the required preceding phases to package the artifact. `clean` removes old outputs so the current build can be observed clearly.

Once you have completed these steps, you have a practical foundation for learning Maven dependencies, plugins, advanced lifecycles, and multi-module projects.
