# Detecting Dependency Cycles and Splitting Module Boundaries in the Maven Reactor

## 1. What Is a Dependency Cycle and Why Can't the Reactor Build?

In a multi-module Maven project, each module is a Maven project with its own `pom.xml`, `groupId:artifactId:version` (GAV) coordinates, dependencies, and lifecycle. The **Reactor** collects the modules, orders them by required relationships, and executes the build.

Suppose there are two modules, `billing-core` and `billing-adapter-memory`:

```text
billing-core
    |
    | needs class in billing-adapter-memory
    v
billing-adapter-memory
    |
    | also needs class in billing-core
    +--------------------------> billing-core
```

This is a **dependency cycle**: A needs B while B also needs A. No build order can satisfy both "`B` must build before `A`" and "`A` must build before `B`" simultaneously.

A longer cycle also causes a failure:

```text
A ---> B ---> C ---> D
^                  |
+------------------+
```

In this lesson's diagrams, arrow `A -> B` means **A depends on B**. During build, **B must be ready before A**. Any path returning to A indicates a cycle.

In Maven, a cycle of project dependencies in the reactor normally makes **graph construction/project sorting fail before goals like `compile` or `test` run**. Messages may include:

```text
[ERROR] The projects in the reactor contain a cyclic reference:
[ERROR] Edge between ... introduces to cycle in the graph ...
```

This is an **abbreviated message sample**, not a byte-for-byte log. Module names, `Vertex{...}` formatting, and cycle paths vary by Maven version.

**Distinguish** "reactor contains a cyclic reference" from a missing JAR in a repository, a Java `ClassNotFoundException`, or a version-conflict warning. They have different causes and fixes.

## 2. Which Relationships Does the Reactor Inspect to Order Modules?

According to Apache Maven, reactor sorting considers relationships declared and **actually used** within the same build run:

- A project has a **dependency** on another project in the reactor.
- A project declares a **build plugin** that is a project in the same reactor.
- A project has a **plugin dependency** on another project in the reactor.
- A project has a **build extension** targeting another project in the reactor.
- When none of the constraints above apply, order in `<modules>` is used to decide relative order.

Important note: entries sitting only in `<dependencyManagement>` or `<pluginManagement>` **do not automatically generate reactor sorting relationships**. Management configures versions/settings; an actually used dependency/plugin is the effective relationship.

Aggregator example:

```xml
<packaging>pom</packaging>
<modules>
    <module>billing-api</module>
    <module>billing-core</module>
    <module>billing-adapter-memory</module>
    <module>billing-cli</module>
</modules>
```

This is a **root POM snippet**, not a full POM. It lists **projects participating in the reactor**, without saying `billing-core` can import classes from `billing-adapter-memory` or vice versa.

Compile/runtime relationships must be declared inside `<dependencies>` of the consuming module. Merely changing `<module>` positions in XML does not turn a cyclic graph into a valid one.

### Aggregation, Inheritance, and Dependency

| Mechanism | Declaration | Role |
| --- | --- | --- |
| Aggregation | Root `<modules>` | Selects projects joining the reactor together |
| Inheritance | Child `<parent>` | Inherits `groupId`/`version`/properties/plugins/management |
| Project dependency | `<dependencies><dependency>...` | Places artifact into graph/classpath by scope |
| Dependency management | `<dependencyManagement>` | Manages default version/scope; **does not add dependency** |
| Plugin management | `<pluginManagement>` | Manages plugin version/config; **does not trigger new execution** |

A parent and aggregator can be the same POM, yet a **parent project should never depend back on child modules** just to use child classes: the parent coordinates and manages configuration, rather than consuming implementations.

## 3. How Maven Reports the Error and Reading the Cycle in the Message

If a direct dependency cycle exists:

```text
billing-core -> billing-adapter-memory -> billing-core
```

Maven stops while building the reactor graph. First **read the initial error section describing the cyclic reference**, not only the final `BUILD FAILURE` line.

Ask:
1. Which GAV coordinates appear in the cycle?
2. Does each pair's relationship come from `<dependency>`, a build plugin, a plugin dependency, or an extension?
3. Which POM actually defines that relationship—the module POM, parent inheritance, an active profile, or the effective model?
4. Is this a **2-way** cycle or a **3+ module** cycle?
5. Was a dependency recently added just to use a small utility/interface from a sibling module?

Abstract example:

```text
[ERROR] The projects in the reactor contain a cyclic reference:
[ERROR] billing-core:1.0.0 -> billing-adapter-memory:1.0.0
[ERROR] billing-adapter-memory:1.0.0 -> billing-core:1.0.0
```

The lines above are an **illustrative diagram written for this lesson**; Maven does not always print that exact format. Some Maven versions print `Edge between ... introduces to cycle in the graph ...` with full coordinates.

**Do not guess the cycle solely from package names.** Trace the **actual dependency edges**; class imports help locate the business cause, yet do not replace reading POMs/effective POMs.

## 4. Distinguishing Cycle Types: Maven Module Graph, Java Code, and Runtime

### 4.1. Cycle at the Maven Project Level

```text
core/pom.xml:     dependency adapter
adapter/pom.xml:  dependency core
```

Maven needs each artifact before the other, so it cannot pick a build order within one reactor. This is the core error of this lesson.

### 4.2. Cycle at the Package/Class Level Inside **One** Module

Two Java classes in the same Maven module can call each other. The compiler can compile them in one pass if code is valid; Maven **reactor sorting does not treat this as an inter-module cycle**. Still, tight coupling can remain hard to maintain or cause infinite runtime recursion.

