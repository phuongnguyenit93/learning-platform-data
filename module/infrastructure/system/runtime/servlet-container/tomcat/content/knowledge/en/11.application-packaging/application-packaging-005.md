# META-INF and Application Metadata

A Java web application packaged as a WAR does not contain only classes, libraries, and web pages. Alongside directories such as WEB-INF/classes and WEB-INF/lib, a WAR package can also contain a META-INF directory with files describing how the application is built, deployed, component-discovered, and integrated with libraries.

In Tomcat, META-INF appears at different levels, and each location carries its own meaning. META-INF/context.xml at the WAR root can provide a Tomcat-specific Context descriptor; META-INF/web-fragment.xml inside a JAR in WEB-INF/lib declares components per the Servlet spec; META-INF/services registers implementations for the Java Service Provider Interface; and META-INF/MANIFEST.MF describes archive metadata.

Placing metadata in the right location enables Tomcat and frameworks to discover components properly. Putting it at the wrong level, misnaming files, or packaging the wrong dependencies can prevent ServletContainerInitializer from running, stop Filters from registering, cause tag libraries not to be found, or leak environment-specific configuration into the artifact.

## 1. WAR Structure and META-INF Locations

A WAR is a structured ZIP archive for web applications. Basic structure:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── META-INF/
│   ├── MANIFEST.MF
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/...
    └── lib/
        ├── orders-service.jar
        ├── reporting-library.jar
        └── database-driver.jar
~~~

Two META-INF areas are commonly confused:

1. META-INF at the WAR root holds archive metadata or container-supported deployment configuration.
2. META-INF inside each JAR in WEB-INF/lib holds that library's metadata, such as web-fragment.xml, services, TLDs, and the JAR's own manifest.

For example, the following files reside inside the JAR:

~~~text
WEB-INF/lib/reporting-library.jar
└── META-INF/
    ├── MANIFEST.MF
    ├── web-fragment.xml
    ├── services/
    │   └── jakarta.servlet.ServletContainerInitializer
    └── resources/
        └── reporting/
            └── report.css
~~~

Do not move web-fragment.xml from inside a JAR out to META-INF at the WAR root expecting the Servlet container to read it as a web fragment. Location and archive level are part of the metadata discovery rules.

## 2. META-INF/MANIFEST.MF

Manifest is the standard metadata file of a Java archive. For a WAR, the manifest typically sits at META-INF/MANIFEST.MF at the archive root; each library JAR also has its own manifest.

The manifest uses name/value attribute pairs to describe the archive. An example:

~~~text
Manifest-Version: 1.0
Implementation-Title: Orders Web Application
Implementation-Version: 2.4.1
Implementation-Vendor: Example Engineering
Build-Jdk-Spec: 17
Created-By: Maven JAR Plugin
~~~

Common attributes:

| Attribute | Meaning |
|---|---|
| Manifest-Version | Manifest format version; typically 1.0 |
| Main-Class | Class with a main method to run an executable archive; typically plays no role in starting a WAR inside Tomcat |
| Class-Path | List of dependent archives per Java launcher/classloader manifest mechanism; should not be used as the primary way to declare web libraries |
| Specification-Title / Specification-Version | Metadata about the specification implemented by the archive |
| Implementation-Title / Implementation-Version | Name and version of the implementation |
| Implementation-Vendor | Provider/vendor of the implementation |
| Build-Jdk-Spec | Java specification version used when building, if recorded by the build tool |
| Sealed | Declares whether packages in the archive are sealed, per Java archive rules |

The manifest can contain useful metadata for inventory, diagnostics, and build traceability. It does not replace web.xml, Context descriptors, or Tomcat runtime configuration.

### 2.1. Do Not Use Manifest Instead of WEB-INF/lib

A packaging mistake is listing JAR names in the Class-Path attribute without placing dependencies in WEB-INF/lib. Tomcat's web application class lookup relies on the webapp classloader and application structure. To manage application dependencies cleanly, place required JARs in WEB-INF/lib or use a container/classloader mechanism designed and tested for that environment.

