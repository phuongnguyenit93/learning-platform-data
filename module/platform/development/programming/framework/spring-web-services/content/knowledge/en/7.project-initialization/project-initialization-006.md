# Configuring Maven or Gradle for Build-Lifecycle Code Generation

## 1. Lesson Objectives

In a **contract-first** SOAP service built with **Spring Web Services (Spring-WS)**, the XML contract is defined using XSD/WSDL before writing endpoints and clients. Java classes representing SOAP messages are **generated from the contract** via JAXB/XJC, rather than hand-writing DTOs and letting the framework guess the XML.

If a developer generates code on their personal machine while CI builds omit that step, the project may compile only on that individual's workstation. If teammates run different XJC versions, generated code may diverge; if the XSD changes and someone forgets to regenerate Java classes, the application can send or receive messages violating the updated contract.

This lesson belongs to the **Project Initialization** chapter of the **SPRING_WEB_SERVICES** module. Its main scope is **configuring Maven or Gradle to automatically generate JAXB classes from XSD during the build lifecycle**, establishing a foundation for WSDL design, JAXB mapping, Spring-WS endpoints/SOAP clients, and cross-system compatibility testing. Requirements for SOAP Faults, interceptors, XML security, WS-Security, and certificates are noted where they touch build setup, dependencies, and contract verification.

After this lesson, you will be able to:

1. Explain the roles of XSD, WSDL, XJC, JAXB API/runtime, and when code generation runs in Maven/Gradle.
2. Set up a contract-first Java/Spring-WS project separating XSD sources from generated code and business logic.
3. Configure a Maven example using `jaxb2-maven-plugin` and a Gradle example using a `JavaExec` task to invoke XJC.
4. Wire generated-source directories into the compiler and verify a `clean build` works on a fresh machine/CI.
5. Avoid mixing `javax.xml.bind` with `jakarta.xml.bind`, confusing XSD codegen with WSDL client generation, broken schema imports, and non-reproducible codegen.
6. Build appropriate tests confirming JAXB-emitted XML satisfies XSD/WSDL and is understood by diverse SOAP clients.

## 2. Where Does Code Generation Fit in Contract-First?

A Spring-WS workflow can be described as follows:

```mermaid
flowchart TD
    A[Design operations and data] --> B[Author and review XSD]
    B --> C[Design/publish WSDL]
    B --> D[XJC in Maven or Gradle]
    D --> E[Generate Java JAXB classes]
    E --> F[Compile Java]
    F --> G[Spring-WS Endpoint and SOAP Client]
    C --> H[Partner client generates code from WSDL]
    G --> I[Test SOAP XML, Faults, security]
    H --> I
    I --> J[Package and release]
```

Each tool has a distinct responsibility:

| Component | Responsibility | Crucial Distinction |
| --- | --- | --- |
| **XSD** | Defines QNames, namespaces, XML structure, and data types. | Source defining payloads, not Java classes. |
| **WSDL** | Defines operations, inputs/outputs, faults, SOAP bindings, and service addresses. | XJC reads XSD only; it does not turn XSD into a full WSDL. |
| **XJC** | Compiles XML Schema into classes, enums, `ObjectFactory`, and JAXB annotations. | This is a **build-time tool**, not an HTTP/SOAP client library. |
| **JAXB API** | Annotations and APIs binding XML↔Java. | In modern Jakarta, the package is `jakarta.xml.bind.*`. |
| **JAXB runtime** | Executes marshalling/unmarshalling when the app runs. | Successful code generation does not supply the runtime. |
| **Spring-WS** | Receives/sends SOAP, routes endpoints, integrates marshallers, interceptors, Faults. | Does not automatically turn on schema validation, WS-Security, or certificates. |
| **Maven/Gradle** | Runs XJC in the proper phase/task, feeds generated sources to the compiler, packages, and tests. | Requires explicit dependencies and inputs/outputs for reproducible builds. |

**Do not confuse two code generation flows:**

- **XSD → JAXB Java classes:** XJC generates data types for payloads. This is the primary focus of this lesson.
- **WSDL → service/client stubs:** `wsimport`, Apache CXF `wsdl2java`, or partner tooling can read operations and bindings to generate proxies/clients alongside models. That is a separate flow depending on stack and contract requirements.

In a contract-first Spring-WS project, you typically use XJC to generate payload classes and write `@Endpoint` and `WebServiceTemplate` yourself. If a partner requires generating a SOAP proxy from WSDL, choose an appropriate WSDL tool rather than assuming XJC is `wsimport`.

## 3. Consistently Choosing Java, Spring-WS, and JAXB Versions

