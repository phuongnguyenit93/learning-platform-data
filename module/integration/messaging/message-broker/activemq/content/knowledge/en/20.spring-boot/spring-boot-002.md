# Managing Dependency Versions and Avoiding Mixing javax.jms with jakarta.jms

> **Chapter:** Spring Boot  
> **Context:** Integrating Apache ActiveMQ Classic or ActiveMQ Artemis with Spring JMS in Java applications. This article focuses solely on **API compatibility, starters, client libraries, and dependency management**, without repeating queue/topic fundamentals, ACK, DLQ, or broker installation guides. Examples reference **Spring Boot 2.7.18** and **3.3.5** for analysis; they are **not assumed to be the latest, still supported, or production-safe versions at the time of reading**.

## 1. Typical failure: the application builds, yet fails to create a JMS consumer

A team upgrades an application from Spring Boot 2 to Spring Boot 3. They keep a library containing `javax.jms.ConnectionFactory` and add the new `spring-boot-starter-activemq` dependency. The build may fail at compile time, or the application may fail when initializing JMS beans because Spring Framework 6 looks for `jakarta.jms.ConnectionFactory`.

The two `ConnectionFactory` types are **not the same Java type**:

```text
javax.jms.ConnectionFactory
jakarta.jms.ConnectionFactory

Simple class name is identical: ConnectionFactory.
Fully-qualified class name differs: javax.jms.* != jakarta.jms.*.
The JVM cannot auto-cast or treat them as the same interface.
```

If both API JARs are present on the classpath, they **can coexist under two distinct packages** without necessarily causing Java duplicate-class errors. The problem is **whether the provider object, Spring JMS, and application code use the same namespace**. An object implementing `javax.jms.ConnectionFactory` does not automatically implement `jakarta.jms.ConnectionFactory`.

### Learning objectives

After this article, you will be able to:

- Select the right **JMS API line** for the Spring Boot/Spring Framework version in use.
- Manage versions with **Spring Boot dependency management/BOM**, avoiding manual mixing of starter, Spring JMS, and ActiveMQ client versions.
- Distinguish **ActiveMQ Classic** dependencies from **Artemis**, and distinguish the **Java client API** from the broker wire protocol.
- Inspect Maven/Gradle dependency trees, examine actual classes inside JARs, and identify `javax`/`jakarta` mismatches.
- Migrate Boot 2 code to Boot 3 in a verified manner using compile tests and integration tests against a real broker.

## 2. Version decision matrix: framework first, client second

| Application line | Spring Framework | JMS namespace used by Spring JMS | Minimum platform Java | Client to choose |
|---|---|---|---|---|
| **Spring Boot 2.7.x** | Spring Framework 5.3.x | **`javax.jms.*`** | Java 8 for Boot 2.7 line, subject to accompanying dependency constraints | JMS provider/classes implementing **`javax.jms`** |
| **Spring Boot 3.x** | Spring Framework 6.x | **`jakarta.jms.*`** | **Java 17** | JMS provider/classes implementing **`jakarta.jms`** |
| **Spring Boot 4.x and newer branches** | Varies by specific release | Follows the Spring JMS/BOM of the active release; do not infer from 3.x examples | Check release notes | Use starter/client confirmed compatible by the BOM and vendor |

**Proper decision order:** pick an organization-supported Spring Boot version → confirm the corresponding Spring Framework/JMS API → choose the Classic or Artemis **starter** → let the BOM manage transitive component versions → verify the client connects to the running broker version.

Do not start with the question "our Classic broker is 5.x, so use `javax.jms`." The **broker process** and the **JMS namespace inside the application JVM** sit at two separate layers.

### 2.1 Why moving from `javax` to `jakarta` is a major change

Spring Boot 2 uses Spring Framework 5, where Spring JMS interacts with the legacy Java EE/JMS namespace. Spring Boot 3 uses Spring Framework 6 and the **Jakarta Messaging** namespace. Familiar methods like `createConnection()`, `createSession()`, `send()`, and `receive()` may look identical, yet their bytecode signatures reference **different classes**.