### 4.3. Runtime Call Cycle

A service invoking a callback that calls back into the service is not necessarily a Maven dependency cycle if the code uses an interface in an independent module. However, an unbounded runtime call cycle still causes `StackOverflowError`.

### 4.4. Transitive Dependency Cycle from a Repository

An artifact can depend on another across multiple layers. Maven dependency mediation chooses the nearest version in many situations, **yet mediation is not an algorithm that resolves arbitrary structural cycles**. If the real graph is cyclic or a POM is invalid, find and fix the right relationship.

### 4.5. POM Parent / BOM Import Cycle

Parent resolution and BOM imports inside `<dependencyManagement>` are separate model mechanisms. A POM trying to import a BOM built by a submodule of which it is parent, or circular parent declarations, causes model/resolution failures before the reactor build. Do not label every POM/BOM error a "project dependency cycle"; read the actual message.

## 5. Before Refactoring: Core Depends on Implementation and Implementation Depends on Core

Suppose a billing system has:
- `billing-core`: handles checkout business logic;
- `billing-adapter-memory`: in-memory payment gateway implementation for local/demo use.

A developer writes `CheckoutService` in **core** and directly instantiates a class from **adapter**. So core's POM needs adapter:

```xml
<!-- INVALID SNIPPET: billing-core/pom.xml before refactoring -->
<dependencies>
    <dependency>
        <groupId>com.example.billing</groupId>
        <artifactId>billing-adapter-memory</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

Meanwhile, adapter wants to use business types from core:

```xml
<!-- INVALID SNIPPET: billing-adapter-memory/pom.xml before refactoring -->
<dependencies>
    <dependency>
        <groupId>com.example.billing</groupId>
        <artifactId>billing-core</artifactId>
        <version>1.0.0</version>
    </dependency>
</dependencies>
```

**These two POM fragments are solely to explain the error, not runnable configurations.** Result:

```text
billing-core -------------------------> billing-adapter-memory
       ^                                      |
       |______________________________________|
```

The real cause is not Maven "picking the wrong order," but **code boundaries** allowing the high-level business layer to know infrastructure implementations directly while the implementation needs business types.

If you merely swap `<modules>` order:

```xml
<modules>
    <module>billing-adapter-memory</module>
    <module>billing-core</module>
</modules>
```

the cycle still remains. The Reactor cannot make a module "build before itself."

## 6. How to Fix: Dependency Inversion and Extracting a Minimal Contract

Instead of letting core import a concrete implementation, move the shared contract into an **API/contract** module independent of implementations. Both modules depend on the API.

Before:

```text
core -------> adapter
  ^              |
  |______________|
```

After:

```text
                   billing-cli
                     /     \
                    v       v
             billing-core   billing-adapter-memory
                    \       /
                     v     v
                    billing-api
```

By our arrow convention, `billing-cli` needs core and adapter, while both core and adapter need only API. **There is no arrow from core to adapter.**

### Four Clear Boundaries

1. **`billing-api`**: holds interface `PaymentPort` and value object `Receipt`; **does not** import core, adapter, or CLI.
2. **`billing-core`**: holds business logic `CheckoutService`; knows **interface** `PaymentPort`, not class `InMemoryPaymentAdapter`.
3. **`billing-adapter-memory`**: provides implementation `InMemoryPaymentAdapter`; knows `PaymentPort` and `Receipt`, without needing core.
4. **`billing-cli`**: composition root; knows core and adapter to **wire the object graph** and invoke business logic.

This does not just make Maven able to sort: it also lets you swap implementations (database, HTTP, mock, Kafka, etc.) without editing business core.

**Do not extract an unbounded `common` module holding everything.** Extract only **stable, shared, genuinely independent contracts**. If two parts always release together, lack an independent API, and splitting adds pure ceremony, consider **merging them into one module** instead of creating artificial modules.

## 7. Complete, Acyclic Java 17 Maven Reactor Example

This is a **runnable** example consisting of **one root aggregator and four child modules**. Core's unit tests use a fake `PaymentPort` rather than depending on the real implementation module.

### 7.1. Directory Tree

```text
billing-reactor/
├── pom.xml
├── billing-api/
│   ├── pom.xml
│   └── src/main/java/com/example/billing/api/
│       ├── PaymentPort.java
│       └── Receipt.java
├── billing-core/
│   ├── pom.xml
│   ├── src/main/java/com/example/billing/core/
│   │   └── CheckoutService.java
│   └── src/test/java/com/example/billing/core/
│       └── CheckoutServiceTest.java
├── billing-adapter-memory/
│   ├── pom.xml
│   └── src/main/java/com/example/billing/adapter/
│       └── InMemoryPaymentAdapter.java
└── billing-cli/
    ├── pom.xml
    └── src/main/java/com/example/billing/cli/
        └── Main.java
```

**Package and file placement:** `package com.example.billing.api` must match `src/main/java/com/example/billing/api/`. Each `public class/interface/record` lives in a matchingly named file.

### 7.2. `billing-reactor/pom.xml` — Root Aggregator + Parent

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.billing</groupId>
    <artifactId>billing-reactor</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>billing-api</module>
        <module>billing-core</module>
        <module>billing-adapter-memory</module>
        <module>billing-cli</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <build>
        <pluginManagement>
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
        </pluginManagement>
    </build>
</project>
```

Root has `packaging=pom` as an aggregator and does not produce a single JAR bundling all modules. `<modules>` only collects child projects; dependency relationships live inside each child POM.