Do not rely on manifest Class-Path to pull an arbitrary library from a directory outside the WAR into the webapp. Relative paths, permissions, classloader mechanics, and deployment methods can make behavior diverge from expectations.

### 2.2. Build Metadata Is Not Secrets

Manifest is suitable for recording version, commit/build identifiers, or non-sensitive release information. Do not write passwords, tokens, private keys, JDBC credentials, or secret data into the manifest. The manifest lives inside the artifact and can generally be read by anyone able to download the WAR or JAR.

Build information should stay consistent with the release system. For example, Implementation-Version can be the application version; a custom attribute such as Build-Commit can hold the commit hash. Avoid recording sensitive production environment information inside an artifact shared across environments.

## 3. META-INF/context.xml: Tomcat's Context Descriptor

Tomcat can read a Context descriptor packaged inside the WAR at:

~~~text
META-INF/context.xml
~~~

This file is Tomcat-specific configuration, not a standard Jakarta Servlet deployment descriptor. It can contain Context settings such as Resource, Environment, ResourceLink, CookieProcessor, or deployment attributes.

Minimal example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
~~~

Tomcat's Host has deployment attributes such as deployXML to control processing of packaged Context descriptors. Environment policy may disable reading descriptors from applications to prevent a WAR from supplying container configuration unapproved by administrators.

### 3.1. External Context Descriptor vs. Descriptor Inside the WAR

Tomcat also supports external descriptors in the Host configuration directory:

~~~text
$CATALINA_BASE/conf/<engine>/<host>/<app>.xml
~~~

For example:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

When a corresponding external descriptor exists, Tomcat prioritizes the external configuration according to its deployment rules. This allows keeping the same WAR across dev, staging, and production while each environment provides its own DataSource, data paths, and Context settings.

The deployXML and copyXML attributes affect whether Tomcat reads or copies packaged Context descriptors. Exact behavior should be verified against documentation for the specific version and Host configuration. Do not assume META-INF/context.xml is always used merely because it is inside the WAR.

### 3.2. Should Environment Information Be Packaged in context.xml?

You may package a secret-free Context descriptor if the application is deployed to a Tomcat environment that explicitly permits this pattern. However, values like JDBC URL, username, password, file paths, internal endpoints, or pool sizing typically vary by environment.

For production, it is usually better to manage the Context descriptor outside the artifact and supply secrets via an appropriate mechanism. This enables:

- Avoiding WAR rebuilds just to change connection details.
- Keeping credentials out of source control and artifacts.
- Managing configuration read permissions per operational account.
- Reviewing and auditing environment configuration changes independently of application releases.

## 4. META-INF/web-fragment.xml in Libraries

The Servlet specification allows a web library to package metadata in:

~~~text
META-INF/web-fragment.xml
~~~

This file must reside at the root of META-INF inside a JAR placed in WEB-INF/lib. It allows the library to declare web components such as Servlets, Filters, Listeners, mappings, context parameters, and related metadata.

Example JAR structure:

~~~text
WEB-INF/lib/audit-web.jar
├── com/example/audit/AuditFilter.class
└── META-INF/
    └── web-fragment.xml
~~~