### 3.1. Distinguishing `javax` and `jakarta`

A common initialization bug is using generated classes annotated with:

```java
import javax.xml.bind.annotation.XmlElement;
```

inside a modern Spring-WS/Spring Framework app using:

```java
import jakarta.xml.bind.annotation.XmlElement;
```

These are **two different API namespaces**; adding both dependencies may allow parts of the project to compile while marshalling or runtime fails unexpectedly.

For Spring Framework 6 / Spring-WS 4 / Spring Boot 3 projects (using Jakarta), pick an XJC and JAXB API/runtime set generating `jakarta.xml.bind.*`. For legacy Spring-WS 3.x/Java EE systems using `javax`, choose matching plugin, generator, and runtime versions rather than copying Jakarta config verbatim.

JDK 11 and later no longer bundle JAXB modules or `xjc`/`wsimport` tools as earlier Java EE JDKs did. Therefore, the build must declare both the codegen tool and runtime libraries with explicit versions.

### 3.2. Versions Used in Examples

The following examples assume **Java 17 and Jakarta JAXB**. To illustrate a self-contained setup, specific dependency/plugin versions are shown; treat them as **example coordinates to verify against your BOM and project environment**, not a claim that they are always the latest releases. What must stay constant is mutual compatibility across components:

| Coordinate | Role in Example |
| --- | --- |
| `org.codehaus.mojo:jaxb2-maven-plugin:3.2.0` | Maven XJC goal for Jakarta projects. |
| `org.glassfish.jaxb:jaxb-xjc:4.0.5` | XJC tool used in the Gradle example. |
| `jakarta.xml.bind:jakarta.xml.bind-api:4.0.2` | Compile-time JAXB API. |
| `org.glassfish.jaxb:jaxb-runtime:4.0.5` | JAXB runtime for marshalling/unmarshalling. |

When a project uses a Spring Boot BOM or internal dependency management, verify actual resolved versions, plugin compatibility, and Java baseline. Do not bump a plugin alone just because a newer version exists if it alters annotation namespaces or codegen behavior.

## 4. Standardizing Project Structure

An example Spring-WS project:

```text
order-soap-service/
├── pom.xml                  # Maven (or build.gradle)
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/order/ws/
│   │   │       ├── OrderStatusEndpoint.java
│   │   │       └── OrderStatusService.java
│   │   └── resources/
│   │       ├── xsd/
│   │       │   └── order-v1.xsd
│   │       └── wsdl/
│   │           └── order-service.wsdl
│   └── test/
│       ├── java/
│       └── resources/soap/
│           ├── get-order-status-request.xml
│           └── get-order-status-response.xml
├── target/                   # Maven output, do not commit
└── build/                    # Gradle output, do not commit
```

Depending on the build tool, generated code goes into one dedicated output directory, for example:

- Maven: `target/generated-sources/jaxb/...`.
- Gradle: `build/generated/sources/jaxb/java/main/...`.

Principles:

1. **XSD/WSDL are reviewed and versioned** like contract source code.
2. **Generated sources live in the build directory**, reproducible from XSD and the toolchain.
3. **Never hand-edit generated JAXB classes**; to change the public contract, edit the XSD (or binding file) and regenerate.
4. **Never write generated Java into `src/main/java`**: avoid stale files surviving schema updates and avoid mixing machine-generated code with business code.
5. Separate public XML namespaces from Java packages. The package may be `com.example.order.contract` while the namespace is `urn:example:order:v1`.

In multi-module projects, schemas + generated models can live in a shared module consumed by service/client modules as a versioned artifact. Manage dependencies carefully so multiple modules do not regenerate the same classes with conflicting settings.

## 5. Creating the XSD as Code Generation Input

Place `src/main/resources/xsd/order-v1.xsd` with illustrative content:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:order:v1"
    targetNamespace="urn:example:order:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetOrderStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="ord:OrderIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="ord:OrderIdType"/>
        <xs:element name="status" type="xs:string"/>
        <xs:element name="updatedAt"
                    type="xs:dateTime"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The schema defines two **global elements** typically used by document/literal WSDLs as request/response payloads. `elementFormDefault="qualified"` requires child elements to belong to the contract namespace. `updatedAt` is optional, so agree on a timezone policy when using it.

In JAXB, XJC can emit `GetOrderStatusRequest` and `GetOrderStatusResponse` with XML annotations, getters/setters, namespace metadata, element ordering, and `ObjectFactory`. Actual class names/wrapper shapes depend on XJC version and schema structure: when global elements reference named complex types or different bindings, codegen may emit `JAXBElement<T>`. **Do not write application code assuming a generated class shape before inspecting the actual output.**