Children use root as `<parent>` to inherit `groupId`, `version`, Java release, and plugin versions. **Inheriting a parent does not automatically declare dependencies on all siblings.**

### 7.3. `billing-api/pom.xml` — Contract-Only Module

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>billing-reactor</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>billing-api</artifactId>
    <packaging>jar</packaging>
</project>
```

**No dependencies on core, adapter, or CLI.** This is crucial so the contract module sits at the base of the graph.

### 7.4. `billing-api/src/main/java/com/example/billing/api/Receipt.java`

```java
package com.example.billing.api;

public record Receipt(String id, int amountCents) {
    public Receipt {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("receipt id must not be blank");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
    }
}
```

This is a **Java 17 record**, serving as the API's value object. The compact constructor enforces a non-blank ID and positive amount.

`Receipt` knows nothing about `CheckoutService` or `InMemoryPaymentAdapter`, so it can be used by both business core and adapters without reverse imports.

### 7.5. `billing-api/src/main/java/com/example/billing/api/PaymentPort.java`

```java
package com.example.billing.api;

public interface PaymentPort {
    Receipt charge(int amountCents);
}
```

`PaymentPort` is the **contract**. It does not prescribe whether charging happens via HTTP, database, or memory. Business core only needs to know `charge(int)` returns a `Receipt`.

This technique is called **dependency inversion**: high-level logic depends on an abstraction, and low-level implementations also depend on that abstraction. Do not confuse it with business logic directly depending on an implementation.

### 7.6. `billing-core/pom.xml` — Business Logic Needs Only API

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>billing-reactor</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>billing-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.billing</groupId>
            <artifactId>billing-api</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

**No `<dependency>` from core to adapter.** This is the edge removed from the broken initial design. JUnit serves only unit tests and does not become a runtime dependency of the business module.

### 7.7. `billing-core/src/main/java/com/example/billing/core/CheckoutService.java`

```java
package com.example.billing.core;

import java.util.Objects;

import com.example.billing.api.PaymentPort;
import com.example.billing.api.Receipt;

public final class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = Objects.requireNonNull(paymentPort);
    }

    public String checkout(int amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        Receipt receipt = paymentPort.charge(amountCents);
        return "Charged " + receipt.id()
                + ": " + receipt.amountCents() + " cents";
    }
}
```

The class enforces the business rule "amount must be positive." Its constructor accepts `PaymentPort` **via interface**, so `CheckoutService` never imports the adapter module. This is the critical decoupling point.

**Note:** `PaymentPort.charge()` returns a receipt, though the example omits networking, retries, transactions, or real payment security. This is purely a module-boundary and build-graph demo.

### 7.8. `billing-core/src/test/java/com/example/billing/core/CheckoutServiceTest.java`

```java
package com.example.billing.core;

import org.junit.jupiter.api.Test;

import com.example.billing.api.PaymentPort;
import com.example.billing.api.Receipt;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceTest {

    @Test
    void chargesThroughPort() {
        PaymentPort fake = cents -> new Receipt("TEST-42", cents);
        CheckoutService service = new CheckoutService(fake);

        assertEquals("Charged TEST-42: 1500 cents",
                service.checkout(1500));
    }

    @Test
    void rejectsNonPositiveAmount() {
        PaymentPort fake = cents -> {
            throw new AssertionError("port must not be called");
        };
        CheckoutService service = new CheckoutService(fake);

        assertThrows(IllegalArgumentException.class,
                () -> service.checkout(0));
    }
}
```

This is a **runnable JUnit Jupiter test** (2 test methods). `PaymentPort` is a functional interface with one abstract method, so a **lambda** is valid. Tests use local fakes, **requiring no `billing-adapter-memory`**, no server/database, and creating no test dependency cycle.

Architecturally important: **core tests do not import the adapter**. When needing integration tests against the real adapter, place them in the adapter module or a separate integration-test module above core/adapter rather than making core depend back on adapter in `test` scope.

### 7.9. `billing-adapter-memory/pom.xml` — Implementation Needs Only API

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>billing-reactor</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>billing-adapter-memory</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.billing</groupId>
            <artifactId>billing-api</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

Adapter depends on API to implement the interface and construct `Receipt`. It **does not depend on `billing-core`**, so core and adapter **no longer have a bidirectional relationship**.

### 7.10. `billing-adapter-memory/src/main/java/com/example/billing/adapter/InMemoryPaymentAdapter.java`

```java
package com.example.billing.adapter;

import com.example.billing.api.PaymentPort;
import com.example.billing.api.Receipt;

public final class InMemoryPaymentAdapter implements PaymentPort {

    @Override
    public Receipt charge(int amountCents) {
        return new Receipt("LOCAL-001", amountCents);
    }
}
```

The class provides an implementation of the `PaymentPort` contract. It uses `Receipt` from API and imports nothing from `billing-core`.

**This is a demo adapter**; real payment systems require unique identifiers per transaction, persistence/transactions, and idempotency. Never use a fixed receipt ID in production.

### 7.11. `billing-cli/pom.xml` — Composition Root

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.billing</groupId>
        <artifactId>billing-reactor</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>billing-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example.billing</groupId>
            <artifactId>billing-core</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>com.example.billing</groupId>
            <artifactId>billing-adapter-memory</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
```

CLI depends on both core and adapter to wire objects together. That relationship **does not make core depend on adapter**, because each module has its own POM.

When compiling CLI, `PaymentPort` from API is also resolved transitively via those dependencies. If CLI code directly imports an API type, best practice is declaring the API dependency directly rather than relying on accidental transitivity.

