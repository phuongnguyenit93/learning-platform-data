# Migrating javax to jakarta for JAXB, SAAJ, and Activation with the Right Scope

> **Chapter:** Upgrades and Migration  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, and building endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in stable enterprise integrations.

## 1. Why Does the javax-to-jakarta Migration Need a Clear Scope?

When upgrading the Spring ecosystem to a generation based on Jakarta EE 9+, many enterprise APIs moved their Java packages from the `javax.*` namespace to `jakarta.*`. For SOAP/Spring-WS applications, the areas typically affected include JAXB, SAAJ, and Activation:

- JAXB: `javax.xml.bind` moves to `jakarta.xml.bind`.
- SAAJ: `javax.xml.soap` moves to `jakarta.xml.soap`.
- Activation: `javax.activation` moves to `jakarta.activation`.

However, not every package starting with `javax` belongs to Jakarta EE and must change. Many XML APIs are Java SE APIs and keep the `javax.xml.*` package. For example, `QName`, XML parsers, DOM, SAX, StAX, and XML transformation retain their old packages. XSD/WSDL namespaces are also URIs in XML documents, not Java package names.

A global search-and-replace can break source code, cause dependency resolution errors, or mistakenly replace JDK APIs. Conversely, changing only imports while keeping the old runtime implementation can cause `NoSuchMethodError`, `ClassCastException`, or provider discovery failures.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish Java EE/Jakarta packages that changed from Java SE APIs that stay the same.
2. Identify the compatibility boundaries between Spring Boot, Spring Framework, and Spring-WS.
3. Migrate imports, annotations, and JAXB models to `jakarta` APIs.
4. Select the right JAXB API/runtime, SAAJ API/implementation, and Activation API/provider.
5. Regenerate JAXB classes with compatible tooling instead of manually editing generated code.
6. Detect mixed `javax` and `jakarta` dependencies in the same runtime.
7. Test marshaling/unmarshaling, SOAP message creation, attachments, and provider discovery.
8. Execute the migration in rollback-safe steps without unintended wire-contract changes.

**Principle:** Java package migration does not mean changing XML namespaces, WSDL bindings, or SOAP wire formats. Change only the APIs that moved namespaces and upgrade the implementations they depend on in sync.

## 2. Package Scope: What Changes and What Stays?

### 2.1. Core Packages That Must Change

| API | Before Jakarta | After Jakarta |
|---|---|---|
| JAXB API | `javax.xml.bind.*` | `jakarta.xml.bind.*` |
| JAXB annotations | `javax.xml.bind.annotation.*` | `jakarta.xml.bind.annotation.*` |
| JAXB adapters | `javax.xml.bind.annotation.adapters.*` | `jakarta.xml.bind.annotation.adapters.*` |
| SAAJ | `javax.xml.soap.*` | `jakarta.xml.soap.*` |
| Activation | `javax.activation.*` | `jakarta.activation.*` |

Import example:
~~~java
// Before
import javax.xml.bind.JAXBContext;
import javax.xml.bind.annotation.XmlRootElement;
import javax.xml.soap.SOAPMessage;
import javax.activation.DataHandler;

// After
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.soap.SOAPMessage;
import jakarta.activation.DataHandler;
~~~

These API packages are not binary-compatible with each other. A method expecting `javax.xml.bind.JAXBElement` cannot be passed a `jakarta.xml.bind.JAXBElement` merely because the class name and purpose are the same.

### 2.2. Java SE XML APIs That Keep javax.xml

Do not perform a global replace across all `javax.*`. The following packages continue to use the Java SE namespace:

| API | Package Still Used |
|---|---|
| QName | `javax.xml.namespace.QName` |
| XML transformation | `javax.xml.transform.*` |
| XML parsing | `javax.xml.parsers.*` |
| XML validation | `javax.xml.validation.*` |
| StAX | `javax.xml.stream.*` |
| XPath | `javax.xml.xpath.*` |
| XML constants | `javax.xml.XMLConstants` |
| DOM | `org.w3c.dom.*` |
| SAX | `org.xml.sax.*` |

For example, the following code remains valid in a Jakarta application:

~~~java
import javax.xml.namespace.QName;
import javax.xml.transform.Source;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.stream.XMLInputFactory;
import org.w3c.dom.Document;
import org.xml.sax.SAXException;
~~~