Matching SOAP request example:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1">
  <soapenv:Body>
    <ord:GetOrderStatusRequest>
      <ord:orderId>ORD-2026-0042</ord:orderId>
    </ord:GetOrderStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Compatibility here relies on the **QName** (`{urn:example:order:v1}GetOrderStatusRequest`), not Java class names or the `ord` prefix.

## 6. Maven: Running XJC in the `generate-sources` Phase

Maven follows a fixed build lifecycle. Running `mvn package` or `mvn verify` executes earlier phases including `generate-sources`:

```mermaid
flowchart LR
    A[validate] --> B[generate-sources]
    B --> C[process-sources]
    C --> D[compile]
    D --> E[test]
    E --> F[package]
    F --> G[verify]
```

The `jaxb2-maven-plugin:xjc` goal generates Java from XSD before the Java compiler runs. The plugin must also register the generated-sources directory as a compile source root, not merely write files to disk.

### 6.1. Example `pom.xml`

This shows the core configuration of a Java/Jakarta Maven project. It assumes matching Spring-WS/Boot dependencies are declared elsewhere in the POM or managed by a parent/BOM.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example</groupId>
  <artifactId>order-soap-service</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <jakarta.jaxb.api.version>4.0.2</jakarta.jaxb.api.version>
    <jaxb.runtime.version>4.0.5</jaxb.runtime.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>jakarta.xml.bind</groupId>
      <artifactId>jakarta.xml.bind-api</artifactId>
      <version>${jakarta.jaxb.api.version}</version>
    </dependency>
    <dependency>
      <groupId>org.glassfish.jaxb</groupId>
      <artifactId>jaxb-runtime</artifactId>
      <version>${jaxb.runtime.version}</version>
      <scope>runtime</scope>
    </dependency>

    <!-- In real projects, add Spring-WS/Boot starter
         and consistently managed business dependencies. -->
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>jaxb2-maven-plugin</artifactId>
        <version>3.2.0</version>

        <executions>
          <execution>
            <id>generate-order-jaxb</id>
            <phase>generate-sources</phase>
            <goals>
              <goal>xjc</goal>
            </goals>
          </execution>
        </executions>

        <configuration>
          <sources>
            <source>src/main/resources/xsd/order-v1.xsd</source>
          </sources>
          <packageName>com.example.order.contract</packageName>
          <outputDirectory>${project.build.directory}/generated-sources/jaxb</outputDirectory>
          <encoding>UTF-8</encoding>
        </configuration>
      </plugin>
    </plugins>
  </build>
</project>
```

Explanation:

| Block | Role |
| --- | --- |
| `<sources>` | Specifies input XSD files. Referenced `xs:include`/`xs:import` schemas must resolve. |
| `<phase>generate-sources</phase>` | Runs code generation before Java compilation. |
| `<goal>xjc</goal>` | Invokes XJC, not a Java-to-WSDL generator. |
| `<packageName>` | Chooses the Java package for generated code in a single-namespace example. |
| `<outputDirectory>` | Places output under `target` so `clean` removes generated files. |
| `jakarta.xml.bind-api` | Supplies compile-time annotations and APIs. |
| `jaxb-runtime` | Supplies the JAXB implementation for runtime marshalling/unmarshalling. |

With multiple XSD namespaces, forcing everything into one `packageName` can cause class name collisions. Use `.xjb` binding files to map packages per namespace, or configure separate executions/modules with independent outputs; keep binding versions aligned with your JAXB runtime/tooling.

### 6.2. Testing the Maven Build

Common verification commands:

```bash
mvn clean generate-sources
mvn clean compile
mvn clean verify
```

Verify the expected output:

```text
target/
└── generated-sources/
    └── jaxb/
        └── com/example/order/contract/
            ├── GetOrderStatusRequest.java
            ├── GetOrderStatusResponse.java
            ├── ObjectFactory.java
            └── package-info.java