### 7.12. `billing-cli/src/main/java/com/example/billing/cli/Main.java`

```java
package com.example.billing.cli;

import com.example.billing.adapter.InMemoryPaymentAdapter;
import com.example.billing.core.CheckoutService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        CheckoutService service =
                new CheckoutService(new InMemoryPaymentAdapter());

        System.out.println("Running billing-cli");
        System.out.println(service.checkout(1500));
    }
}
```

Here the **composition root** explicitly creates the adapter and passes it into the core service. At runtime, core still invokes the implementation object through the interface, yet the **compile-time dependency graph has no `core -> adapter` edge**.

**Exact program stdout:**

```text
Running billing-cli
Charged LOCAL-001: 1500 cents
```

This is `Main`'s output, **not Maven logs**.

## 8. Building and Verifying in Practice

### 8.1. Building the Full Reactor

Inside directory `billing-reactor` containing root `pom.xml`:

```bash
mvn -version
mvn -B -ntp clean verify
```

Requires JDK 17+, compatible Maven 3.9.x or Maven 3 meeting pinned plugin requirements, and repository access to JUnit 5 and build plugins.

Logical flow of a successful run:
1. Maven collects root + 4 modules.
2. Reactor sees `billing-api` is a prerequisite of core and adapter.
3. Reactor sees `billing-cli` needs core and adapter.
4. Maven builds prerequisites before consuming modules.
5. `billing-core` runs **2 JUnit Jupiter tests**; remaining modules do not have unit tests here.
6. Compiler produces Java 17 classes; JAR Plugin creates separate JARs per module.

Main output structure:

```text
billing-api/target/billing-api-1.0.0.jar
billing-core/target/billing-core-1.0.0.jar
billing-adapter-memory/target/billing-adapter-memory-1.0.0.jar
billing-cli/target/billing-cli-1.0.0.jar
billing-core/target/surefire-reports/
```

With root `packaging=pom`, there is **no** root JAR automatically bundling all modules. For an executable distribution, configure classpath/manifest or a fat JAR separately.

### 8.2. Illustrative Build Order

One valid order:

```text
billing-reactor
billing-api
billing-core
billing-adapter-memory
billing-cli
```

Both `billing-core` and `billing-adapter-memory` depend on `billing-api`, yet **do not depend on each other**, so multiple valid orders exist between those two. Inspect Maven's real Reactor Build Order rather than treating one diagram as a 100% literal log.

**Try reversing `<modules>` order on a copy:** place `billing-cli` before `billing-api`. Maven still builds prerequisites before CLI due to project dependencies. An acyclic graph can be topologically sorted; a cyclic graph cannot.

### 8.3. Running Java 17 After Build

Because the demo POM adds no executable `Main-Class`, **do not run `java -jar billing-cli-1.0.0.jar`** assuming the application runs automatically.

Linux/macOS, from root `billing-reactor`:

```bash
java -cp "billing-cli/target/classes:billing-core/target/classes:billing-adapter-memory/target/classes:billing-api/target/classes" com.example.billing.cli.Main
```

Windows PowerShell/CMD, from root:

```powershell
java -cp "billing-cli/target/classes;billing-core/target/classes;billing-adapter-memory/target/classes;billing-api/target/classes" com.example.billing.cli.Main
```

**Exact stdout:**

```text
Running billing-cli
Charged LOCAL-001: 1500 cents
```

If you pass only `billing-cli/target/classes` on the classpath without core/adapter/API, the JVM throws `NoClassDefFoundError`. That runtime classpath error is **different** from a reactor cyclic reference error; do not confuse causes.

### 8.4. Testing Core Without Adapter

Expected test report:

```text
billing-core/target/surefire-reports/
    TEST-com.example.billing.core.CheckoutServiceTest.xml
```

In the core module, the two unit tests yield **2 tests, 0 failures, 0 errors**. Test method `rejectsNonPositiveAmount` also verifies the fake port **is not called** when business input is invalid.

This proves clean module boundaries: core can be tested independently through an abstraction without **knowing the concrete adapter implementation's name**.

## 9. Detecting Cycles Before and After Refactoring

### 9.1. When the Reactor Reports a Cyclic Reference, What Do You Do First?

1. Capture Maven's full error at `The projects in the reactor contain a cyclic reference`.
2. Draw an arrow diagram from each module to the modules it depends on.
3. Read `<dependencies>` of the POMs **in the cycle**, checking parents/profiles/plugins if needed.
4. Identify the **exact class or feature** causing module A to import B and B to import A.
5. Choose how to split: extract shared contracts to an API module, invert dependencies via interfaces, isolate a composition root, or merge modules when appropriate.
6. Update imports, constructor wiring, and POM dependencies **together**.
7. Re-run `mvn -B -ntp validate` to confirm the Maven build graph is valid.
8. Run `mvn -B -ntp clean verify` to verify compilation/tests and runtime classpath.

When a project cycle occurs during **reactor construction**, goals like `dependency:tree` or `help:effective-pom` run from root **cannot execute**. Do not treat "unable to run `dependency:tree`" as something to fix with CLI flags; **read the involved POMs directly from the error and resolve the graph first**.

### 9.2. Where Does `dependency:tree` Help?

Once the graph is valid, inspect dependencies with an explicit plugin version:

```bash
mvn -B -ntp -pl :billing-cli -am \
    org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

This is a **Linux/macOS shell command** with `\` line continuation. Single-line form working across most shells:

```bash
mvn -B -ntp -pl :billing-cli -am org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

In `billing-cli`'s output, key relationships look equivalent to:

```text
com.example.billing:billing-cli:jar:1.0.0
+- com.example.billing:billing-core:jar:1.0.0:compile
|  \- com.example.billing:billing-api:jar:1.0.0:compile
\- com.example.billing:billing-adapter-memory:jar:1.0.0:compile
   \- com.example.billing:billing-api:jar:1.0.0:compile
```

This is an **explanatory diagram**, not verbatim logs: Maven may omit one duplicate API branch due to conflict mediation, and earlier modules also print their own trees in the reactor. Core's test-scoped JUnit is not a normal transitive runtime dependency of CLI.

### 9.3. Exporting a DOT Graph for Large Investigations

Maven Dependency Plugin 3.11.0 supports `outputType=dot` and `outputFile`:

```bash
mvn -B -ntp -pl :billing-cli \
    org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree \
    -DoutputType=dot \
    -DoutputFile=dependency-tree.dot
```

Run this command **after the reactor can be built** and dependencies resolve. DOT files can be passed to Graphviz (if installed) to visualize the graph:

```bash
dot -Tpng dependency-tree.dot -o dependency-tree.png
```

This is an illustrative option, **not mandatory** for learning Maven. In complex monorepos, you should also gather project/module edges across multiple POMs, because `dependency:tree` outputs **per project**, not a single unified diagram of the entire reactor.

### 9.4. Inspecting Effective POMs Once the Graph Is Valid

```bash
mvn -f billing-core/pom.xml help:effective-pom
mvn -f billing-adapter-memory/pom.xml help:effective-pom
```

Look for actual dependencies after merging parent/profiles, especially dependencies injected into every child via parent `<dependencies>` unnoticed by the team.

**Do not use a single module's success to deny a reactor-wide error.** An individual POM might resolve in some setups even while a full reactor build is cyclic; base conclusions on the graph of all selected modules.

## 10. Why "Quick Fixes" Usually Fail to Solve Cycles

| Attempt | Why It Is Not a Proper Fix |
| --- | --- |
| Reordering `<module>` entries | Only changes listing order; cycle still has A needing B and B needing A |
| Changing `compile` to `test` just to dodge the error | An **actual project dependency** can still create a reactor relationship; test code remains coupled |
| Changing `compile` to `provided` | Alters classpath/transitivity without decoupling the two projects |
| Setting `<optional>true</optional>` | Optional affects transitivity to downstream consumers; does not delete the direct edge in the reactor |
| Moving dependency to `<dependencyManagement>` and dropping `<dependency>` | Causes the module to **stop compiling**, because management grants no classpath |
| Scattering `<exclusions>` | Exclusions block **transitive dependencies** along a branch; they do not remove a wrong direct project dependency |
| `mvn -DskipTests` | Skips running tests; does not erase the project dependency graph |
| `mvn -N ...` | Skips collecting modules; hides the cycle yet **fails to build the multi-module product** |
| `-pl` building one module | Avoids collecting the full cycle, yet fails to prove the overall project is sound |
| Running `install` on an old module then building the other | Uses stale artifacts and hides coupling; fails on fresh checkouts |
| `mvn -fae` / `-fn` | Controls failure handling; cannot create a topological order for a cyclic graph |
| `mvn -T 4` | Parallelism cannot fix circular dependency logic |
| Bumping/downgrading dependency versions arbitrarily | Version mediation cannot replace refactoring wrong code coupling |
| Placing a module only in `pluginManagement` | Stops executing the plugin; can break actual build behavior |

**Rule:** fix the **wrong graph edge** and the **Java import path causing that edge**. Do not just patch POM lines to silence Maven while leaving code compiling/running with missing classpaths.

## 11. Test Dependencies Also Need Boundaries

An easily overlooked cycle:

```text
billing-core (production) -> billing-api
billing-core (test)       -> billing-adapter-memory
billing-adapter-memory    -> billing-core
```

Someone writing unit tests in core wants to use the real implementation, adding adapter in `scope=test`. Meanwhile, implementation imports core. Thus **the module graph still has a bidirectional relationship** even though one direction is test-only. Never treat `scope=test` as a safe way to break cycles.

Three better designs depending on need:
1. **Unit test core with a fake port** (as in our example), adding no adapter dependency.
2. **Put integration tests inside the adapter module** if the adapter has everything needed to verify the contract.
3. **Create a top-level `billing-integration-tests` module** depending on core + adapter + API, using Failsafe/JUnit for combined verification.

Integration-test module model:

```text
billing-integration-tests
          |          \
          v           v
    billing-core  billing-adapter-memory
          \           /
           v         v
             billing-api
```

This is an **illustrative architectural diagram**, not a mandatory addition to the demo POMs. An integration-test module must never become a dependency of production core/adapter, which would create an illogical reverse edge.

### Should You Extract a `test-jar`?

Maven JAR Plugin supports `test-jar` for sharing test utilities in certain cases, yet having modules depend on each other's test artifacts easily creates another cycle. If two modules need shared test fixtures, put the fixtures into an independent `test-support` module or a higher-level test module rather than creating a cycle just to reuse a small helper.

## 12. Choosing Module Boundaries by Responsibility, Not Class Count

A practical approach is asking:
- **Who owns contracts?** Stable interfaces/value objects belong in an API module or the lowest domain module valid consumers can depend on.
- **Who owns business rules?** Keep in core, never importing adapter DB/HTTP access code.
- **Who owns infrastructure?** Adapters implement interfaces without requiring core to import implementations.
- **Who instantiates concrete objects?** Application/composition root at the outer layer knows which implementations to wire.
- **Who calls whom at runtime?** Runtime dispatch through an interface does not have to mirror compile-time dependency direction.