These APIs are part of Java SE. The Jakarta migration does not change their packages. Compile on the target JDK and dependency line to confirm.

### 2.3. Do Not Change XML Namespace URIs

The following URIs do not change just because Java imports change:

- SOAP 1.1 Namespace: `http://schemas.xmlsoap.org/soap/envelope/`
- SOAP 1.2 Namespace: `http://www.w3.org/2003/05/soap-envelope`
- XML Schema Namespace: `http://www.w3.org/2001/XMLSchema`
- WSDL 1.1 Namespace: `http://schemas.xmlsoap.org/wsdl/`
- XOP Namespace: `http://www.w3.org/2004/08/xop/include`

For example, business XSD `targetNamespace`, `QName`, element names, and WSDL service contracts stay unchanged when the migration goal is solely changing Java runtime APIs. SOAP consumers do not need to change prefixes or URIs just because the server moved from `javax` JAXB to Jakarta JAXB.

## 3. Spring Boot and Spring-WS Compatibility Boundaries

The migration must align framework generations. Common release lines relate as follows:

| Legacy Stack | Jakarta Stack |
|---|---|
| Spring Boot 2.x | Spring Boot 3.x |
| Spring Framework 5.x | Spring Framework 6.x |
| Spring-WS 3.x | Spring-WS 4.x |
| JAXB 2.x / `javax` JAXB | JAXB 3.x/4.x / `jakarta` JAXB |
| SAAJ `javax` API line | Jakarta SOAP API line |
| Activation `javax` API line | Jakarta Activation API line |

This table only illustrates general ecosystem boundaries. Verify exact versions in your project's dependency management and the official compatibility matrix. Do not pick a standalone Jakarta artifact and expect it to work with a framework generation that still uses `javax`.

### 3.1. Why Upgrade Together?

Spring-WS 4 runs on the Spring Framework 6/Jakarta generation. Framework classes reference Jakarta APIs. If an application keeps Spring-WS 3 or an older endpoint library expecting `javax`, the two type worlds are not interchangeable.

An application may compile if some dependency still pulls in both APIs, only to fail at runtime when a provider or framework invokes a method with a type from the other package. Therefore, a passing compile is not enough.

### 3.2. Lock in a Baseline Before Editing Code

Document clearly:
- JDK baseline.
- Spring Boot/Spring Framework version.
- Spring-WS version.
- JAXB API and provider versions.
- SAAJ API and implementation versions.
- Activation API and provider versions.
- WSS4J/XML Security/provider versions.
- App server/servlet container generation.

Do not mix latest versions independently; use Spring Boot dependency management/BOM or a verified dependency platform.

## 4. JDK 11+ and the Removal of Java EE Modules

Since Java 11, several Java EE modules previously bundled in the JDK were removed from the JDK distribution, including JAXB, JAX-WS, SAAJ, and Activation. Applications running on JDK 11+ should not rely on these classes being provided by the JDK.

This creates two separate tasks:
1. Declare API/runtime dependencies explicitly.
2. Select the `javax` or `jakarta` generation compatible with the framework.

JDK 11 does not automatically mean you must use Jakarta packages. A legacy application running Spring Boot 2/Spring-WS 3 may still need JAXB 2 `javax` dependencies. Jakarta package migration is a separate ecosystem compatibility step.

## 5. JAXB: API, Implementation, and Generated Classes

JAXB consists of API types/annotations, a runtime implementation, and code generated from XSD. Changing only one part can leave type mismatches.

### 5.1. Before and After Import Migration

~~~java
// JAXB javax generation
import javax.xml.bind.JAXBContext;
import javax.xml.bind.Marshaller;
import javax.xml.bind.Unmarshaller;
import javax.xml.bind.annotation.XmlElement;
import javax.xml.bind.annotation.XmlRootElement;
import javax.xml.bind.annotation.XmlType;
~~~

~~~java
// JAXB Jakarta generation
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;
import jakarta.xml.bind.Unmarshaller;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;
~~~

The annotations share similar names but belong to different type systems. A class with `jakarta` `@XmlRootElement` will not be recognized as a `javax` JAXB annotation by a JAXB 2 `javax` runtime.

### 5.2. Separating API and Runtime