Example:

```java
// For Spring Boot 2 / Spring JMS 5:
import javax.jms.ConnectionFactory;
import javax.jms.Message;
import javax.jms.TextMessage;

// For Spring Boot 3 / Spring JMS 6:
import jakarta.jms.ConnectionFactory;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
```

This is not merely an IDE import issue. A third-party library **already compiled** against `javax.jms` does not change its binary signature when you edit imports in the main application.

### 2.2 Maven artifact naming trap: groupId `jakarta.jms` does not guarantee package `jakarta.jms`

The Maven coordinate name and the actual package inside class files **are not synonymous**. During the Jakarta EE 8 transition:

| API artifact (illustrative) | Class package in JAR | Where does it fit? |
|---|---|---|
| `javax.jms:javax.jms-api:2.0.1` | `javax/jms/...` | Legacy JMS line |
| `jakarta.jms:jakarta.jms-api:2.0.x` | **`javax/jms/...`** | Jakarta Messaging 2.0 from the transition era still using the `javax` namespace |
| `jakarta.jms:jakarta.jms-api:3.x` | **`jakarta/jms/...`** | Spring JMS 6 / Boot 3 and matching Jakarta clients |

Therefore, **do not conclude "seeing `jakarta.jms-api` in `mvn dependency:tree` means we are already on the Jakarta namespace."** Check the **version and actual packages**. Conversely, do not write a rule banning every artifact with groupId `jakarta.jms` in a Boot 2 project, because a 2.0.x release may be the very `javax.jms` API selected by legacy dependency management.

## 3. Two ActiveMQ products, four easily confused dependency groups

**ActiveMQ Classic** and **ActiveMQ Artemis** both have brokers, clients, and related APIs, but starters/clients are not interchangeable just because both product names contain "ActiveMQ."

| Target broker / client | Spring Boot 2.7.x, JMS `javax` | Spring Boot 3.x, JMS `jakarta` |
|---|---|---|
| **ActiveMQ Classic** | `spring-boot-starter-activemq` with Classic JMS client **`activemq-client`** selected by corresponding dependency management | `spring-boot-starter-activemq` with Classic client variant **`activemq-client-jakarta`** when supported by the Spring Boot release |
| **ActiveMQ Artemis** | `spring-boot-starter-artemis` with JMS client like **`artemis-jms-client`** | `spring-boot-starter-artemis` with Jakarta JMS client, typically **`artemis-jakarta-client`** |

This is a **conceptual relationship for identifying clients**, not an instruction to add all of the above artifacts to `pom.xml`. In a normal application, pick **one broker starter** and let the starter/BOM pull in the right client. If you have a use case connecting to multiple brokers simultaneously, you need **explicitly named `ConnectionFactory` beans**, separate `JmsTemplate`/`JmsListenerContainerFactory` mappings, and verified routing; that is not the default auto-configuration.

### 3.1 API compatibility does not mean wire compatibility

```mermaid
flowchart LR
    A["Spring Boot 3<br/>Spring JMS 6<br/>jakarta.jms API"] --> C["Classic Jakarta JMS client"]
    C -->|"OpenWire"| B[("ActiveMQ Classic broker")]
    A --> D["Artemis Jakarta JMS client"]
    D -->|"Artemis Core or supported protocol"| E[("Artemis broker")]
```

- **`javax.jms` vs. `jakarta.jms`**: the **class/interface contract inside the application JVM**.
- **OpenWire, Artemis Core, AMQP…**: the **wire contract**, depending on client and broker.
- **Broker version**: determines features, stores, transports, and actual compatibility.

A Classic broker can talk to a Classic Jakarta client over OpenWire if **both specific versions** are compatible. You do not have to replace the broker solely because the Spring app changed namespaces; however, you **cannot** use the Artemis Jakarta client to connect to an OpenWire-only Classic endpoint just because both implement `jakarta.jms.ConnectionFactory`.