```

Exact file lists vary by schema/tooling. When `mvn clean compile` succeeds on a fresh repository with no pre-existing generated Java, the build lifecycle contains the needed generation step. Once `mvn clean verify` passes in CI, add marshalling and contract tests.

You should never have to run a manual XJC command before `mvn compile`. If classes are missing unless you click "Generate Sources" in the IDE, either the build config is not reproducible or the IDE failed to import source roots properly.

## 7. Gradle: Creating an XJC Task and Wiring the Task Graph

Gradle uses a **task graph**, not Maven's fixed phase names. To generate JAXB before compilation:

1. Declare a configuration holding the XJC tool separately from the app's runtime.
2. Create a `JavaExec` task invoking XJC with the tool classpath.
3. Declare input XSD files and the Java output directory.
4. Add the generated directory to `sourceSets.main.java`.
5. Make `compileJava` depend on the codegen task.

### 7.1. Example `build.gradle` Using Groovy DSL

This example assumes Gradle with Java toolchain support, the `java` plugin, and Java 17. If using Kotlin DSL (`build.gradle.kts`), syntax differs.

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

configurations {
    xjc
}

dependencies {
    // Build-time tool, isolated from application classpath.
    xjc 'org.glassfish.jaxb:jaxb-xjc:4.0.5'

    // Jakarta JAXB API and runtime for the application.
    implementation 'jakarta.xml.bind:jakarta.xml.bind-api:4.0.2'
    runtimeOnly 'org.glassfish.jaxb:jaxb-runtime:4.0.5'

    // Add Spring-WS and test dependencies for real projects.
}

def generatedJaxbDir =
        layout.buildDirectory.dir('generated/sources/jaxb/java/main')
def orderSchema = file('src/main/resources/xsd/order-v1.xsd')

tasks.register('generateJaxb', JavaExec) {
    group = 'code generation'
    description = 'Generate Jakarta JAXB classes from XSD'

    classpath = configurations.xjc
    mainClass = 'com.sun.tools.xjc.XJCFacade'

    // Track schemas included/imported within the same directory tree.
    inputs.files(fileTree('src/main/resources/xsd') {
        include '**/*.xsd'
        include '**/*.xjb'
    })
    outputs.dir(generatedJaxbDir)

    // Clean only this task's own output directory on execution.
    doFirst {
        delete(generatedJaxbDir.get().asFile)
        generatedJaxbDir.get().asFile.mkdirs()
    }

    args '-d', generatedJaxbDir.get().asFile.absolutePath,
         '-p', 'com.example.order.contract',
         '-encoding', 'UTF-8',
         orderSchema.absolutePath
}

sourceSets {
    main {
        java {
            srcDir generatedJaxbDir
        }
    }
}

tasks.named('compileJava') {
    dependsOn tasks.named('generateJaxb')
}
```

**Note on example scope:** `com.sun.tools.xjc.XJCFacade` is the entry point of the declared XJC toolchain; re-verify when changing XJC versions. This example focuses on code generation and omits Spring Boot/Spring-WS plugins and artifact publishing configs.

Key declarations:

| Configuration | Meaning |
| --- | --- |
| `configurations.xjc` | Separates build-time XJC from runtime dependencies. |
| `inputs.files(...)` | Tells Gradle which XSD and binding files affect output. |
| `outputs.dir(...)` | Tells Gradle which output directory this task owns for up-to-date checks. |
| `JavaExec`/`mainClass` | Executes XJC on a versioned classpath. |
| `sourceSets.main.java.srcDir` | Registers generated Java in the compile source set. |
| `compileJava.dependsOn(generateJaxb)` | Guarantees codegen runs before compilation. |

`delete(generatedJaxbDir...)` runs inside the task and targets **only the build directory owned by this task**. It prevents stale Java classes from lingering when an element/type is deleted or renamed in the XSD. Never broaden deletion logic beyond the dedicated XJC output directory.

In projects with multiple codegen tasks, give each task its own output directory; never let two tasks write into the same directory. For large builds, consider a dedicated XJC plugin supporting Gradle incremental builds/caching instead of maintaining complex `JavaExec` scripts.

### 7.2. Running and Verifying Gradle

```bash
./gradlew clean generateJaxb
./gradlew clean compileJava
./gradlew clean build
```

On Windows, run the matching wrapper:

```powershell
.\gradlew.bat clean build
```

Expected Java directory:

```text
build/
└── generated/
    └── sources/
        └── jaxb/
            └── java/
                └── main/
                    └── com/example/order/contract/
                        ├── GetOrderStatusRequest.java
                        ├── GetOrderStatusResponse.java
                        ├── ObjectFactory.java
                        └── package-info.java
```

Do not commit this code. When `./gradlew clean build` succeeds on a clean machine/CI, the task graph reliably regenerates JAXB classes. If Gradle marks the task up-to-date after an XSD edit, inspect `inputs`: an imported XSD outside the declared file tree might not be tracked.

### 7.3. Gradle and Reproducibility

When adding XSDs from other folders or `.xjb` binding files:

- Add them to `inputs.files` and ensure XJC receives them via schema imports or `-b` arguments.
- Never use absolute paths pointing to a developer's local directories.
- Pin XJC, JVM/toolchain, and related plugin versions.
- Ensure `outputs.dir` holds only this task's output.
- Add tests comparing actual XML; Gradle `UP-TO-DATE` only means declared inputs/outputs did not change, not that payloads satisfy the contract.