With the newer Jakarta JAXB generation, applications typically need both the API and a provider implementation. Example Maven dependencies using current artifact coordinates:

~~~xml
<dependency>
  <groupId>jakarta.xml.bind</groupId>
  <artifactId>jakarta.xml.bind-api</artifactId>
</dependency>

<dependency>
  <groupId>org.glassfish.jaxb</groupId>
  <artifactId>jaxb-runtime</artifactId>
  <scope>runtime</scope>
</dependency>
~~~

Versions should be managed by the Spring Boot BOM or a compatible BOM chosen by the project. Do not copy random versions or override versions already managed by the framework without checking dependency convergence.

### 5.3. Regenerating Models from XSD

Generated JAXB sources may contain:
- JAXB imports.
- `XmlAccessorType`/`XmlType`/`XmlElement` annotations.
- `ObjectFactory` and `JAXBElement`.
- `XmlAdapter`.
- Package-level `XmlSchema` annotation.
- Generated comments/tool versions.

When changing the JAXB generation, prefer configuring a matching XJC toolchain to regenerate from XSD. Do not hand-edit hundreds of generated files only for the next build to overwrite them. Verify output packages, bindings, and generated source target namespaces.

### 5.4. Binding Customizations

External JAXB binding files or XJC plugins may depend on the binding schema namespace/version and toolchain. Check:
- Binding file version/namespace.
- Whether XJC plugins support the target JAXB generation.
- Adapter class imports.
- Generated class package names.
- Episode files/shared schema generation.
- Build reproducibility between developers and CI.

JAXB 2 and JAXB 3/4 tooling must not be assumed to be interchangeably compatible.

## 6. Spring-WS Marshaller and Unmarshaller

A typical Spring-WS configuration uses `Jaxb2Marshaller`. On the Jakarta stack, the marshaller/provider must handle Jakarta JAXB annotations and APIs.

~~~java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SoapBindingConfiguration {

    @Bean
    Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.jakarta");
        marshaller.setMtomEnabled(true);
        return marshaller;
    }
}
~~~

The Spring-WS/Spring OXM generation must match the JAXB API line. Do not use a marshaller class from a `javax` framework generation with an unsupported Jakarta JAXB runtime.

### 6.1. Test Both Directions

- Marshal a Java request DTO to XML.
- Unmarshal an XML response to a Java DTO.
- Marshal the server response.
- Unmarshal the request at the endpoint.
- Validate schemas during marshaling/unmarshaling if configured.
- Optional/nil values, collections, enums, and date/time types.
- `JAXBElement`/`ObjectFactory` paths.
- MTOM/`DataHandler` if the contract uses attachments.

Passing in one direction does not prove compatibility in the other.

## 7. SAAJ: SOAP Message API and Provider

SAAJ provides `SOAPMessage`, `SOAPPart`, `SOAPEnvelope`, `SOAPHeader`, and `SOAPBody` APIs. The package changes from `javax.xml.soap` to `jakarta.xml.soap` when moving to the Jakarta generation.

### 7.1. Import Migration

~~~java
// Before
import javax.xml.soap.MessageFactory;
import javax.xml.soap.SOAPMessage;
import javax.xml.soap.SOAPEnvelope;
import javax.xml.soap.SOAPBody;
~~~

~~~java
// After
import jakarta.xml.soap.MessageFactory;
import jakarta.xml.soap.SOAPMessage;
import jakarta.xml.soap.SOAPEnvelope;
import jakarta.xml.soap.SOAPBody;
~~~

### 7.2. API Dependency and Implementation

Commonly used Jakarta SOAP API artifact:

~~~xml
<dependency>
  <groupId>jakarta.xml.soap</groupId>
  <artifactId>jakarta.xml.soap-api</artifactId>
</dependency>
~~~

You need a runtime-compatible SAAJ implementation, such as the Jakarta-line Metro SAAJ implementation:

~~~xml
<dependency>
  <groupId>com.sun.xml.messaging.saaj</groupId>
  <artifactId>saaj-impl</artifactId>
  <scope>runtime</scope>
</dependency>
~~~

Versions must match the API/framework and be managed by the corresponding BOM. Do not add only the API jar and omit the provider implementation.

### 7.3. Provider Discovery