**Do not confuse** Classic's `activemq-client-jakarta` artifact with Artemis's `artemis-jakarta-client`: sharing the same API namespace **does not** make protocol/connection URLs or broker semantics compatible.

## 4. Maven: let Spring Boot manage one consistent set of versions

### 4.1 Spring Boot 3 + ActiveMQ Classic project

**Illustrative** Maven example using Boot **3.3.5** and Java **17**. This provides a clear Jakarta API baseline and is **not a recommendation to use this exact older version as-is in production**.

`pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.5</version>
        <relativePath/>
    </parent>

    <groupId>lab</groupId>
    <artifactId>boot-jms-namespace-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <!-- Spring JMS + ActiveMQ Classic client managed by Boot. -->
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-activemq</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why are there no explicit versions on `spring-jms`, `jakarta.jms-api`, or the Classic client?** `spring-boot-starter-parent` uses Spring Boot dependency management to bring these components into a verified version set. When upgrading for security vulnerabilities, prefer **upgrading the whole appropriate Spring Boot release/BOM** and running regression tests, rather than arbitrarily overriding a single client constrained by transitive dependencies.

If your organization **does not inherit** from `spring-boot-starter-parent` because of an internal parent POM, import `spring-boot-dependencies` as a BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.3.5</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

**Do not add both the parent and the BOM simultaneously just "to be safer."** They are two alternative version management options depending on build structure. When using a BOM import, you must still configure appropriate Maven plugins (compiler, packaging, tests…) because the BOM **does not automatically provide all plugin management from the Boot parent**.

### 4.2 Using Artemis instead of Classic

In `<dependencies>` of the Boot 3 example, swap **one** starter:

```xml
<!-- REPLACE starter-activemq; do not add both in parallel. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-artemis</artifactId>
</dependency>
```

The Artemis starter and Jakarta client pair with `spring.artemis.*` configuration, **not** `spring.activemq.*`. Use an appropriate Artemis Core/acceptor endpoint. If the broker rejects the connection, do not fix it by adding `activemq-client` or both starters; inspect protocol, listener, auth, and the dependency tree first.

### 4.3 Boot 2.7.x projects do not use the same client binary

An application still on Boot 2.7.18 can also declare `spring-boot-starter-activemq` **without an explicit version**, yet its dependency management and source code use Spring JMS 5.3.x with **`javax.jms`**:

```xml
<!-- This is the changing section in a Boot 2.7.18 POM;
     DO NOT copy into a Boot 3 POM. -->
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>2.7.18</version>
    <relativePath/>
</parent>
```

On this line, **`javax.jms.ConnectionFactory` is correct**. Forcing `jakarta.jms-api:3.x` or `activemq-client-jakarta` into Boot 2 **does not upgrade Spring JMS 5 to Jakarta**; it creates two mismatched type worlds. Boot 2.7 is an older line; in real operations, consider the support and security status of the entire stack rather than leaving it untouched indefinitely just because it still runs.

## 5. Gradle: the same dependency management principles

Example `build.gradle` for **Boot 3.3.5 + Classic**:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
    id 'io.spring.dependency-management' version '1.1.6'
}

group = 'lab'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-activemq'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Gradle offers multiple ways to consume a BOM (the dependency-management plugin or native `platform`); the example above uses **one consistent approach**. If a project already uses Spring Boot dependency management, do not add another BOM at a different version and override individual JMS modules without verifying via the dependency graph.

To use Artemis in this same example, **replace** the dependency:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-artemis'
```

Do not separately pin `org.apache.activemq:activemq-client-jakarta`, `artemis-jakarta-client`, or `jakarta.jms-api` unless there is a specific compatibility/security reason, a verified version, and integration tests. Patching a single library may require a **controlled override**, but it must never silently shift the namespace or introduce two providers implementing identically named classes at runtime.

## 6. Spring Boot 3 Lab: proving Jakarta types and real send/receive