## 8. Maven and Gradle: Two Ways to Wire the Same Flow

| Concern | Maven | Gradle |
| --- | --- | --- |
| Trigger point | `xjc` goal bound to `generate-sources`. | `generateJaxb` task depended on by `compileJava`. |
| Input XSD declaration | `<sources>`. | `inputs.files(...)` + XJC arguments. |
| Output directory | `target/generated-sources/jaxb`. | `build/generated/sources/jaxb/java/main`. |
| Compiler wiring | Plugin typically registers compile source root. | Add `srcDir` to Java source set. |
| Tool dependency isolation | Maven plugin has its own tool classpath. | Dedicated `xjc` configuration. |
| Clean build | `mvn clean verify`. | `./gradlew clean build`. |
| On schema changes | Plugin regenerates when goal executes per config. | Inputs/outputs govern Gradle up-to-date checks. |
| Scalability | Executions, binding files, multi-module builds. | Multiple tasks/source sets or dedicated plugins. |

Never maintain both in the same project. Pick your repository's primary build tool and make it the single source of truth for CI, IDEs, and developers to regenerate code.

## 9. Where Is WSDL Handled During the Build?

XJC generates JAXB models from XSD only. WSDL describes operations, SOAPAction, bindings, Faults, and endpoint addresses. Common deployment models include:

### 9.1. Signed Static WSDL per Contract

Partners provide or mutually agree on a versioned WSDL. Store the WSDL alongside XSDs under resources, ship all `xs:import`/`wsdl:import` dependencies, and test to ensure zero drift between code and contract.

Ideal when operations, faults, and binding policies must stay exact without relying on auto-generation rules.

### 9.2. Spring-WS Exposing WSDL from XSD

Spring-WS provides configurations such as `DefaultWsdl11Definition` to generate WSDL 1.1 from an XSD and naming conventions. Conceptual example:

```java
@Bean(name = "orders")
public DefaultWsdl11Definition ordersWsdl(XsdSchema orderSchema) {
    DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
    wsdl.setPortTypeName("OrdersPort");
    wsdl.setLocationUri("/ws");
    wsdl.setTargetNamespace("urn:example:order:v1");
    wsdl.setSchema(orderSchema);
    return wsdl;
}
```

You must still add an `XsdSchema` bean and Spring-WS configuration before running. This is a condensed example of WSDL exposure, **not an XJC step in Maven/Gradle**.

Operation names are derived using conventions supported by `DefaultWsdl11Definition`; if the contract requires typed Faults, SOAPActions, or special bindings, inspect the generated WSDL to verify compliance. Never assume an XSD automatically generates every WSDL element partners expect.

### 9.3. Generating a Java Client from WSDL Is a Different Task

If you want client proxies generated from WSDL, evaluate `wsimport` or CXF `wsdl2java` matching your Java/Jakarta and SOAP stack. Output may include operation stubs, service interfaces, and JAXB models. Never run both XJC and a WSDL-to-Java tool to generate **duplicate model classes** into the same package/output directory without a deduplication strategy.

## 10. Connecting JAXB Classes to Spring-WS Endpoints and Clients

### 10.1. Endpoint Using QName from XSD

Example endpoint matching root element `GetOrderStatusRequest`:

```java
@Endpoint
public class OrderStatusEndpoint {

    private static final String NS = "urn:example:order:v1";
    private final OrderStatusService service;

    public OrderStatusEndpoint(OrderStatusService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS,
                 localPart = "GetOrderStatusRequest")
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {

        OrderStatus result = service.lookup(request.getOrderId());

        GetOrderStatusResponse response = new GetOrderStatusResponse();
        response.setOrderId(result.orderId());
        response.setStatus(result.status());
        return response;
    }
}
```

This example assumes XJC generated usable global-element classes matching the sample schema, and `OrderStatusService` / `OrderStatus` are hypothetical application types. If XJC generates `JAXBElement<T>`, endpoint signatures and response construction must use matching wrappers; inspect the generated `ObjectFactory` in your project.

Spring-WS needs a configured marshaller/unmarshaller for JAXB, such as `Jaxb2Marshaller` matching your Spring Framework/Jakarta version. Business layers should remain independent of generated JAXB models; a mapper between domain and contract keeps public XML stable during backend refactoring.

### 10.2. Client Sending Payloads with `WebServiceTemplate`

Conceptual flow:

```java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("com.example.order.contract");
// Configure/initialize marshaller in an actual Spring context.

WebServiceTemplate template = new WebServiceTemplate(marshaller);

GetOrderStatusRequest request = new GetOrderStatusRequest();
request.setOrderId("ORD-2026-0042");

Object result = template.marshalSendAndReceive(
        "https://partner.example.invalid/ws",
        request,
        new SoapActionCallback("urn:GetOrderStatus"));
```

This is a **client architectural illustration**, not a complete runnable snippet. In real apps, declare `Jaxb2Marshaller` and `WebServiceTemplate` as beans, configure transport, timeouts, TLS/mTLS if applicable, security interceptors, error handling, and SOAPAction per WSDL. Spring versions have specific initialization/constructor conventions; this snippet does not replace full bean configuration.

Verify the marshalled object produces the right root QName. If generated classes lack `@XmlRootElement`, wrap them in `JAXBElement` using `ObjectFactory`. Successful Java compilation **does not guarantee** request XML matches the WSDL.

## 11. Binding Files When Generated Code Needs Adjustment

XJC supports JAXB external binding files (`.xjb`) to customize packages, class/property names, or binding rules while keeping the public XSD contract intact.

Common use cases:

- Multiple XSD namespaces produce colliding class names in a package.
- Java names must differ from XML names while preserving public QNames.
- Standardizing date/time or custom type mappings with tested adapters.
- A partner schema cannot be modified yet needs Java mappings tailored to your project.

In Jakarta JAXB, binding file namespace/version syntax differs from older `javax` JAXB setups. Never copy a JAXB 2.x `.xjb` file into XJC 4.x assuming it will work without review.

Guidelines:

1. Store `.xjb` files alongside contracts or in version-controlled build config folders.
2. Declare binding files as inputs to the XJC task/goal and confirm XJC actually applies them.
3. Keep public XML names unchanged when only adjusting the Java model.
4. Whenever changing XJC versions, rerun codegen and diff generated models, JAXB annotations, and XML round-trips.
5. Use custom adapters sparingly; excessive customization increases the risk of client/server contract drift.

## 12. Multi-Module Builds and Multiple Schemas

Large enterprise systems often organize XSDs by namespace/domain:

```text
contract-model/
  src/main/resources/xsd/
    common-v1.xsd
    payment-v1.xsd
    customer-v1.xsd
soap-service/
  (depends on contract-model)
soap-client/
  (depends on contract-model)
```

One approach is building `contract-model` first to generate and package JAXB classes as a versioned artifact. Java services and clients depend on that artifact; non-Java partners consume the matching XSD/WSDL.

Watch out for:

- Never let two modules generate the same classes into the same package from different schema versions on one classpath.
- Manage `xs:import` files via namespace URIs, `schemaLocation`, and reliable artifact distribution.
- Separate outputs per namespace/task when needed instead of forcing `-p` across all schemas.
- Tie Java model artifact versions to XSD/WSDL versions and breaking-change rules.
- Maintain independent contract tests verifying XML payloads on both service and client sides.

## 13. Code Generation Testing and Contract Testing Are Two Separate Layers

After ensuring builds generate Java cleanly, verify those classes produce/consume contract-compliant XML.

| Test Layer | Purpose | Example |
| --- | --- | --- |
| Clean build | Zero reliance on pre-existing local generated code. | `mvn clean verify` or `./gradlew clean build` from a fresh checkout. |
| Build-time generated code | Proper classes, packages, Jakarta annotations exist. | Inspect `target/...` or `build/generated/...`. |
| Schema validation | JAXB-emitted XML conforms to XSD. | Request/response round-trip through a validator. |
| Endpoint test | Spring-WS routes `@PayloadRoot` and returns expected SOAP body. | Send sample XML request, assert response QName and content. |
| SOAP Fault test | Fault codes/details match contract. | Validation errors, business errors, backend errors. |
| Client interoperability | Partner stacks read WSDL and real XML. | Java/.NET/Zeep clients test boundary payloads. |
| Security/policy test | WS-Security and TLS/mTLS compatibility. | Signatures, certificates, timestamps, replay per policy. |

### 13.1. Mandatory Validation Test Examples

For `order-v1.xsd`, build an XML suite covering:

1. Valid request with `orderId` set to `ORD-2026-0042`.
2. Request missing `orderId` → schema error.
3. Request with child `orderId` in the wrong namespace → QName error.
4. Response missing `status` → schema error.
5. Response placing `updatedAt` before `status` → `xs:sequence` error.
6. Response with invalid `xs:dateTime` in `updatedAt` → type error.
7. SOAP Envelope version mismatching WSDL binding → rejected per SOAP policy.
8. Client receiving an unknown status → fallback behavior per contract without crashing.