`MessageFactory.newInstance()` and related factory APIs rely on provider discovery. Common errors:
- No SAAJ provider found.
- An older provider pulled in transitively ahead of the new provider.
- Incompatible service loader metadata.
- An app server classloader loading a `javax` implementation instead of Jakarta.
- Incompatible major versions between API and implementation.

Test creating `SOAPMessage`, reading/writing the Envelope, Header/Body, and handling SOAP Faults on the actual runtime. On app servers, check classloading precedence/modules because the container may supply its own API/provider.

## 8. Activation: DataHandler and MIME Content

Activation provides `DataHandler`, `DataSource`, `CommandMap`, and MIME type abstractions. In SOAP, Activation typically appears when handling attachments, MTOM/XOP, or binary payloads.

### 8.1. Import Migration

~~~java
// Before
import javax.activation.DataHandler;
import javax.activation.DataSource;
import javax.activation.FileDataSource;
~~~

~~~java
// After
import jakarta.activation.DataHandler;
import jakarta.activation.DataSource;
import jakarta.activation.FileDataSource;
~~~

### 8.2. API and Provider

Jakarta Activation API:

~~~xml
<dependency>
  <groupId>jakarta.activation</groupId>
  <artifactId>jakarta.activation-api</artifactId>
</dependency>
~~~

A common provider implementation in the Jakarta ecosystem is Angus Activation:

~~~xml
<dependency>
  <groupId>org.eclipse.angus</groupId>
  <artifactId>angus-activation</artifactId>
  <scope>runtime</scope>
</dependency>
~~~

Select versions per the framework BOM/compatibility line. Verify the API artifact and runtime provider are loaded from the same generation. Never allow `javax.activation.DataHandler` to enter a code path expecting `jakarta.activation.DataHandler`.

### 8.3. MTOM/DataHandler Integration

When using MTOM, test:
- `DataHandler` opens the stream properly and returns the expected content type.
- Attachments are serialized as MIME parts.
- `Content-ID` and XOP `Include` link properly.
- Streams are closed according to the ownership contract.
- Large attachments exhibit the expected buffering/spooling behavior.
- Both client and server use a Jakarta Activation-compatible stack.
- WS-Security policies protect attachments as required.

Do not assume changing `DataHandler` imports is sufficient; the message factory, marshaller, and transport must also support it.

## 9. Dual Namespaces: Java Imports vs. XML Contract

A common migration mistake is changing Java packages and then changing XML namespaces or WSDL/XSD imports as well. The two are independent:

- The Java package defines the types used at compile/runtime.
- The XML namespace URI defines the `QName` on the wire.
- The XSD/WSDL `targetNamespace` is the contract identifier.
- JAXB's package-level `@XmlSchema` annotation maps the Java model to the XML namespace.

Example of a Jakarta annotation preserving the existing business namespace:

~~~java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package com.example.orders.jakarta;
~~~

Changing the Java package from `com.example.orders.generated` to `com.example.orders.jakarta` does not require changing `urn:example:orders:v1`. If the contract stays unchanged, XML requests and responses must remain equivalent before and after migration.

### 9.1. Wire Compatibility Testing

Save redacted legacy SOAP fixtures, then compare:
- Root/body `QName`.
- Element order and namespaces.
- Attribute presence.
- Nil/absent/default semantics.
- Decimal/date/time lexical representation.
- SOAP Header/Action.
- SOAP Fault details.
- MIME/MTOM attachment references.

Do not compare literal prefixes; compare namespace URIs and local names.

## 10. Dependency Convergence: Finding Leftover javax and Mixed Jakarta

An application can pull in dependencies through multiple libraries: Spring-WS, WSS4J, JAXB plugins, SAAJ providers, Activation, servlet container, logging, or partner SDKs.

### 10.1. Inspecting the Dependency Tree

Maven:

~~~bash
mvn dependency:tree
~~~

You can filter by relevant groups/artifacts:

~~~bash
mvn dependency:tree -Dincludes=javax.xml.bind:*,jakarta.xml.bind:*,javax.xml.soap:*,jakarta.xml.soap:*,javax.activation:*,jakarta.activation:*
~~~

Filter syntax depends on Maven/plugin versions; if it fails to match, export the full dependency tree and search for the group/artifact IDs manually. With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Check both `compileClasspath` and `runtimeClasspath`. A dependency might compile cleanly yet lack a provider at runtime.