The lab uses the **Boot 3.3.5 + Classic Maven POM** from section `4.1`, Java 17, and an **ActiveMQ Classic** broker listening for OpenWire on `tcp://127.0.0.1:61616`. Do not use an embedded broker so the lesson is not cluttered with broker/server dependencies. Test queue name: `lab.boot.namespace.queue`; ensure the account has send/consume permissions.

### 6.1 `application.yml` configuration

`src/main/resources/application.yml`:

```yaml
spring:
  activemq:
    broker-url: tcp://127.0.0.1:61616
  jms:
    pub-sub-domain: false
```

This is a **Classic** configuration, not for Artemis. If the broker requires login, supply `spring.activemq.user` and `spring.activemq.password` via **appropriate secret/environment variable configuration**; never commit real passwords to source control. A broker running in another Docker/container must use the hostname/port matching your network topology.

### 6.2 Complete Java code

`src/main/java/lab/bootcompat/BootJmsCompatibilityApp.java`:

```java
package lab.bootcompat;

import jakarta.jms.ConnectionFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.jms.annotation.EnableJms;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.stereotype.Component;

@SpringBootApplication
@EnableJms
public class BootJmsCompatibilityApp {
    public static void main(String[] args) {
        SpringApplication.run(BootJmsCompatibilityApp.class, args);
    }

    @Bean
    ApplicationRunner sendOne(
            ConnectionFactory connectionFactory,
            JmsTemplate jmsTemplate) {
        return args -> {
            System.out.println("Expected JMS API: jakarta.jms");
            System.out.println("Provider implementation: "
                    + connectionFactory.getClass().getName());
            jmsTemplate.convertAndSend(
                    "lab.boot.namespace.queue", "message-from-boot-3");
        };
    }
}

@Component
class DemoQueueConsumer {
    @JmsListener(destination = "lab.boot.namespace.queue")
    public void receive(String body) {
        System.out.println("JMS RECEIVED: " + body);
    }
}
```

`JmsTemplate` and `@JmsListener` remain in package `org.springframework.jms`; **only the JMS API imports switch namespaces**. Declaring the bean method's `ConnectionFactory` parameter as `jakarta.jms.ConnectionFactory` is a type check right at **compile and wiring time**, not just a log printout.

`@EnableJms` enables `@JmsListener` method detection. With `spring.jms.pub-sub-domain=false`, the consumer works with a **queue** by default; do not assume it is a durable topic subscriber. The lab sends only plain strings without `ObjectMessage` or database transactions; those two topics are outside the scope of demonstrating namespaces.

Run using:

```bash
mvn clean package
mvn spring-boot:run
```

Expected output in an environment with matching dependencies and a running broker:

```text
Expected JMS API: jakarta.jms
Provider implementation: ...
JMS RECEIVED: message-from-boot-3
```

The exact provider class name may vary across implementations/pools/wrappers; **do not assert against a single hardcoded class name**. What matters is proving that the application compiles against `jakarta.jms.ConnectionFactory` and the listener receives the message from the broker. If the broker disconnects or lacks permissions, the runtime error is **transport/auth**, which does not mean the namespace is wrong.

### 6.3 Switching the lab to Artemis in a controlled way

Keep **all Java code**, since it uses the shared Jakarta API, but change the Maven starter to `spring-boot-starter-artemis` (`4.2`) and update `application.yml`:

```yaml
spring:
  artemis:
    mode: native
    broker-url: tcp://127.0.0.1:61616
  jms:
    pub-sub-domain: false
```

You need an Artemis broker with a **Core acceptor** at this endpoint, appropriate security, and supported or preconfigured queue/address routing. `mode: native` means using an **external broker**, not embedded Artemis. Using the same port number 61616 **does not prove** Classic and Artemis speak the same protocol: the client/artifact and target broker must match.

**Do not put both `spring.activemq.*` and `spring.artemis.*` configurations in the same application and expect Spring to automatically pick the right broker from the URL.** Auto-configuration depends on classpath/starter/bean conditions; if multiple brokers are needed, create explicit configurations.

## 7. Checklist for upgrading Boot 2 → Boot 3 without mixing the two APIs