Validation can use Spring-WS `PayloadValidatingInterceptor` or a standalone test validator. Either way, test against **actual serialized XML** after marshalling/unmarshalling. A Java object with valid field values might still emit the wrong QName or element sequence.

### 13.2. Contract Verification in the Pipeline

CI pipelines can sequence jobs/steps as follows:

```mermaid
flowchart TD
    A[Clean checkout] --> B[Resolve toolchain and dependencies]
    B --> C[Generate JAXB from XSD]
    C --> D[Compile]
    D --> E[Unit + XML schema contract tests]
    E --> F[Spring-WS endpoint/client tests]
    F --> G[Interoperability/security tests]
    G --> H[Package artifact]
```

In practice, Maven/Gradle runs many of these automatically under `verify`/`build` once tasks/goals/tests are bound to the lifecycle. CI should never rely on manual codegen outside the main build system.

## 14. Common Configuration Errors and Fixes

| Symptom | Cause to Investigate | Resolution |
| --- | --- | --- |
| `package jakarta.xml.bind.annotation does not exist` | Missing JAXB API or wrong dependency scope. | Add compatible `jakarta.xml.bind-api`. |
| `package javax.xml.bind.annotation does not exist` | Codegen emits `javax` annotations in a Jakarta app. | Align XJC/plugin versions with Jakarta runtime; never mix APIs. |
| `ClassNotFoundException` for JAXB at runtime | API present without JAXB runtime, or stripped during packaging. | Inspect runtime classpath and `jaxb-runtime`. |
| `cannot find symbol GetOrderStatusRequest` | Codegen did not run, wrong package, or source root unregistered. | Check lifecycle/task graph, output path, and source sets. |
| `xjc` runs in IDE but fails in CI | IDE action is outside the main build. | Bind goal/task to `generate-sources`/`compileJava.dependsOn`. |
| Build passes even after deleting a type in XSD | Stale generated Java left in output dir. | Generate into a dedicated build dir, clean task output, test clean builds. |
| XJC fails to resolve `xs:import` | Wrong `schemaLocation` or missing dependent files. | Distribute all schemas, use relative paths/catalogs, track inputs. |
| Two classes collide on QName or Java name | Multiple schemas/packages overlap. | Use `.xjb` package mappings or split modules/tasks. |
| SOAP payload fails to route to endpoint | Root QName mismatches `@PayloadRoot` or wrong JAXB wrapper. | Compare actual XML, namespaces, `ObjectFactory`, and XSD. |
| SOAP client fails despite compiling | WSDL binding/SOAPAction/security mismatch. | Check SOAP version, Faults, SOAPAction, headers, certificates. |
| Gradle reruns XJC on every build | Unstable inputs/outputs or task marked non-incremental. | Inspect paths, output ownership, tool versions, and task config. |
| Gradle skips XJC when imported XSD changes | Imported file missing from `inputs`. | Include all imported schemas/bindings in inputs or use a graph-aware plugin. |

### 14.1. Why Not "Fix" It by Committing Generated Sources?

Committing generated sources temporarily hides missing-class errors in IDEs/CI, yet conceals an incomplete build pipeline and risks drift between XSDs and Java models.

If an organization **deliberately** tracks generated sources in VCS due to specialized release rules, CI must enforce strict regeneration diffs, pinned generator versions, and update gates. For most standard Spring-WS projects, auto-generating into `target`/`build` is far safer to govern.

## 15. Reproducibility and Security in the Build

Code generation is part of your software supply chain. A resilient setup should:

- **Pin versions** of XJC/plugins, Java toolchains, and JAXB API/runtime; use dependency locks/BOMs where needed.
- Use **Maven Wrapper/Gradle Wrapper** when provided so local dev and CI run identical build tool versions.
- Avoid downloading XSDs from untrusted URLs at build time; bundle external contracts or fetch from authenticated artifact repositories.
- Restrict XML external entities, DTDs, and schema imports when processing external documents.
- Never write generated code outside the task-owned build directory.
- Run clean builds periodically and confirm output directories contain no stale files.
- Never put credentials or private certificates into XSDs/WSDLs, generated sources, or commits; manage keystores separately through secure environments.
- When using WS-Security, test signatures, certificate trust, timestamps, and compatibility policies against runtime configs.
- Clearly distinguish publishing **contract artifacts** (XSD/WSDL), **generated Java models**, and **service implementations**, as each has a separate lifecycle.

When CI uses caching, cache keys must include generator versions, binding files, schema imports, relevant JVMs, and codegen flags. A cache keyed solely on the main XSD's timestamp can serve stale classes after an imported XSD or plugin changes.