### 10.2. Using Maven Enforcer / Gradle Constraints

Use dependency convergence/upper-bound rules or constraints to avoid multiple versions of the same API/provider. However, `javax` and `jakarta` have different group/artifact IDs, so standard convergence rules will not automatically detect them as two generations of the same conceptual API. You need explicit scans and policies forbidding the old namespace in migrated modules.

### 10.3. Searching for Package References

Search across:
- Main sources.
- Test sources.
- Generated source directories.
- XJC binding files/plugins.
- Reflection strings/class names.
- `META-INF/services` provider files.
- XML Spring configuration.
- OSGi/module descriptors if present.
- Shaded/relocated dependencies.

Do not replace every `javax` occurrence. Build an allowlist for Java SE packages that stay unchanged, such as `javax.xml.namespace`, `javax.xml.transform`, `javax.xml.parsers`, `javax.xml.validation`, `javax.xml.stream`, and `javax.xml.xpath`.

## 11. Handling Legacy Dependencies Without a Jakarta Release

If a partner SDK library only provides `javax` JAXB/SAAJ APIs, you cannot pass Jakarta types directly through its public methods. Options include:
1. Upgrading the library to a release with Jakarta support.
2. Replacing it with a compatible library.
3. Isolating the legacy component in a separate module/process.
4. Using an adapter that converts via XML/bytes at an isolated boundary, if semantics and security allow.
5. Deferring migration of that module if the dependency is a hard blocker.

Do not try to force both `javax` and `jakarta` implementations into the same object graph and cast between them. When bridging is necessary, serialize contract XML across a separate boundary, re-validate it, and check performance/security.

### 11.1. Do Not Use Bytecode Transformers Blindly

Some tools can transform namespaces in bytecode. Transformation does not automatically guarantee:
- Service provider descriptors were updated.
- Reflection/resource strings were updated.
- Generated code/plugins are supported.
- Third-party runtime behavior remains compatible.
- Signature/security providers work properly.
- XML bindings are unaltered.

If using a transformer for legacy migration, verify output, provenance, and regression tests for each library. Prefer Jakarta-native artifacts.

## 12. Do Not Confuse JAX-WS and Other SOAP APIs

This lesson focuses on JAXB, SAAJ, and Activation within Spring-WS. JAX-WS is a separate API and is not synonymous with Spring Web Services. If the project also uses JAX-WS/`wsimport`/`Endpoint`/`Dispatch`, a separate migration workstream is required for those APIs and tooling.

Similarly, `javax.servlet` moves to `jakarta.servlet` in the Jakarta Servlet generation, which is a separate scope. With Spring Boot 3/Spring Framework 6, the web container and servlet-related dependencies must also be Jakarta-compatible. Do not migrate only JAXB/SAAJ and overlook the web runtime.

## 13. Safe Step-by-Step Migration Process

### Step 1 — Inventory

Record JDK, Boot, Spring Framework, Spring-WS, JAXB, SAAJ, Activation, WSS4J, servlet container, XJC plugins, and partner libraries. Save the baseline dependency tree.

### Step 2 — Lock in Target Platform

Select a Jakarta-compatible Spring Boot/Spring Framework/Spring-WS generation. Verify minimum JDK, servlet container, and Jakarta API levels before editing imports.

### Step 3 — Upgrade the Framework Platform

Upgrade Spring Boot/Framework/WS together with their managed dependency group. Compile and resolve framework breaking changes separately from wire-contract changes whenever possible.

### Step 4 — Align JAXB/SAAJ/Activation

Swap APIs and implementations of the same generation. Use a BOM or unified dependency management; exclude legacy `javax` transitive artifacts when new dependencies require Jakarta and no code paths remain on legacy APIs.

### Step 5 — Regenerate JAXB Classes

Update XJC/toolchain, binding files, and plugins. Compare output packages/annotations, compile generated sources, and avoid bulk manual edits.

### Step 6 — Update Application Imports

Change only migrated packages: JAXB, SAAJ, and Activation (along with other Jakarta APIs required by the target framework). Keep Java SE `javax.xml.*` and `org.w3c.dom`/`org.xml.sax`.

### Step 7 — Verify Provider Discovery

Initialize `JAXBContext`, `Marshaller`, `Unmarshaller`, SAAJ `MessageFactory`, and Activation `DataHandler`/`DataSource`. Test classloaders on the exact target runtime/container.