### 7.1 Migration sequence

1. **Lock the baseline:** record Boot, Spring Framework, Java, starter, Classic/Artemis client, and broker versions along with pre-upgrade smoke test results.
2. **Upgrade the JDK appropriately:** Boot 3 requires **Java 17+**; verify compiler plugins and CI/container runtimes.
3. **Update parent/BOM together:** move the entire application to an approved Boot 3.x release; do not bump `spring-jms` alone on Boot 2.
4. **Keep one broker-appropriate starter:** Classic → `spring-boot-starter-activemq`, Artemis → `spring-boot-starter-artemis`.
5. **Update JMS imports:** `javax.jms.*` → `jakarta.jms.*` across application code, JMS DTO adapters, factory configs, tests, and extension points.
6. **Upgrade third-party JMS integration libraries:** any custom library/plugin/container factory compiled against `javax` needs a **Jakarta-compatible** release; if unavailable, replace it or wrap an isolated adapter.
7. **Audit the runtime dependency graph:** remove duplicate-namespace clients/APIs, inspecting actual classes inside JARs rather than inferring from artifact names alone.
8. **Verify at runtime:** start the context, inject the Jakarta ConnectionFactory, create producer and listener, and test transactions/selectors/durable consumers if the app uses them.
9. **Run business regression tests:** redelivery/DLQ, auth, throughput, SSL, reconnect, and message schemas—even though JMS syntax looks nearly identical.
10. **Deploy with rollback:** monitor for `ClassNotFoundException`, `NoSuchBeanDefinitionException`, redelivery, backlog, and consumption rates after the upgrade.

### 7.2 Key import diff

```diff
-import javax.jms.ConnectionFactory;
-import javax.jms.Message;
-import javax.jms.Session;
-import javax.jms.TextMessage;
+import jakarta.jms.ConnectionFactory;
+import jakarta.jms.Message;
+import jakarta.jms.Session;
+import jakarta.jms.TextMessage;

 import org.springframework.jms.core.JmsTemplate;
 import org.springframework.jms.annotation.JmsListener;
```

**Do not rename** `org.springframework.jms.*` to `jakarta.springframework.jms.*`: no such namespace shift exists. Other Javax imports (Servlet, Persistence, Validation, Transaction API…) have their own migration plans, yet you must **not blindly search-and-replace every `javax.` string**; each library and namespace must be mapped accurately.

### 7.3 A library using `javax.jms` cannot be fixed by just "excluding the API JAR"

Suppose a legacy library exposes:

```java
// Binary signature already compiled into the library:
public void register(javax.jms.ConnectionFactory factory);
```

You add `jakarta.jms-api:3.1.0` and exclude `javax.jms-api` from runtime. The library's method still requires **class `javax.jms.ConnectionFactory`** in its bytecode; Java does not rewrite signatures automatically. Consequences may include `NoClassDefFoundError`, `ClassNotFoundException`, `NoSuchMethodError`, or wiring failing to find a compatible bean.

The proper solution is to **upgrade the library to a Jakarta version**, replace it, or design a **bridge at another boundary** (such as passing DTOs over AMQP/HTTP/message broker rather than casting JMS interfaces across namespaces). A Java cast, a random exclusion, or editing imports only in the application module is not a binary migration.

## 8. Inspecting the dependency tree before startup

### 8.1 Maven

Run inside the application project (the commands below are instructions for the learner, not results executed during authoring):

```bash
mvn dependency:tree
mvn dependency:tree -Dverbose
mvn help:effective-pom
```

Look for relevant artifacts:

```text
org.springframework:spring-jms
org.springframework.boot:spring-boot-starter-activemq
org.springframework.boot:spring-boot-starter-artemis
org.apache.activemq:activemq-client
org.apache.activemq:activemq-client-jakarta
org.apache.activemq:artemis-jms-client
org.apache.activemq:artemis-jakarta-client
javax.jms:javax.jms-api
jakarta.jms:jakarta.jms-api
```