## 16. Sample End-to-End Flow from Fresh Checkout to Running SOAP Endpoint

1. **Commit XSD/WSDL to source control**: verify target namespace, global request/response elements, SOAP version, and imports.
2. **Pick one build system**: Maven or Gradle; align Java/Jakarta and Spring-WS dependencies.
3. **Declare XJC in the build**: Maven `generate-sources` or Gradle `generateJaxb` + `compileJava.dependsOn`.
4. **Emit generated sources into build output**: inspect packages, classes, `ObjectFactory`, and annotations.
5. **Compile endpoints and SOAP clients**: consume generated JAXB models without duplicate codegen.
6. **Enable and test schema validation/Faults**: request/response XML, QNames, ordering, types, and contract errors.
7. **Verify security/interop if applicable**: XML parsers, WS-Security, TLS/mTLS, certificates, SOAPAction, and partner bindings.
8. **Run clean CI builds**: zero manual steps or committed generated Java files.
9. **Release versioned artifacts**: align service and XSD/WSDL contract versions with a client upgrade plan.

## 17. Self-Guided Practice Exercises

### Exercise 1: Verify the Maven Lifecycle

Create a Maven project with `order-v1.xsd` and `jaxb2-maven-plugin`. Run `mvn clean compile` from a checkout with no generated Java. Verify generated classes appear in `target/generated-sources/jaxb` and are compiled. Remove an element from the XSD, run a clean build, and verify the corresponding class/property disappears.

### Exercise 2: Wire the Gradle Task Graph

Configure `generateJaxb` using `JavaExec`, add `inputs`/`outputs` and `sourceSets`. Run `./gradlew clean build`, then run `./gradlew build` again without touching the XSD. Observe the up-to-date task status; modify an imported XSD file and verify whether the generator reruns.

### Exercise 3: Test Jakarta/JAXB Compatibility

Inspect annotation imports in generated classes. If your target project uses Jakarta Spring-WS, confirm they belong to `jakarta.xml.bind.annotation`. Marshal a request, validate against XSD, and invoke it from a non-Java SOAP client.

### Exercise 4: Simulate Contract Drift

Intentionally change the namespace of `GetOrderStatusRequest` in XML without changing the XSD; confirm the endpoint/validator rejects it as advertised. Next, update the XSD to add a required field; explain why legacy clients can break and design a versioning plan.

### Exercise 5: Distinguish XJC from WSDL-to-Java

Run XJC on an XSD alone and list the generated Java types. Compare with a Java/Jakarta-compatible WSDL-to-Java tool run against a WSDL containing operations, bindings, and faults. Identify which classes/stubs appear only in WSDL-to-Java and how to avoid duplicate model generation.

## 18. Implementation Checklist

- [ ] XSD/WSDL are reviewed contract sources with versions and resolvable imports.
- [ ] Build picks Jakarta/`javax` matching Spring-WS and Java versions.
- [ ] XJC version is pinned and runs automatically in Maven/Gradle.
- [ ] Generated Java resides in `target`/`build`, never hand-edited.
- [ ] Generated-sources directory is properly wired to the compiler.
- [ ] Gradle inputs include imported schemas/binding files; tasks own isolated output dirs.
- [ ] Maven `clean compile` or Gradle `clean build` works without pre-generated sources.
- [ ] JAXB API/runtime and Spring-WS dependencies are consistently managed.
- [ ] Spring-WS endpoints and SOAP clients marshal/unmarshal exact QNames/payloads.
- [ ] Schema validation, SOAP Faults, SOAPAction, and bindings tested with real XML.
- [ ] Security, interceptors, WS-Security, and certificates tested if required by contract.
- [ ] CI regenerates code and runs contract tests without manual codegen steps.
- [ ] Rules exist for bumping schema/toolchain versions and testing legacy clients.

## 19. Conclusion

Configuring Maven or Gradle to generate JAXB code during the build lifecycle is a cornerstone of **contract-first Spring Web Services project initialization**. Maven uses the `generate-sources` phase and XJC goal; Gradle uses a code generation task wired into `compileJava`. Both require declaring XSD inputs, tool dependencies, generated-sources output, and Java source roots so a clean build from a fresh repository reproduces identical code.

A solid pipeline also keeps XSD/WSDL and Java models synchronized, picks `jakarta` vs. `javax` accurately, manages generator versions, and verifies live SOAP XML through endpoints and clients. As a result, code generation serves stable enterprise contracts, eases interoperability testing, and ensures safe deployments instead of remaining an ad-hoc manual step on individual developer machines.