### Step 8 — Run Contract Regression

Compare SOAP requests/responses, WSDL/XSD, SOAP Faults, namespaces, MTOM attachments, and WS-Security behavior. Preserve the wire contract if the migration does not intend to alter it.

### Step 9 — Integration/Performance Tests

Run embedded/container HTTP tests, test certificates, attachment workloads, memory/concurrency checks, and partner interoperability.

### Step 10 — Rollout and Rollback

Deploy to canary/staging, monitor startup/provider logs, latency/fault rates, partner traffic, and class loading. Retain the baseline artifacts/dependency locks for rollback.

## 14. Sample Jakarta Dependency Baseline

Illustrative subset of dependencies (versions managed by BOM/parent):

~~~xml
<dependencies>
  <dependency>
    <groupId>jakarta.xml.bind</groupId>
    <artifactId>jakarta.xml.bind-api</artifactId>
  </dependency>

  <dependency>
    <groupId>org.glassfish.jaxb</groupId>
    <artifactId>jaxb-runtime</artifactId>
    <scope>runtime</scope>
  </dependency>

  <dependency>
    <groupId>jakarta.xml.soap</groupId>
    <artifactId>jakarta.xml.soap-api</artifactId>
  </dependency>

  <dependency>
    <groupId>com.sun.xml.messaging.saaj</groupId>
    <artifactId>saaj-impl</artifactId>
    <scope>runtime</scope>
  </dependency>

  <dependency>
    <groupId>jakarta.activation</groupId>
    <artifactId>jakarta.activation-api</artifactId>
  </dependency>

  <dependency>
    <groupId>org.eclipse.angus</groupId>
    <artifactId>angus-activation</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

This is a suggested dependency inventory, not a requirement to add all artifacts to every application. The framework BOM may already provide some APIs/providers; declare only what is needed and avoid duplicate versions. Verify compatibility across the JAXB runtime, SAAJ implementation, Activation provider, and chosen Spring-WS line.

## 15. Post-Migration Testing

### 15.1. Compile/Import Checks

- No remaining `javax` JAXB imports in the Jakarta module.
- No remaining `javax` SAAJ imports.
- No remaining `javax` Activation imports.
- Java SE `javax.xml.*` imports remain valid.
- Generated sources use the correct annotation namespace.
- No duplicate API classes coming from shaded libraries.

### 15.2. Runtime/Provider Smoke Tests

Verify:
- `JAXBContext.newInstance` creates the context.
- `Marshaller` marshals requests.
- `Unmarshaller` reads response fixtures.
- SAAJ `MessageFactory` creates `SOAPMessage`.
- SOAP Envelope/Header/Body can be read and written.
- Activation `DataHandler` opens streams.
- MTOM/MIME attachments serialize/deserialize if used.
- Provider discovery works inside the packaged artifact/container.

### 15.3. Spring-WS Integration Tests

Run:
- SOAP 1.1 and SOAP 1.2 per supported contracts.
- Endpoints receiving requests and returning responses.
- Clients calling over real HTTP transport.
- Request/response XSD validation.
- SOAP Fault mapping.
- Interceptor chains and WS-Security.
- Certificate/key loading.
- MTOM attachments and cleanup.
- WSDL/XSD publication.

### 15.4. Wire Compatibility

If not intentionally changing the contract, compare XML fixtures before/after migration. Assert `QName`/namespace/sequence/value semantics; compare MIME structure and attachment checksums when using MTOM. Prefix/whitespace serialization may differ, but XML infoset and contract semantics must stay intact.