Do not create a `common` module on impulse whenever two modules call each other. Verify whether they genuinely represent **two units with separate responsibilities and release lifecycles**.

### When to Merge Two Modules Instead of Extracting an API?

Consider merging when:
- Two parts have no stable interface and always change together.
- They have no need for independent building, deployment, or reuse.
- Every public method is really an internal detail of one cohesive component.
- Extracting an API module just to hold a couple of getters makes the graph harder to read.
- Tests constantly pierce boundaries across an artificial abstraction.

Merging removes the **Maven-project-level cycle** between the two parts, though internal package coupling/quality still needs care. Never use merging as an excuse to abandon clean architecture when two genuinely independent responsibilities exist.

### When to Extract an API Module?

Consider extracting when:
- Core and multiple adapters need to share the same contract.
- Multiple implementations exist (in-memory, JDBC, remote gateway).
- Public API has few dependencies and is stable.
- The team wants business core tested independently.
- Adapters change frequently while core should not recompile for concrete implementations.

The smaller and fewer dependencies the API module has, the easier it is to reuse. Avoid letting the API import framework infrastructure (e.g., Spring/JPA annotations) unless intentional and accepted by all consumers.

## 13. Cycles Involving Build Plugins and Parent POMs

Not every cycle is a Java project dependency.

### 13.1. Build Plugin as a Module in the Same Reactor

Suppose:
- `generator-plugin` is a Maven plugin project.
- `business-api` declares this plugin to generate sources.
- `generator-plugin` itself depends on classes from `business-api`.

This can create a cycle during **reactor sorting**, even if `business-api`'s Java code does not import `generator-plugin`. When investigating, check:
- actually instantiated `<build><plugins>`;
- plugin dependencies;
- build extensions;
- reactor artifacts referenced by them.

The typical fix is moving the **shared schema/contract/generator model** down into an independent module so both plugin and consumer use a lower-layer model, or separating the build plugin out of the application reactor with its own version/release lifecycle.

### 13.2. Parent Depending Back on a Child

The parent POM is the right place for `dependencyManagement`/`pluginManagement`; **never declare a project dependency on a child module** just to use child code. Dependencies in a parent's `<dependencies>` can also be inherited by multiple children and create unexpected edges.

**Do not confuse**:
- `<dependencyManagement>` manages child dependency versions yet adds no dependencies automatically.
- `<dependencies>` on a parent can be inherited (per model rules) and affect classpaths/project graphs.
- Importing a BOM built from a submodule inside its own importing parent can cause bootstrap/model resolution problems; that is another cycle to fix by separating BOM/parent responsibilities.

In Maven 4, there are updated guides on subprojects/root discovery, yet the rule **dependency graphs must be acyclic when building projects** remains valid. On specific errors, verify `mvn -version` and version-specific docs.

## 14. Safe Refactoring Roadmap on a Real Project

Do not delete all dependencies indiscriminately at once. Follow a small, reviewable sequence of changes.

### Step 1 — Draw the Graph and State Ownership

List all modules and existing `A -> B` edges. Highlight the **cycle** rather than refactoring the whole repository. For each edge, record which class/interface causes module A to need B.

### Step 2 — Choose the Desired Dependency Direction

Establish a rule, for example:

```text
apps/entrypoints -> business/core -> contracts/api
adapters         -> contracts/api
```

Adapters and core sit at peer dependency levels and **never import each other**. Apps at the outer layer wire both.

### Step 3 — Move Contracts First

Move interfaces/value objects **that do not depend on implementations** into `billing-api`. If a contract carries an infrastructure-specific name, consider giving it a business-oriented name.

Then update core and adapter imports to point to API.

### Step 4 — Remove the `core -> adapter` Edge

Change core code from:

```java
// BOUNDARY VIOLATION — illustrative, not a standalone class
private final InMemoryPaymentAdapter adapter =
        new InMemoryPaymentAdapter();
```

to:

```java
// CLEAN BOUNDARY — illustrative, see complete CheckoutService above
private final PaymentPort paymentPort;
```

In the snippets above, the fields sit inside a class with matching imports; single lines cannot be copied verbatim as standalone `.java` files.

### Step 5 — Let the App Instantiate the Implementation

Move `new InMemoryPaymentAdapter()` into `billing-cli` (composition root) or the application's wiring/DI module.

**Principle:** core never decides which adapter is chosen. Core defines only the contract behavior required.

### Step 6 — Update POM Dependencies

- `billing-core -> billing-api`;
- `billing-adapter-memory -> billing-api`;
- `billing-cli -> billing-core` and `billing-cli -> billing-adapter-memory`;
- **no** `billing-core -> billing-adapter-memory` or vice versa.

Run `mvn validate` to verify the reactor graph is valid **before** waiting for compile/test.

### Step 7 — Test Layers and Test Artifacts

- Core unit tests use a fake port.
- Adapter tests verify the contract.
- Upper-layer integration tests combine core + adapter.
- Run reactor `clean verify`, then launch the real app with the right classpath/packaging.

### Step 8 — Prevent the Cycle from Returning

Use code review and, if needed, dependency rules banning core from depending on adapters. Never let rules live solely in documentation; enforce them via POM reviews, import checks, and CI.

## 15. Which Algorithms Detect Cycles?

The dependency graph has modules as **nodes** and dependency requirements as **directed edges**. A graph **with no cycles** is a DAG (directed acyclic graph), allowing **topological sorting**.