**Expected for Boot 3 + Classic:** Spring 6 generation `spring-jms`, the Jakarta variant of the Classic provider, and matching Jakarta Messaging API 3.x. **Expected for Boot 3 + Artemis:** Spring 6 generation and matching Artemis Jakarta client. The presence of an older JAR must be investigated via **the dependency path bringing it in** and its actual class contents, not by blindly deleting every artifact with "javax" in its name.

To inspect which classes an API JAR contains, run `jar tf` on the **identified JAR path**:

```bash
# Replace the example path with the real JAR location in the Maven/Gradle cache.
jar tf "/path/to/api.jar"
```

Look for `javax/jms/ConnectionFactory.class` **or** `jakarta/jms/ConnectionFactory.class`. This resolves the `jakarta.jms-api:2.0.x` trap where the coordinates say Jakarta but the package is javax.

### 8.2 Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-jms --configuration runtimeClasspath
./gradlew dependencyInsight --dependency activemq-client --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.jms-api --configuration runtimeClasspath
```

On Windows, replace `./gradlew` with `.\gradlew.bat`. `dependencyInsight` shows why a module and version were chosen, especially with transitive dependencies, constraints, or dependency management. Check both **compileClasspath and runtimeClasspath** if errors appear only at runtime and not at compile time.

### 8.3 A healthy dependency tree vs. a suspicious one

```text
# Illustrates desired relationships, not exact Maven output.
Boot 3.x
 └─ spring-boot-starter-activemq
      ├─ spring-jms 6.x  → jakarta.jms API
      └─ Jakarta-compatible Classic client

# Needs investigation when both worlds are present:
Boot 3.x
 ├─ spring-jms 6.x                  (jakarta.jms)
 ├─ activemq-client-jakarta        (Jakarta client)
 └─ third-party-legacy-jms-library
      └─ activemq-client (javax JMS implementation)