## 16. Common Migration Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Package `jakarta` does not exist | Missing API dependency or wrong version | Align BOM/API dependencies |
| `NoSuchMethodError` in JAXB | API/runtime generation mismatch | Verify JAXB API and provider share the same line |
| `ClassCastException` between `JAXBElement` | `javax` and `jakarta` types mixed | Identify boundary and remove legacy dependency |
| JAXB ignores annotations | Generated model uses `javax` annotations while runtime is Jakarta | Regenerate code |
| Provider not found for SAAJ | Only API present, missing implementation | Add a compatible SAAJ provider |
| `MessageFactory` fails at startup | Provider discovery/classloader conflict | Check service loader and container libraries |
| `DataHandler` fails to resolve | Activation API/provider missing or wrong namespace | Align Activation API/runtime |
| MTOM attachments lost | Incompatible message factory/marshaller/transport | Inspect MIME wire message and providers |
| Build passes, packaged app fails | Wrong runtime dependency scope/packaging | Check `runtimeClasspath` and deployable artifact |
| SOAP XML changes unexpectedly | JAXB binding/namespace annotations changed | Compare wire fixtures and `package-info` |
| `javax.xml.namespace` fails to compile after global replace | Java SE package renamed by mistake | Restore Java SE packages |
| WSS4J/security interceptor fails | Security stack not yet on the same Jakarta generation | Align WSS4J/Spring-WS dependencies and providers |

### 16.1. NoSuchMethodError and ClassCastException

These typically indicate that the runtime classpath differs from the compile classpath or two API generations are present simultaneously. Inspect class origin/classloader and the dependency tree. Do not simply keep adding jars until the error disappears; that can introduce further conflicts.

### 16.2. Provider Discovery Failure

Check:
- Whether the runtime artifact includes the implementation.
- Whether `META-INF/services` matches the API generation.
- Whether container classloaders override app libraries.
- Whether duplicate implementations exist.
- Whether dependency shading stripped service metadata.

## 17. Case Study: Boot 2 App Migrated to Boot 3 Fails to Start SOAP Endpoint

### 17.1. Symptoms

After upgrading Spring Boot and Spring Framework to the Jakarta generation, the server fails while creating `JAXBContext` or SAAJ `MessageFactory`. Generated DTOs still import `javax.xml.bind.annotation`. Another module still pulls in `javax.activation`, while the endpoint uses Jakarta `DataHandler`.

### 17.2. Root Causes

- The framework generation moved to Jakarta, but the JAXB model was not regenerated.
- JAXB API and runtime belong to different generations.
- SAAJ API was added without an implementation.
- Activation API/provider were misaligned.
- Transitive dependencies retained legacy APIs.
- Some Java SE `javax.xml` imports were mistakenly altered during an automated refactor.
- Container/shared libraries loaded an older provider.

### 17.3. Resolution Workflow

1. Capture the post-upgrade dependency tree/`runtimeClasspath`.
2. Identify the origin jars of JAXB/SAAJ/Activation APIs and providers.
3. Regenerate JAXB from XSD using Jakarta-compatible XJC.
4. Fix JAXB/SAAJ/Activation imports while preserving Java SE `javax.xml.*`.
5. Align BOM/API/runtime dependencies.
6. Verify provider discovery inside the packaged app.
7. Run marshal/unmarshal/`SOAPMessage`/MTOM smoke tests.
8. Run SOAP HTTP integration tests and the wire compatibility suite.
9. Deploy canary and monitor faults/startup/partner metrics.

### 17.4. Closure Criteria

- Application context starts without provider/classloading errors.
- JAXB and SAAJ factories initialize successfully.
- Generated DTOs use Jakarta annotations.
- Java SE XML package imports remain untouched.
- SOAP wire contract preserves committed semantics.
- Attachments and WS-Security continue working.
- No legacy `javax` JAXB/SAAJ/Activation remains on the runtime path of migrated modules.

## 18. Self-Study Exercises

**Exercise 1 — QName:** After migration, must `javax.xml.namespace.QName` be changed to `jakarta.xml.namespace.QName`?

**Answer:** No. `QName` remains `javax.xml.namespace.QName` as part of Java SE.

**Exercise 2 — JAXB:** Source imports changed to `jakarta.xml.bind`, but generated annotations are still `javax`. Will the Jakarta runtime recognize the old annotations?

**Answer:** Do not assume so. Regenerate the model with a Jakarta toolchain or use a generation compatible with the runtime.

**Exercise 3 — SOAP Envelope:** Must the SOAP 1.1 namespace URI change when the SAAJ package changes?

**Answer:** No. Java API packages and SOAP XML namespaces are separate concerns.

**Exercise 4 — JDK 11:** Is JAXB always built into JDK 11?

**Answer:** No. Java EE modules such as JAXB were removed from the JDK starting in Java 11; dependencies must be declared explicitly.

**Exercise 5 — SAAJ:** Is adding only `jakarta.xml.soap-api` sufficient for `MessageFactory` to work?