Two common detection methods:
- **Depth-first search (DFS) with recursion stack**: if while visiting a node you encounter a node currently on the active DFS path, a cycle exists. You can reconstruct the path to report the loop.
- **Kahn's algorithm**: repeatedly pick a node with zero remaining prerequisites, remove it, and decrement incident edges. If nodes remain yet none have zero remaining prerequisites, the graph has a cycle.

Example:

```text
billing-api                  -> buildable first
billing-core -> billing-api
billing-adapter -> billing-api
billing-cli -> billing-core, billing-adapter
```

Orienting for sorting: when reading `A -> B` as A **depends on** B, Kahn starts with modules having **no dependency prerequisites**, namely `billing-api`.

A valid path:

```text
billing-api
billing-core
billing-adapter
billing-cli
```

However, core and adapter can swap because there is no edge between them.

If instead you have:

```text
billing-core -> billing-adapter
billing-adapter -> billing-core
```

neither module in the pair can be chosen next after clearing other prerequisites. That is the mathematical root cause of the Maven reactor cycle error.

**You do not have to implement the algorithm yourself** to use Maven; Maven constructs the project dependency graph. This section explains why changing XML order or adding threads cannot fix a cyclic graph.

## 16. Running in Multi-Module CI

A pipeline can run:

```bash
mvn -B -ntp clean verify
```

to check the entire reactor. Before merging a PR modifying dependencies, ensure:
1. All POMs parse and module paths are valid.
2. Reactor has no cyclic references.
3. API modules do not depend on adapters or applications.
4. Building from a **clean checkout** succeeds without relying on previously `install`ed JARs.
5. Test reports accurately reflect each module's tests.
6. Never "fix" by skipping tests or building only part of the reactor.

### Selecting One Module with Prerequisites

Once acyclic:

```bash
mvn -B -ntp -pl :billing-cli -am clean verify
```

`-pl :billing-cli` selects the app by `artifactId`; `-am` builds reactor modules the app depends on. This validates a valid slice, **without replacing a full reactor build** before release.

### Checking Impact When Changing the API

```bash
mvn -B -ntp -pl :billing-api -amd test
```

`-amd` selects dependents of API in the reactor, testing modules that use API. In large applications, modules depending across multiple layers also join the build.

`-am` and `-amd` are project selection tools **once the graph can be built validly**; they are not tools to break cycles.

### Beware Artifacts Previously `install`ed

If a module compiles standalone on a developer's machine while CI root fails with a cycle, the developer may be resolving a **stale artifact in the local repository** instead of the edited module in the reactor. Trust a clean-checkout build over a run that works only with cache.

There is no need to wipe all of `.m2` to prove a cycle; inspect the POM graph directly and re-run from the root reactor.

## 17. Common Errors and Resolutions

| Symptom | Likely Cause | Proper Resolution |
| --- | --- | --- |
| `The projects in the reactor contain a cyclic reference` | Cycle across project/plugin/extension relationships | Inspect GAV/edges in error; refactor graph |
| Core needs implementation, implementation needs core | Inverted business/infrastructure boundary | Move port/contract to API; composition root wires adapter |
| Reordered `<modules>` yet error persists | XML order does not remove dependency edges | Fix `<dependencies>` and imports |
| Changed scope to `test` yet still errors | Direct dependency still forms a reactor edge or coupled tests | Use fakes/higher-level test module |
| Changed scope to `provided` causing missing runtime class | Altered classpath instead of refactoring | Restore proper scope; fix coupling |
| Set `optional`/exclusions yet cycle remains | Affects transitivity; does not remove direct dependency | Split/invert direction directly |
| Moving dependency to `<dependencyManagement>` broke compile | Management grants no classpath | Declare actual dependency after refactoring |
| `dependency:tree` at root fails to run | Reactor failed before goal | Read POMs/error first; run tree after fixing |
| App cannot import API | Missing GAV dependency or wrong scope | Declare dependency in consuming module |
| Core test importing adapter causes cycle | Test fixture placed on wrong side of architecture | Use fake port or integration-test module |
| Shared API depends on adapter | API polluted by implementation | Move infrastructure types to adapter |
| `ClassNotFoundException` running CLI | Java classpath missing module JAR | Pass full `java -cp` modules or runnable distribution |
| `mvn -N` succeeds yet root fails | Bypassed module collection | Fix cycle in full reactor |
| `mvn install` of old module masks error | Using stale local artifact | Check clean reactor and exact POM GAVs |
| Mistook `pluginManagement` for dependency | Managed-only does not instantiate plugin | Check instantiated plugins and dependency relations |
| Parent BOM depends on importing child | Cyclic POM bootstrap/model resolution | Separate BOM/parent from children needing it |
| Multi-threaded build still stuck | Parallelism cannot solve logical cycles | Eliminate cycle before tuning performance |
| Release artifact green yet API hard to evolve | Module boundary depends on implementation | Check dependency direction and API contracts |
| Unclear graph arrow direction | Confused "A uses B" with "B needs A" | Follow convention: `A -> B` means A depends on B, B builds before A |
| Renamed packages yet cycle remains | POM dependencies remain bidirectional | Fix both imports and Maven POMs |
| Dumped modules into `common` making coupling worse | Shared module became a "god module" | Extract stable contracts with clear ownership |

### Compact Debug Checklist