```

The second tree does not guarantee an immediate crash, but risks **duplicate provider class names**, miswiring, and a library that only understands `javax.jms`. Use the dependency tree to remove the exact **source** pulling in the wrong dependency rather than adding broad project-wide exclusions and skipping regression tests.

## 9. Common errors and how to isolate them

| Symptom | Likely cause to check | How to verify |
|---|---|---|
| `package javax.jms does not exist` when building Boot 3 | Code still imports legacy namespace while only Jakarta API is present | Update imports and compatible libraries; check compileClasspath |
| `package jakarta.jms does not exist` in Boot 2 | New imports used while starter/client remain on Spring JMS 5 | Keep javax on Boot 2 or upgrade the entire stack |
| `No qualifying bean of type jakarta.jms.ConnectionFactory` | Provider created for javax API, missing/wrong starter, or bean condition mismatch | Check actual factory type, BOM, starter, and auto-config conditions |
| `NoClassDefFoundError: javax/jms/...` on Boot 3 | Legacy binary still references javax classes | Find which dependency pulls the legacy library; upgrade rather than just excluding |
| `ClassCastException` when casting provider | Object does not implement the target namespace's interface | Check `implements` on the class, namespace, and client version |
| `NoSuchMethodError` after swapping a JAR directly | Binary API or transitive dependency mismatch | Inspect resolved versions, remove uncontrolled overrides |
| Compiles successfully, broker connection fails | Wrong protocol/port/auth, incompatible broker version | Confirm Classic OpenWire vs. Artemis Core, listener, and broker logs |
| Context contains two `ConnectionFactory` beans | Two starters/clients/configurations or manually created provider bean | Choose one starter or configure multiple factories with clear qualifiers |
| Listener does not receive even though send succeeded | Wrong destination, queue/topic mode, `@EnableJms`, ACL, or transaction | Check messages on broker, listener factory, and JMS config |
| Boot 2→3 runs but fails at runtime in another module | Third-party starter not migrated to Java EE/Jakarta or dependency shadowing | Upgrade all starter versions and run integration regressions |

### 9.1 Four questions to answer before trying to fix dependencies

1. **Which version is Spring JMS on?** Each Boot/Spring line defines the corresponding JMS namespace.
2. **Which interface does the runtime `ConnectionFactory` implement?** Do not infer from bean or broker names.
3. **Who is pulling the wrong client/API JAR onto the classpath?** Use `dependency:tree` or `dependencyInsight`.
4. **Which layer is failing: Java types, Spring wiring, or network?** The three failure types require three different fixes.

## 10. Disciplined version management in multi-module projects

An application consisting of `api`, `messaging-adapter`, `worker`, and `shared-domain` can easily drift in versions when individual modules declare Spring/ActiveMQ clients on their own. Rules:

- **Single source of version management:** a shared parent/BOM for the application, with an upgrade schedule and compatibility tests. Library modules must not pin Spring JMS/clients to a different major version.
- **Clear module boundaries:** `shared-domain` holds plain Java DTOs only and does not expose `javax.jms.Message` or `jakarta.jms.Message` in its public API if reused across application generations.
- **One environment-appropriate client provider:** Classic and Artemis libraries are not interchangeable at runtime based solely on JMS interface names.
- **Controlled dependency locking:** dependency locking or artifact management ensures reproducible builds; updates must go through a reviewed and tested version-set change.
- **No arbitrary exclusions to force versions:** exclusions are only valid when you know why a dependency is unneeded and have regression tests proving it.

### 10.1 CI enforcement: blocking accidental legacy Classic clients in Boot 3

For applications **using only Boot 3 + Classic JMS**, you can configure a Maven Enforcer rule **tailored specifically to this system** to catch an older client pulled in accidentally. Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>guard-legacy-jms-client</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <bannedDependencies>
                        <excludes>
                            <exclude>org.apache.activemq:activemq-client</exclude>
                            <exclude>org.apache.activemq:artemis-jms-client</exclude>
                        </excludes>
                    </bannedDependencies>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

Place this snippet under `<build><plugins>…</plugins></build>` in the POM **after verifying** the application does not need those artifacts for other functionality. For Boot 2 applications, the rule **must be inverted for that specific stack** rather than copied verbatim. Enforcer is only a **build guardrail**, not a substitute for binary compatibility checks or integration tests; a javax library may live under a different artifact name.

### 10.2 Review workflow for security update requests

1. Confirm whether the advisory applies to the **client**, **broker**, **Spring Framework**, or a specific transitive library; do not confuse a broker CVE with the Java API version.
2. Identify the organization-supported Spring Boot patch/BOM release and review its dependency management changes.
3. If a temporary override is unavoidable, place the version in **one place**, document the reason and removal deadline, and run compile/startup/integration tests against the **actual broker**.
4. Inspect the resolved dependency tree and verify no legacy cross-namespace client appeared.
5. Re-evaluate TLS/auth, failover, listener transactions, and redelivery because changing clients can alter runtime behavior even when Java code still compiles.

Never use `+`, `LATEST`, or unconstrained version ranges in production builds to pull the latest library automatically: it makes builds non-reproducible and can silently switch providers.

## 11. Pre-release verification matrix

| Test | Spring Boot 2 + javax JMS | Spring Boot 3 + Jakarta JMS |
|---|---|---|
| **T1 — API compile** | `javax.jms.ConnectionFactory` compiles | `jakarta.jms.ConnectionFactory` compiles |
| **T2 — Dependency graph** | Spring JMS 5.x + `javax` client, no forced Jakarta 3.x API | Spring JMS 6.x + `jakarta` client, no legacy javax client |
| **T3 — Spring context** | `JmsTemplate` and listener factory inject legacy provider type | `JmsTemplate` and listener factory inject Jakarta provider type |
| **T4 — Send/receive smoke** | Send/receive on matching lab broker and destination | Send/receive on matching lab broker and destination |
| **T5 — Broker compatibility** | Classic/Artemis protocol and client verified | Classic Jakarta/Artemis Jakarta client compatible with real broker |
| **T6 — Existing JMS features** | Baseline queue/topic/selector/transaction behavior | Corresponding post-migration regression |
| **T7 — Startup with extra libraries** | Not skewed by a new Jakarta library altering the factory | Not skewed by legacy `javax.jms` altering the provider |
| **T8 — Reproducible build** | Locked BOM, no scattered overrides | Locked BOM, dependencyInsight/tree accounted for |
| **T9 — Runtime diagnostics** | Logs/metrics identify ConnectionFactory and broker endpoint | Logs/metrics identify ConnectionFactory and broker endpoint |
| **T10 — Failure path** | Broker off, bad credentials, reconnect handled | Network/auth errors isolated from namespace errors |

**Most important test:** start an application context with a `ConnectionFactory` in the **right namespace**, send a `TextMessage` to a test queue, and receive it via `@JmsListener`. Passing on a Classic broker does not substitute for testing Artemis; each provider and transport has its own dependency graph.

## 12. Self-assessment questions and scenarios

1. Why do both interfaces share the name `ConnectionFactory`, yet Spring JMS 6 cannot inject an object implementing only `javax.jms.ConnectionFactory`?
2. A Boot 2.7 project has `jakarta.jms:jakarta.jms-api:2.0.x`. Should you conclude it already uses `jakarta.jms` and switch all imports? Describe how to verify accurately.
3. Why is adding `jakarta.jms-api:3.1.x` to a Boot 2 application insufficient to upgrade Spring JMS?
4. Distinguish `activemq-client-jakarta` from `artemis-jakarta-client` in terms of broker/protocol even though both use the Jakarta JMS API.
5. When moving from Boot 2 to Boot 3, which imports in `JmsTemplate`/`@JmsListener` code stay the same, and which change?
6. Why can a build succeed without errors yet throw `NoClassDefFoundError: javax/jms/Message` when loading a legacy library?
7. You discover both `spring-boot-starter-activemq` and `spring-boot-starter-artemis` on `runtimeClasspath`. What must you investigate before removing one?
8. Why can overriding a single Spring JMS/client module version to patch a bug trigger `NoSuchMethodError`? What version review process is safer?
9. Can you upgrade Spring Boot first while temporarily keeping an older Classic broker? What are the conditions for client, protocol, features, and integration tests?
10. What should CI check to prevent legacy JMS dependencies from sneaking back in via transitive dependencies a month after migration?

### Short code-review checklist

- [ ] Identified Spring Boot/Spring Framework versions and their **correct JMS namespace**.
- [ ] Used **one matching broker starter** (Classic or Artemis) for straightforward auto-config.
- [ ] Spring/JMS/provider versions managed via **Boot parent/BOM**, without manually mixing incompatible majors.
- [ ] Did not mistake Maven coordinate `jakarta.jms-api:2.0.x` for the `jakarta.jms` package.
- [ ] Application public API code and JMS libraries share the **same namespace**.
- [ ] Inspected Maven dependency tree or Gradle `runtimeClasspath`/`dependencyInsight`.
- [ ] `ConnectionFactory` injects the right type; `@JmsListener` and `JmsTemplate` code runs against a real broker.
- [ ] Verified Classic OpenWire/Artemis Core protocol with matching client and listener.
- [ ] Legacy libraries lacking Jakarta versions were upgraded/replaced or isolated, not "fixed" via blind casts or exclusions.
- [ ] Regression tests and rollback plan exist for Boot, client, and broker upgrades.

**Conclusion:** When integrating ActiveMQ in Spring Boot, the `javax.jms` vs. `jakarta.jms` question is a **binary API boundary**, not just renaming imports or upgrading the broker. **Spring Boot 2/Spring JMS 5 use the javax namespace; Spring Boot 3/Spring JMS 6 use the jakarta namespace.** Choose the right Classic/Artemis starter, let the BOM manage a consistent dependency set, inspect **actual packages inside JARs** instead of trusting groupIds alone, and prove everything through compile + startup + send/receive against a real broker. That prevents elusive classpath bugs and keeps JMS integration upgrades under control.