**Answer:** Not necessarily. You need a compatible provider implementation and working provider discovery.

**Exercise 6 — Activation:** Can a `javax` `DataHandler` be passed directly to an API expecting a `jakarta` `DataHandler`?

**Answer:** No. They are two distinct Java types.

**Exercise 7 — Spring-WS:** Can you keep Spring-WS 3 and upgrade only the JAXB runtime to Jakarta?

**Answer:** You should not. Align the framework generation with the chosen Jakarta baseline; Spring-WS 4 belongs to the Spring 6/Jakarta ecosystem.

**Exercise 8 — Global replace:** Can you replace every `javax.` string with `jakarta.` across the repository?

**Answer:** No. That will break Java SE packages like `javax.xml.transform`, `javax.xml.parsers`, and `javax.xml.namespace`.

**Exercise 9 — Wire contract:** Does changing generated class packages automatically change the WSDL `targetNamespace`?

**Answer:** Not automatically. Check JAXB `@XmlSchema` mapping and wire fixtures; keep the namespace URI if the contract is unchanged.

**Exercise 10 — Runtime error:** Compilation passes, but production throws `ClassCastException` between `JAXBElement`. What should you inspect?

**Answer:** Look for duplicate `javax`/`jakarta` types, runtime class origins, generated sources, and transitive dependencies.

**Exercise 11 — MTOM:** After updating Activation imports, attachments still fail. What should you inspect?

**Answer:** `MessageFactory`, marshaller, SAAJ/Activation providers, MIME transport, `Content-ID`, and the actual wire payload.

**Exercise 12 — Legacy SDK:** A partner SDK only offers `javax` APIs. Can you cast to Jakarta?

**Answer:** No. Upgrade the SDK, isolate the legacy module, or create a validated XML/bytes conversion boundary.

## 19. Migration Acceptance Checklist

### Platform alignment
- [ ] JDK and Spring Boot/Spring Framework/Spring-WS target versions locked in.
- [ ] Servlet container and Jakarta level compatible.
- [ ] BOM/dependency management manages APIs and implementations.
- [ ] WSS4J/XML security libraries belong to a compatible generation.

### Package scope
- [ ] JAXB imports migrated to `jakarta.xml.bind`.
- [ ] JAXB annotations/adapters/generated classes migrated in sync.
- [ ] SAAJ imports migrated to `jakarta.xml.soap`.
- [ ] Activation imports migrated to `jakarta.activation`.
- [ ] `javax.xml.namespace`/transform/parsers/validation/stream/xpath preserved.
- [ ] `org.w3c.dom` and `org.xml.sax` preserved.
- [ ] No global replacement of XML namespace URIs in WSDL/XSD/SOAP.

### Runtime and code generation
- [ ] JAXB API and runtime provider compatible.
- [ ] SAAJ API and implementation provider compatible.
- [ ] Activation API and implementation compatible.
- [ ] XJC/binding files/plugins support Jakarta generation.
- [ ] Generated sources regenerated rather than temporarily hand-edited.
- [ ] Dependency tree does not mix legacy APIs in migrated modules.
- [ ] Provider discovery/classloader verified in packaged runtime.

### Contract and security regression
- [ ] JAXB marshal/unmarshal tests pass.
- [ ] SAAJ `MessageFactory`/Envelope/Header/Body tests pass.
- [ ] WSDL/XSD publication preserves contract semantics.
- [ ] SOAP 1.1/1.2, Faults, and interceptors tested.
- [ ] MTOM/Activation/`DataHandler` attachments tested if used.
- [ ] WS-Security, certificates, and signed coverage remain functional.
- [ ] HTTP integration and partner interoperability tests pass.
- [ ] Rollback baseline and canary monitoring in place.

**Key takeaway:** migrating `javax` to `jakarta` in Spring-WS is a migration of Java APIs and the runtime ecosystem. JAXB, SAAJ, and Activation change packages; Java SE XML APIs such as `QName`, transform, parsers, validation, StAX, DOM, and SAX keep their existing packages. Align Spring Boot/Spring Framework/Spring-WS, API, and provider versions; regenerate JAXB classes with compatible tooling; verify dependencies/classloaders; and prove that SOAP wire contracts, attachments, Faults, and WS-Security preserve their committed behavior.