1. Read the **first cyclic-reference error**, noting full module GAVs.
2. Draw all actual direct dependency/plugin/extension edges.
3. Find the shortest cycle and the feature pulled across the boundary.
4. Choose **API extraction**, **inversion**, **integration-test module**, or **merging cohesive modules**.
5. Update Java imports and POM dependencies together.
6. Run `mvn validate` from root to confirm valid topological sorting.
7. Run `mvn clean verify` to verify classes/tests.
8. Run the actual app/integration tests and inspect outputs.
9. Run `dependency:tree` once the reactor is valid to inspect remaining graphs.
10. Add review/CI checks so cycles do not return.

## 18. Questions and Exercises

### Exercise 1 — Direct Cycle Detection

Given graph `A -> B`, `B -> A`, how many valid topological orders exist?

**Answer:** None; each module requires the other to build first.

### Exercise 2 — Three-Module Cycle Detection

Given `web -> service`, `service -> persistence`, `persistence -> web`. Can reordering `<modules>` fix it?

**Answer:** No. At least one dependency edge and its corresponding code responsibility must change.

### Exercise 3 — Does Management Create a Dependency?

Parent has `<dependencyManagement>` for `billing-api`, yet child omits `<dependency>`. Can the child automatically import `PaymentPort`?

**Answer:** No; `dependencyManagement` manages versions when a dependency is declared and does not grant a classpath by itself.

### Exercise 4 — Should Core Instantiate `new` Adapter?

If `CheckoutService` directly calls `new InMemoryPaymentAdapter()`, what are the drawbacks?

**Answer:** Core must know the implementation and needs a compile dependency on adapter; if adapter also needs business types, a cycle forms, swapping adapters is hard, and core tests become tied to infrastructure.

### Exercise 5 — Fixing with a Port Interface

In the example, which module owns `PaymentPort`? Which modules compile-depend on API?

**Answer:** `billing-api` owns it. `billing-core` and `billing-adapter-memory` have direct dependencies on API; CLI receives API transitively through them unless importing API directly.

### Exercise 6 — Test Design

Core unit tests need to simulate payment. Why is a fake `PaymentPort` lambda better than adding a test dependency on the real adapter?

**Answer:** Unit tests stay infrastructure-independent, verify business rules fast, and avoid creating a reverse dependency edge between modules.

### Exercise 7 — Missing `Main-Class`

POM `billing-cli` has `jar` packaging, yet `java -jar ...` reports missing main manifest attribute. Does the reactor still have a cycle?

**Answer:** No. The reactor may have built cleanly; the launch failure comes from JAR/manifest/classpath setup, not a dependency cycle.

### Exercise 8 — Hiding Errors with `-N`

`mvn -N validate` succeeds at parent, while `mvn clean verify` at root fails cyclic. Is the project fixed?

**Answer:** No. `-N` validates only root and does not prove the full reactor graph is acyclic.

### Exercise 9 — Cycle Through Test Scope

Core has a test dependency on adapter; adapter has a compile dependency on core. Why doesn't changing `compile` to `test` help?

**Answer:** The project dependency edge still exists and test code remains coupled; extract fixtures or use a fake port / integration-test module.

### Exercise 10 — Choosing the Change Strategy

Two modules A and B always deploy together, lack a stable API, and call each other everywhere. Should you immediately extract a `common` module?

**Suggested answer:** Not necessarily. Consider merging into one cohesive module first, or defining proper boundaries before extracting abstractions.

## 19. Checklist Before Merging Multi-Module Changes

- [ ] Root aggregator declares the right modules and `pom` packaging.
- [ ] No project/module dependency cycles exist in the full reactor.
- [ ] Distinguished actual dependencies from `dependencyManagement`/`pluginManagement`.
- [ ] Core does not import concrete adapters if architecture requires infrastructure independence.
- [ ] API/contract modules do not depend on implementations or applications.
- [ ] App/composition root wires concrete implementations and core via interfaces.
- [ ] Unit tests in core use appropriate fakes/mocks without creating dependency cycles to share fixtures.
- [ ] If an integration-test module exists, it depends downward on core/adapters, never upward.
- [ ] Child POMs use exact GAVs, scopes, and parent inheritance.
- [ ] Did not use `<modules>` order, `optional`, `exclusions`, `-N`, `-pl`, or cached artifacts to mask a cycle.
- [ ] Ran `mvn validate` from root on a full module checkout.
- [ ] Ran `mvn clean verify` from root in clean CI.
- [ ] Read test reports and ran the app with the right runtime classpath.
- [ ] Verified reactor build order rather than guessing from XML order.
- [ ] Used `dependency:tree` only when the graph is buildable, not expecting it to run past graph failures.
- [ ] Module splitting scope is sensible; no "god common module" created.
- [ ] Checked build plugins/extensions/BOMs as well if mentioned in errors.
- [ ] Documented intended dependency direction for team review.

**Summary:** Dependency cycles in the Maven reactor are a **dependency graph** problem, not poor `<modules>` ordering. Maven cannot topologically sort `A -> B -> A`. The lasting fix is **changing architectural boundaries**: extract a small contract, make core depend on the abstraction, keep implementations in adapters, and wire in the application; or **merge** two modules if the split boundary was artificial. Once acyclic, `mvn validate`, `mvn clean verify`, test reports, and runtime execution confirm the refactor truly works.

## Official Apache Maven Documentation

- [Maven — Guide to Working with Multiple Modules (Reactor Sorting)](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven — Introduction to the POM: inheritance and aggregation](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Maven Dependency Plugin — dependency:tree 3.11.0](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Maven Dependency Plugin — dependency tree output formats](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html)
- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven — Guide to Multiple Subprojects (Maven 4)](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html)