Example fragment content:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-fragment xmlns="https://jakarta.ee/xml/ns/jakartaee"
              xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
              xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-fragment_6_0.xsd"
              version="6.0">
    <name>audit-web</name>
    <filter>
        <filter-name>auditFilter</filter-name>
        <filter-class>com.example.audit.AuditFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>auditFilter</filter-name>
        <url-pattern>/*</url-pattern>
    </filter-mapping>
</web-fragment>
~~~

Fragments let libraries self-describe the components to register instead of requiring the application to copy every declaration into web.xml. This is how many frameworks and libraries integrate with a Servlet container.

### 4.1. Web Fragment Ordering

If multiple JARs contain web-fragment.xml, the Servlet container must build an effective order according to the Servlet specification rules. An application can use absolute-ordering in web.xml to specify which fragments are considered and their order; relative ordering in fragments can also describe before/after relationships.

Ordering matters when multiple fragments declare listeners, filters, or order-sensitive components. Do not rely on the JAR listing order in the build system if the application needs deterministic initialization order.

Example absolute-ordering:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <absolute-ordering>
        <name>audit-web</name>
        <name>metrics-web</name>
    </absolute-ordering>
</web-app>
~~~

When using absolute-ordering, unlisted fragments can be excluded from the merging process per specification rules. Check the impact on libraries that rely on fragments for self-registration.

### 4.2. metadata-complete

The metadata-complete attribute in web.xml allows an application to indicate that the deployment descriptor already contains the required metadata and the container does not need to scan annotations or web fragments per the corresponding Servlet specification rules.

This can be an optimization in applications where all components are explicitly declared via descriptor, but it can drop Filters, Servlets, Listeners, or initializers that libraries expect to be discovered. Enable it only after inventorying metadata from all dependencies and testing startup.

## 5. META-INF/services and Java Service Provider Interface

Java Service Provider Interface (SPI) enables a library to supply an implementation for an interface without the application needing to know the concrete class. Providers are registered via a file in:

~~~text
META-INF/services/<fully-qualified-interface-name>
~~~

For example, a library registering a ServletContainerInitializer for Jakarta Servlet:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

The file content is the implementation class name:

~~~text
com.example.bootstrap.AuditInitializer
~~~

For legacy Servlet platforms using the javax namespace, the corresponding service file name is:

~~~text
META-INF/services/javax.servlet.ServletContainerInitializer
~~~

The interface name in the service file must match the runtime namespace. A JAR that only registers jakarta.servlet.ServletContainerInitializer will not be found by a legacy Servlet container looking for providers of javax.servlet.ServletContainerInitializer.

### 5.1. ServletContainerInitializer

ServletContainerInitializer (SCI) is an extension point introduced in Servlet 3.0+. The container discovers SCIs through the service provider mechanism and calls onStartup during application initialization. An SCI can receive classes matching @HandlesTypes and register Servlets, Filters, Listeners, or other configuration using the ServletContext API.

Skeleton implementation example:

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import java.util.Set;

public class AuditInitializer implements ServletContainerInitializer {
    @Override
    public void onStartup(Set<Class<?>> classes, ServletContext context)
            throws ServletException {
        context.setInitParameter("audit.enabled", "true");
    }
}
~~~

For the container to discover the class above, the JAR must include a service provider file with the exact name and content. If the file is placed in the wrong directory, has a misspelled interface name, or uses the wrong namespace, the SCI will not be discovered.

### 5.2. Java SPI and ServiceLoader

Many libraries use SPI independently of Servlet, such as JDBC drivers, logging providers, JSON providers, or framework interface implementations. Applications can use ServiceLoader to locate providers by classloader:

~~~java
ServiceLoader<MyCodec> codecs = ServiceLoader.load(MyCodec.class);
for (MyCodec codec : codecs) {
    // Select the appropriate provider per application policy.
}
~~~

Whether a provider is visible depends on the classloader used to invoke ServiceLoader and the JAR's location. If the library is in WEB-INF/lib, the provider usually belongs to the web application scope; if Tomcat needs the provider at the container level, the library must reside in a classloader used by container components.

Do not arbitrarily copy a library's service file into the WAR without understanding which classloader loads the provider. Multiple libraries may simultaneously provide the same interface; discovery order should not be used as the selection mechanism if the application requires deterministic choice.

## 6. META-INF/resources: Web Resources in JAR Libraries

The Servlet specification allows JARs in WEB-INF/lib to supply web resources via:

~~~text
META-INF/resources/
~~~

For example:

~~~text
WEB-INF/lib/ui-components.jar
└── META-INF/
    └── resources/
        └── ui/
            ├── theme.css
            └── widgets.js
~~~

The resources can be accessed under application paths, for example:

~~~text
/orders/ui/theme.css
/orders/ui/widgets.js
~~~

Tomcat combines the application's web resources with resources provided by libraries per Servlet rules. This mechanism is useful for UI or component libraries that self-bundle CSS, JavaScript, images, and static assets.

If multiple JARs provide the same resource path, the outcome depends on precedence rules and the container's resource set configuration. Avoid letting two libraries accidentally package the same public path; give each library its own namespace.

Resources in META-INF/resources are content that can be served to clients. Do not place internal configuration files, private keys, credentials, or server-only data here.

## 7. Tag Library Descriptors and JSP Metadata

JSP custom tag libraries can package TLDs in a JAR's META-INF. A TLD describes the tag library URI, tags, functions, and corresponding handler classes.

Example structure:

~~~text
WEB-INF/lib/report-tags.jar
├── com/example/tags/ReportTag.class
└── META-INF/
    └── report.tld
~~~

A JSP application can reference the tag library by the URI declared in the TLD:

~~~jsp
<%@ taglib prefix="report" uri="https://example.com/tags/report" %>
<report:summary />
~~~

The container/JSP engine locates TLDs according to discovery rules and taglib configuration. If the TLD has invalid XML, a mismatched URI, or missing tag handler classes in the JAR, the JSP may fail to compile.

Tag files packaged in a JAR can be placed under META-INF/tags. Distinguish a TLD describing a tag library from tag files implementing tags.

## 8. Framework and Library Metadata

Not every file in META-INF is processed directly by Tomcat. Much metadata is read only by libraries or frameworks during application initialization.

| Metadata | Reader Component | Purpose |
|---|---|---|
| MANIFEST.MF | Java archive/classloading tools and build tools | Archive metadata, version, digests, and manifest attributes |
| context.xml | Tomcat Host/Context deployment | Tomcat-specific Context configuration |
| web-fragment.xml | Servlet container | Declares web components from libraries |
| services/* | Java ServiceLoader or container extension discovery | Registers providers for interfaces |
| resources/* | Servlet web resource handling | Publishes static resources from libraries |
| *.tld | JSP engine | Describes custom tag libraries |
| persistence.xml | JPA provider | Declares persistence units |
| beans.xml | CDI implementation | Metadata and bean discovery mode per CDI |
| spring.factories or AutoConfiguration.imports | Corresponding Spring Boot/framework | Registers factories or auto-configuration by version |

Tomcat is a Servlet container; it does not implement every specification listed above out of the box. For example, persistence.xml only takes effect when the application includes a JPA provider and proper integration configuration. beans.xml requires a CDI implementation; plain Tomcat does not become a CDI container simply because the file exists.

With Spring Boot, auto-configuration metadata has changed across generations. Libraries compatible with newer Spring Boot versions may use META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports instead of the older spring.factories mechanism for auto-configuration. Follow the documentation for your exact framework version.

## 9. Digital Signatures in JAR META-INF

JARs can be digitally signed using files in META-INF, commonly:

~~~text
META-INF/
├── MANIFEST.MF
├── APP.SF
├── APP.RSA
└── APP.DSA
~~~

Filenames can vary by alias and signing algorithm. The .SF file holds digest metadata; the .RSA, .DSA, or .EC file holds the corresponding signature. During verification, tools check the signature and digests of entries in the archive.

Signatures help detect whether an archive or entry was modified after signing and verify the signature against the corresponding certificate/key. A valid signature does not by itself prove the code is safe; you must still evaluate publisher origin, certificate chain, fingerprint, and trust policy.

If you unpack a signed JAR, edit classes/resources, and repackage it, the old signature will no longer be valid. Do not delete signature files to hide verification errors. If a library needs modification, rebuild and re-sign it through a controlled release process.

A WAR may contain multiple signed JARs inside. Each JAR's signature verifies that specific JAR archive; packaging JARs into a WAR does not automatically sign the entire WAR. If you need to verify the integrity of the WAR itself, use checksums or the release pipeline's artifact signing mechanism.

## 10. Packaging Dependencies in the Right Location

Tomcat uses a separate classloader for each web application. Application libraries are typically placed in WEB-INF/lib; application classes live in WEB-INF/classes. Certain libraries that must be shared at the container level must be placed in CATALINA_BASE/lib or CATALINA_HOME/lib by design.

Practical rules:

- Dependencies used by only one application: place in WEB-INF/lib.
- Application classes: place in WEB-INF/classes or an internal JAR in WEB-INF/lib.
- JDBC drivers used by Tomcat-created JNDI DataSources: typically placed in a container-level classloader so the factory can see the driver.
- Libraries shared across multiple applications: place at the container level only when versions and compatibility are controlled; avoid sharing mutable static state across applications.
- Do not package Servlet API or Tomcat implementation JARs into WEB-INF/lib if the container already provides that API; redundant packaging can cause classloader conflicts.

SPI metadata must also live in the same classloader scope as the implementation to be discovered. For example, if an SCI resides in a JAR in WEB-INF/lib, its service file must reside in META-INF/services of that same JAR and use the appropriate Servlet namespace.

## 11. Inspecting WAR and JAR Contents

Before deployment, inspect the artifact structure rather than looking only at the filename.

### 11.1. Listing WAR Contents

With the JDK:

~~~bash
jar tf orders.war
~~~

Or:

~~~bash
unzip -l orders.war
~~~

Verify key paths:

~~~text
META-INF/MANIFEST.MF
META-INF/context.xml
WEB-INF/web.xml
WEB-INF/classes/
WEB-INF/lib/
~~~

Not every application needs all of the files above. For instance, an annotation-based application may omit web.xml; an application without a packaged Context descriptor may omit META-INF/context.xml.

### 11.2. Inspecting Metadata Inside a JAR

For example:

~~~bash
jar tf WEB-INF/lib/audit-web.jar
~~~

Look for entries:

~~~text
META-INF/MANIFEST.MF
META-INF/web-fragment.xml
META-INF/services/
META-INF/resources/
META-INF/*.tld
~~~

If you need to inspect the manifest:

~~~bash
unzip -p WEB-INF/lib/audit-web.jar META-INF/MANIFEST.MF
~~~

If you need to verify a JAR signature:

~~~bash
jarsigner -verify -verbose -certs WEB-INF/lib/signed-library.jar
~~~

Read verification output carefully, especially warnings about expired, self-signed, or untrusted signer certificates. A message stating an archive is signed does not mean the certificate is trusted by your organization.

### 11.3. Post-Deployment Checks

After Tomcat deploys the WAR, verify:

1. Whether the Context reached a successful started state.
2. Whether logs show expected web fragments and ServletContainerInitializers were discovered.
3. Whether Filters, Listeners, and Servlets are registered properly.
4. Whether JNDI resources are created and looked up successfully.
5. Whether static resources in META-INF/resources are accessible at the expected URLs.
6. Whether JSPs/tag libraries compile cleanly.
7. That no ClassNotFoundException or NoClassDefFoundError occurs due to misplaced dependencies.
8. That no signature warnings or classloader leaks appear on undeploy/redeploy.

If metadata is ignored, check archive paths, service provider filenames, Servlet namespace, metadata-complete, absolute-ordering, and the Host's deployXML attribute.

## 12. Complete Artifact Structure Example

Suppose the Orders application uses an audit library providing a Filter, a UI library providing CSS, and a DataSource managed by Tomcat.

~~~text
orders.war
├── META-INF/
│   ├── MANIFEST.MF
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/orders/
    │       ├── OrderServlet.class
    │       └── OrderRepository.class
    └── lib/
        ├── audit-web.jar
        │   ├── com/example/audit/AuditFilter.class
        │   └── META-INF/
        │       ├── web-fragment.xml
        │       └── services/
        │           └── jakarta.servlet.ServletContainerInitializer
        ├── ui-components.jar
        │   └── META-INF/
        │       └── resources/
        │           └── ui/orders.css
        └── json-library.jar
~~~

In this example:

- Manifest records version and build metadata of the WAR.
- Context descriptor can declare JNDI resources if Host allows it; production may replace it with an external descriptor.
- web.xml describes application-level web configuration.
- audit-web.jar packages its Filter and SCI via web fragment/service provider.
- ui-components.jar provides CSS via META-INF/resources.
- Runtime libraries are placed in WEB-INF/lib.

The JDBC driver may be absent from the WAR if the DataSource is created by Tomcat at the container level. In that case, the driver must be placed in a classloader visible to Tomcat's JDBC factory and managed alongside server configuration.

## 13. Common Errors When Packaging META-INF

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Context descriptor has no effect | deployXML disabled or external descriptor takes precedence | Check Host and CATALINA_BASE/conf |
| SCI does not run | Wrong service provider filename, wrong interface package, or wrong namespace | Check META-INF/services in the JAR |
| Filter from library does not appear | web-fragment.xml at wrong level or excluded by ordering/metadata-complete | List JAR contents, check fragment and web.xml |
| Library static resource returns 404 | Resource not under META-INF/resources of a JAR in WEB-INF/lib or wrong URL | Check JAR structure and resource path |
| JSP cannot find custom tag | TLD in wrong location, URI mismatch, or missing handler class | Check TLD, taglib URI, and classpath |
| ClassNotFoundException | Missing dependency or placed in wrong classloader scope | Check WEB-INF/lib and container-level libraries |
| NoSuchMethodError | Two library/API versions conflict | Check dependency tree and duplicate JARs |
| JAR signature invalid | Archive was modified after signing | Verify original artifact and re-sign per process |
| JPA/CDI metadata has no effect | Metadata file exists but provider/integration is missing | Check corresponding framework and implementation |
| App behaves differently across environments | Different Manifest/Context metadata or dependencies | Compare checksums, build metadata, and deploy config |

## 14. Security and Release Management Principles

- Do not place credentials, private keys, or tokens into META-INF or the manifest.
- Do not serve internal files via META-INF/resources.
- Allow packaged Context descriptors only if environment deployment policy permits.
- Keep external configuration and secrets separate from shared artifacts.
- Verify checksums and signatures of dependencies per your organization's supply-chain process.
- Do not modify a signed JAR and continue trusting the old signature.
- Check for duplicate dependency versions and javax/jakarta namespace conflicts.
- Record non-sensitive version/build identifiers for artifact traceability.
- Promote the exact same tested WAR across environments; swap externalized configuration outside the artifact per environment.
- Store release artifact checksums to confirm the exact WAR running in production.

## 15. Summary

META-INF is a metadata container, but its meaning depends on the archive level and the component reading the metadata:

- **META-INF/MANIFEST.MF at WAR root:** archive and build metadata.
- **META-INF/context.xml at WAR root:** Tomcat-specific Context descriptor, subject to Host deployment policy and replaceable by external descriptors.
- **META-INF/web-fragment.xml in a JAR in WEB-INF/lib:** Servlet component declarations from libraries.
- **META-INF/services in a JAR:** provider registrations for Java SPI or ServletContainerInitializer.
- **META-INF/resources in a JAR:** static web resources.
- **META-INF/*.tld:** JSP tag library descriptors.
- **META-INF/*.SF, *.RSA, *.DSA, or *.EC:** metadata for verifying JAR signatures.
- **Files like persistence.xml, beans.xml, or framework metadata:** take effect only when the corresponding provider/framework is integrated.

When a component is not discovered, inspect the WAR/JAR structure, directory level, filenames, API namespace, classloaders, and deployment policy. Proper metadata packaging makes applications repeatable to deploy, easier to verify, and safer across environments.
