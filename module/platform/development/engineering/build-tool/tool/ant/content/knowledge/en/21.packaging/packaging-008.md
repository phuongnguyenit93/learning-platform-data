# The Role of EAR in Existing Java EE or Jakarta EE Systems

EAR (Enterprise Archive) is a deployment packaging format used to bundle multiple components of a Java enterprise application into a single unit. In existing Java EE or Jakarta EE systems, an EAR typically acts as the application-level package: it contains modules such as web applications, EJBs, connectors, and shared libraries, along with metadata describing how those modules belong to the same application.

When working with a system running on an application server, it is important to understand EAR in relation to the overall deployment architecture. An EAR is neither a distinct Java source code type nor a replacement for WAR or JAR. It is an application-level packaging layer that enables the application server to recognize and deploy a collection of modules as a unified enterprise application.

With Apache Ant, the `<ear>` task can produce an EAR package from pre-built modules. Ant is responsible for assembling and packaging files; module loading, component management, resource provisioning, and application execution belong to the application server compatible with the Java EE or Jakarta EE platform used by the project.

## 1. Where Does EAR Fit in Java EE/Jakarta EE Architecture?

An enterprise Java system may consist of multiple layers:

- Web layer: HTTP interfaces, servlets, JSPs, or web frameworks running in a web container.
- Business layer: business logic, potentially using EJBs or other Java components.
- Integration layer: connectivity to external systems, such as JCA resource adapters or integration libraries.
- Persistence layer: database access, transactions, and related services.
- Shared libraries: libraries used by multiple modules within the same application.

These components can be packaged into distinct artifacts:

| Artifact | Role |
|---|---|
| JAR | Java library, EJB module, or application client module depending on contents and metadata |
| WAR | Web application containing web resources, classes, and libraries for the web module |
| RAR | Resource adapter packaged per Java Connector Architecture |
| EAR | Application-level archive combining multiple modules and shared libraries |

For example, a sales system might consist of:

~~~text
Sales platform
   |
   +-- portal.war
   |     +-- web pages and REST/Servlet endpoints
   |
   +-- sales-services.jar
   |     +-- EJBs or business components
   |
   +-- messaging-adapter.rar
   |     +-- resource adapter connecting to a messaging system
   |
   +-- lib/
         +-- shared-domain.jar
         +-- common-logging.jar
~~~

These modules can be packaged into a single `sales-platform.ear` file. The application server deploys the EAR and manages the modules according to its configuration, platform standards, and server policies.

Not every Java application needs an EAR. A standalone web application may only need a WAR. An EAR is useful when an application comprises multiple modules that must be managed as a single unit, requires application-level metadata, or follows an existing enterprise deployment architecture.

## 2. What Problems Does EAR Solve in Existing Systems?

### 2.1. Combining Multiple Modules into One Deployment Unit

In large systems, components are often developed or built separately. A portal might be maintained by the web team, EJB modules by the business logic team, and connectors by the integration team.

If every module is deployed completely independently, operators must manage multiple artifacts and deployment actions. An EAR allows grouping related modules into one application-level package.

This helps to:

- Release one application version containing mutually compatible modules.
- Manage metadata at the application level.
- Deploy or undeploy the application as a unit supported by the application server.
- Reduce the risk of some modules being updated while others remain on an old version.
- Record an application-level artifact version in the release workflow.

Deploying an EAR as a single unit does not mean every application server updates all modules identically internally. Deployment, rollback, rolling updates, and module lifecycles still depend on the server product.

### 2.2. Separating Responsibility Boundaries Across Modules

Each module retains its own structure and metadata. A WAR can hold `web.xml`, an EJB JAR its own descriptors, a RAR connector metadata, and the EAR `application.xml` at the application level.

This separation lets teams manage components by responsibility while still producing one unified artifact. When one module changes, you can rebuild that module and repackage the EAR with the new module version alongside the unchanged components.

Note that modules inside an EAR still have dependencies on one another. If `portal.war` invokes APIs in `sales-services.jar`, the versions of both modules must remain compatible. Simply bundling files into an EAR does not automatically resolve API or dependency conflicts.

### 2.3. Sharing Libraries at the Application Level

An EAR can contain shared libraries inside a library directory, typically `lib`. Modules within the application can see application-level libraries according to the classloading rules of the platform and application server.

Example:

~~~text
sales-platform.ear
├── META-INF/
│   └── application.xml
├── portal.war
├── sales-services.jar
└── lib/
    ├── shared-domain.jar
    └── common-logging.jar
~~~

This layout can reduce duplicate packaging of the same library across multiple modules. However, classloader visibility and precedence still depend on the platform, server version, and custom configurations. Do not treat EAR `lib` as an unrestricted global classpath.

## 3. Internal Structure of an EAR

An EAR is an archive based on the ZIP format. Inside, it can hold deployable modules, application-level libraries, and a `META-INF` metadata directory.

Example structure:

~~~text
sales-platform.ear
├── META-INF/
│   ├── application.xml
│   └── MANIFEST.MF
├── portal.war
├── sales-services.jar
├── messaging-adapter.rar
└── lib/
    ├── shared-domain.jar
    └── common-logging.jar
~~~

Components:

- `META-INF/application.xml`: application-level deployment descriptor, if used by the project.
- `META-INF/MANIFEST.MF`: EAR manifest, which may contain additional metadata.
- `portal.war`: web module.
- `sales-services.jar`: EJB module or compatible Java EE/Jakarta EE JAR module.
- `messaging-adapter.rar`: resource adapter module.
- `lib/`: application-level shared library directory, if configured and supported.

Not every EAR requires all module types. A simple EAR might contain just a WAR and a few shared libraries. Some platform versions allow the application server to discover modules without an explicit `application.xml` in certain cases; nevertheless, existing systems often retain a descriptor to specify context roots, initialization order, or application-level metadata.

### 3.1. The `META-INF` Directory

`META-INF` resides at the root of the EAR and contains application-level metadata. `application.xml` is the standard primary deployment descriptor when used.

Do not place `application.xml` inside a WAR or EJB JAR if the purpose is to describe the whole EAR. Each module may have its own descriptor in its respective location, while the EAR descriptor describes application-level relationships and metadata.

### 3.2. Modules at the Root of the EAR

WAR, EJB JAR, and RAR modules are usually placed at the root of the EAR. Filenames in `application.xml` must match the actual module paths inside the archive.

For example, if the descriptor declares `portal.war` while Ant packages `web-portal.war`, the application server may fail to locate the declared module. Keep module names synchronized between the build file and the descriptor.

### 3.3. The `lib` Directory

By Java EE/Jakarta EE convention, shared application libraries are normally placed in the `lib` directory at the EAR root. `application.xml` can declare `library-directory` if the project wants a different folder name. Unless configured otherwise, `lib` is the default directory in this model.

JARs in `lib` are supporting libraries for modules, not standalone deployable modules declared like WARs or EJB modules. Do not place build-tool JARs, JUnit, or application server APIs here unless the application genuinely needs them and packaging aligns with the platform.

## 4. Role of `application.xml`

### 4.1. Application-Level Deployment Descriptor

`application.xml` describes the modules inside an EAR and certain application-level metadata. In existing systems, the descriptor can define:

- Application display name.
- List of modules and corresponding archive names.
- Web module context root.
- Application-level library directory.
- Other metadata supported by the platform specification, depending on version.

Example Java EE 8 descriptor with one web module and one EJB module:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<application xmlns="http://xmlns.jcp.org/xml/ns/javaee"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="http://xmlns.jcp.org/xml/ns/javaee http://xmlns.jcp.org/xml/ns/javaee/application_8.xsd"
             version="8">

    <display-name>Sales Platform</display-name>

    <module>
        <web>
            <web-uri>portal.war</web-uri>
            <context-root>/sales</context-root>
        </web>
    </module>

    <module>
        <ejb>sales-services.jar</ejb>
    </module>

    <library-directory>lib</library-directory>
</application>
~~~

In this example:

- `display-name` is the display name of the application.
- `web-uri` specifies the WAR filename inside the EAR.
- `context-root` sets the base URL path where the web module is accessed.
- `ejb` specifies the EJB JAR filename inside the EAR.
- `library-directory` specifies the directory holding application-level libraries.

The descriptor must match the Java EE version supported by the application server. Do not use the Java EE 8 schema just because it appears in an example if the system runs on a different platform version.

### 4.2. When Is `application.xml` Necessary?

Whether `application.xml` is mandatory depends on the platform version, application type, and metadata the system needs to declare. Some platforms can auto-detect modules from archive structure or module descriptors. However, in existing enterprise systems, an explicit descriptor is commonly useful when:

- A specific context root must be set for a WAR.
- The module list must be declared explicitly.
- A non-default library directory must be configured.
- Application-level metadata must remain consistent across environments.
- Deployment workflows or administration tools depend on the descriptor.

If removing `application.xml` from a legacy EAR, do not assume the server will recreate identical metadata automatically. Verify how the application is currently deployed, context root configuration, module names, and vendor-specific descriptors before making changes.

## 5. Java EE and Jakarta EE: Choosing the Right Platform Generation

### 5.1. Naming and Namespaces

Java EE was transferred to the Eclipse Foundation and evolved under the name Jakarta EE. Starting with Jakarta EE 9, many enterprise APIs switched namespaces from `javax.*` to `jakarta.*`. This namespace shift impacts source code, dependencies, descriptors, and deployment environments.

Examples:

| Generation | Example API Namespaces |
|---|---|
| Java EE 7/8 | `javax.servlet`, `javax.ejb`, `javax.persistence` |
| Jakarta EE 9 and later | `jakarta.servlet`, `jakarta.ejb`, `jakarta.persistence` |

Not every package starting with `javax` changed to `jakarta`. Several APIs belonging to Java SE or other specifications retained their own namespaces. When migrating systems, rely on the platform's API list and actual dependencies rather than mechanically replacing `javax` with `jakarta`.

### 5.2. Descriptors Must Also Be Compatible

Java EE and Jakarta EE `application.xml` files use version-appropriate namespaces and schemas. Example for Jakarta EE 10:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<application xmlns="https://jakarta.ee/xml/ns/jakartaee"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/application_10.xsd"
             version="10">

    <display-name>Sales Platform</display-name>

    <module>
        <web>
            <web-uri>portal.war</web-uri>
            <context-root>/sales</context-root>
        </web>
    </module>

    <module>
        <ejb>sales-services.jar</ejb>
    </module>

    <library-directory>lib</library-directory>
</application>
~~~

This is a descriptor for environments supporting Jakarta EE 10. Simply changing the namespace in `application.xml` does not migrate an entire legacy Java EE application. Internal modules in the EAR, third-party libraries, server runtime, and deployment configurations must also be compatible.

### 5.3. Do Not Mix Modules from Two API Generations

An EAR generally needs to be built for one specific platform and application server. If one WAR uses `javax.servlet` while another module uses `jakarta.servlet`, they may be incompatible in the same server environment.

Before packaging, identify:

- Target Java EE or Jakarta EE version.
- JDK version supported by the application server.
- API version each module compiles against.
- Third-party library versions.
- Descriptor namespaces.
- Application-server-specific descriptors.

For legacy systems, maintain a known-compatible toolchain and dependency set before planning a Jakarta EE migration.

## 6. Classloading and Shared Libraries in an EAR

### 6.1. Scope of Application-Level Libraries

Libraries placed in EAR `lib` are typically exposed to modules within the same application according to the platform's classloading model. This is helpful when multiple modules share domain models, utilities, or logging libraries.

Example:

~~~text
application.ear
├── portal.war
├── billing.jar
├── reporting.jar
└── lib/
    ├── shared-model.jar
    └── common-utils.jar
~~~

`portal.war`, `billing.jar`, and `reporting.jar` may all require the same data types from `shared-model.jar`. Placing the library at the EAR level avoids duplicating it across each module.

However, application servers may apply distinct classloaders for the EAR, per module, or custom isolation settings. Consult the documentation of the server in use before relying on specific assumptions about class loading order or visibility.

### 6.2. Avoiding Duplicate Library Packaging

If the same JAR appears in both EAR `lib` and a WAR's `WEB-INF/lib`, the application may suffer conflicts or load unexpected classes. Consequences may include:

- `ClassCastException` even when two objects share the same class name.
- `NoSuchMethodError` when a module loads a different API version than it compiled against.
- `LinkageError` due to incompatible classes or methods.
- Differing behavior across application servers.

Maintain a clear inventory of shared vs. module-specific libraries. A dependency should reside in only one intentional location unless the server or module demands special packaging.

### 6.3. Do Not Arbitrarily Package Application-Server-Provided APIs

Standard APIs such as Servlet, EJB, JPA, or Jakarta REST are normally provided by the application server. Packaging another copy of those APIs into EAR `lib` or `WEB-INF/lib` can cause classloader conflicts or violate the deployment model.

In an Ant build, separate compile-time libraries from packaged libraries:

- Server-provided APIs may be needed on the compile classpath.
- When packaging the EAR, exclude container-provided APIs from `lib` if the runtime supplies them.
- Actual deployment dependencies of the application must be packaged in the right location according to architecture and server policy.

Do not take every JAR from the compile classpath and copy it into the EAR. The compile classpath may contain Ant, test frameworks, container APIs, and build-only tools.

## 7. Role of EAR Across Module Types

### 7.1. Web Module: WAR

A WAR holds web components such as servlets, filters, listeners, static resources, JSPs, and web libraries. Inside an EAR, a WAR is a child module.

`application.xml` can declare a context root for the WAR. If there is no descriptor or no context root specified, the application server may use defaults derived from the module name or custom settings.

Do not place a WAR inside an arbitrary subdirectory and forget to update `web-uri`. Module names in the descriptor must point to the exact path inside the EAR.

### 7.2. EJB Module: JAR

An EJB module is usually packaged as a JAR. It contains enterprise bean classes and required metadata. This module can supply business services to web modules or other modules in the same application.

Not every JAR inside an EAR is an EJB module. A utility JAR inside `lib` is normally just a shared library. `application.xml` must declare the proper module type for EJB JARs when modules are listed in the descriptor.

### 7.3. Connector Module: RAR

A RAR is a resource adapter archive for system integration under the Java Connector Architecture. For example, it might connect to an ERP system, messaging provider, or other enterprise system.

Placing a RAR inside an EAR does not automatically configure connection factories, credentials, resource bindings, or application server endpoints. Those settings typically require server-side configuration or appropriate descriptors.

### 7.4. Application Client Module

Some enterprise applications include an application client module packaged as a JAR. Support and runtime behavior for application clients depend on platform version and server product. If a legacy system uses this module type, maintain compatible client configurations and tooling when building the EAR.

## 8. Packaging an EAR with Apache Ant

### 8.1. Ant's `ear` Task

Ant provides the `<ear>` task to build an Enterprise Archive. The task takes an output path, an application descriptor, and file sets to include in the archive.

Example:

~~~xml
<ear destfile="dist/sales-platform.ear"
     appxml="src/ear/META-INF/application.xml">
    <fileset dir="build/modules">
        <include name="portal.war" />
        <include name="sales-services.jar" />
        <include name="messaging-adapter.rar" />
    </fileset>

    <lib dir="lib/ear"
         includes="*.jar" />
</ear>
~~~

In this example:

- `destfile` is the EAR to generate.
- `appxml` points to `application.xml`, which will be placed in `META-INF` of the EAR.
- `fileset` selects the pre-built modules.
- `lib` puts library JARs into the EAR's library directory.

`build/modules` should contain only deployable modules. `lib/ear` should contain only selected application-level libraries. Do not use an overly broad fileset pointing at the entire workspace, which could pack temporary files, test JARs, or stale outputs into the EAR.

### 8.2. Separating Module Build Targets and the Packaging Target

An EAR should be built only after all component modules have built successfully. Targets can be structured by dependency:

~~~xml
<project name="sales-platform" default="ear" basedir=".">

    <property name="build.dir" location="${basedir}/build" />
    <property name="modules.dir" location="${build.dir}/modules" />
    <property name="dist.dir" location="${basedir}/dist" />

    <target name="prepare">
        <mkdir dir="${modules.dir}" />
        <mkdir dir="${dist.dir}" />
    </target>

    <target name="build-web" depends="prepare">
        <!-- Invoke web module build and place portal.war into modules.dir -->
    </target>

    <target name="build-ejb" depends="prepare">
        <!-- Invoke EJB module build and place sales-services.jar into modules.dir -->
    </target>

    <target name="build-adapter" depends="prepare">
        <!-- Invoke connector build and place messaging-adapter.rar into modules.dir -->
    </target>

    <target name="ear"
            depends="build-web,build-ejb,build-adapter">
        <ear destfile="${dist.dir}/sales-platform.ear"
             appxml="${basedir}/src/ear/META-INF/application.xml">
            <fileset dir="${modules.dir}">
                <include name="portal.war" />
                <include name="sales-services.jar" />
                <include name="messaging-adapter.rar" />
            </fileset>
            <lib dir="${basedir}/lib/ear"
                 includes="*.jar" />
        </ear>
    </target>

</project>
~~~

The comments represent actual module build targets or tasks. If modules are built by separate build files, you can invoke Ant sub-builds with the `ant` task or use the repository's existing orchestration mechanism.

The `ear` target packages only after all three component targets finish. Ant does not automatically know which modules must be built; dependencies between targets must be declared explicitly.

### 8.3. Creating an EAR Does Not Equal Deploying It

The `<ear>` task produces an archive file. It does not install the application onto an application server, initialize EJBs, create datasources, or validate all resource bindings.

After building, the EAR is typically handed off to a separate deployment step. Depending on the server, deployment may happen via admin console, CLI, deployment API, or an auto-deploy directory. Avoid embedding server admin credentials in shared build files when the release process can separate packaging from deployment.

## 9. Keeping the EAR Compatible with Existing Application Servers

### 9.1. Identifying the Server and Platform Version

Before altering an EAR structure, determine which application server runs the application and which Java EE/Jakarta EE version it supports.

Factors that must align:

- Java EE or Jakarta EE version declared by the EAR.
- JDK version supported by the application server.
- Module descriptor and deployment descriptor versions.
- APIs used in WAR, EJB JAR, and RAR modules.
- Server-provided libraries.
- Vendor-specific descriptors and classloading policies.

An EAR may be validly constructed as a ZIP yet still be rejected by the server during deployment due to invalid descriptors, incompatible modules, or missing dependencies.

### 9.2. Retaining Vendor Descriptors When Needed

Some application servers use proprietary descriptors to configure classloading, resource references, security roles, context roots, or deployment behavior. These files may reside in the EAR's `META-INF` or inside module metadata directories depending on the product.

If an existing system relies on vendor descriptors, do not delete them simply because `application.xml` exists. Identify which files are portable standards and which are server-specific. When switching servers or upgrading versions, convert proprietary descriptors according to the vendor's documentation.

For instance, vendor-specific filenames vary by product; do not copy a descriptor from one server to another expecting identical interpretation.

### 9.3. Checking Context Roots and Module Names

Context roots can be declared in `application.xml` or in server-specific descriptors. If configured in both places, precedence depends on the application server.

When renaming a WAR, update all related references. When changing a context root, check reverse proxy rules, external URLs, health checks, security constraints, and other applications calling those endpoints.

## 10. EAR and Jakarta EE Upgrade Strategies

A legacy Java EE system may need to remain operational while modules are upgraded. An EAR serves as a useful packaging boundary, though it does not create compatibility between two API generations on its own.

A migration plan should consider:

1. Identifying the current Java EE platform and application server.
2. Inventorying all modules in the EAR and each module's dependencies.
3. Identifying which `javax.*` APIs must transition to `jakarta.*`.
4. Checking whether third-party libraries have Jakarta EE-compatible releases.
5. Reviewing XML descriptors and schema versions.
6. Selecting an application server supporting the target Jakarta EE version.
7. Building each module with compatible JDK and APIs.
8. Producing the EAR with matching-generation descriptors and libraries.
9. Deploying to a staging environment and running integration tests.
10. Verifying transactions, security, JNDI, datasources, messaging, and classloading before release.

Do not change namespaces in one module and package it alongside legacy modules without verifying compatibility. An EAR mixing Java EE and Jakarta EE modules can hit API and classloading failures depending on the server; treat migration as a tested compatibility project, not a simple package rename.

## 11. Inspecting EAR Contents Before Deployment

Once Ant creates the EAR, inspect the archive with `jar` or `unzip`.

Example:

~~~text
jar tf dist/sales-platform.ear
~~~

Expected output might look like:

~~~text
META-INF/
META-INF/application.xml
portal.war
sales-services.jar
messaging-adapter.rar
lib/shared-domain.jar
lib/common-logging.jar
~~~

Check these items:

- Is `application.xml` present in `META-INF` of the EAR if the project requires a descriptor?
- Do module names in the descriptor match the actual files?
- Are all required modules present?
- Are shared libraries located in the proper library directory?
- Are JUnit, Ant tools, or temporary build files absent from the archive?
- Are there no conflicting duplicate versions of the same library?
- Are required vendor descriptors preserved?
- Were no secrets or environment-specific configs accidentally packaged?

Listing the archive confirms only file layout. To confirm the EAR actually deploys, deploy it onto a compatible application server and check startup logs and application functionality.

## 12. Common Errors When Working with EARs

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Server cannot find module | Name in `application.xml` mismatches archive name | Align `web-uri`/`ejb`/connector with filenames in EAR |
| WAR deploys at wrong URL | Context root differs from intended configuration | Check `application.xml` and server-specific descriptors |
| EAR builds but fails deployment | Wrong descriptor schema or incompatible module | Check Java EE/Jakarta EE version and server |
| Module cannot find shared library | JAR placed in wrong folder or wrong classloading assumption | Check `library-directory` and server classloader rules |
| `ClassCastException` or `NoSuchMethodError` | Multiple versions of same library or classloader isolation | Remove duplicates, align dependencies, and inspect classloaders |
| Incompatible `javax`/`jakarta` APIs | Modules built for different platform generations | Target a single platform generation and compatible dependencies |
| Ant builds EAR missing a module | Module build target not wired into `ear` target dependencies | Declare `depends` and inspect staging directory |
| EAR contains test JARs or build tools | Fileset packaging scope too broad | Restrict `include` patterns and separate modules from tool libs |
| Server rejects RAR | Missing resource adapter config or unsupported connector version | Check JCA version, RAR metadata, and server configuration |
| EAR deploys but integration fails | Datasource, JNDI, security, or messaging unconfigured | Check resources and bindings on the application server |

When troubleshooting, distinguish archive-building errors from deployment errors. If the EAR lacks a module, fix the Ant build. If the archive is right yet the server fails to initialize modules, inspect descriptors, APIs, and application server configuration.

## 13. When to Keep EAR vs. When You Can Simplify

Keep EAR when:

- The existing application is deployed and operated using the enterprise archive model.
- Multiple WAR, EJB, RAR, or application client modules share a release lifecycle.
- Application-level metadata or shared libraries are needed.
- Operations, governance, and rollback procedures depend on an EAR artifact.
- The application server requires it or the project standardizes on EAR structure.

Consider releasing standalone WAR or JAR artifacts when:

- The application effectively consists of a single web module.
- No application-level metadata or other enterprise modules are used.
- The application server supports standalone artifact deployment.
- Release and operations workflows have been adapted accordingly.
- Changing does not break existing dependencies, URLs, security, or deployment scripts.

Do not drop an EAR simply because a WAR can run standalone. Before changing, inventory modules, descriptors, classloading, shared libraries, and operational steps relying on the current bundle.

## 14. Checklist for Building and Maintaining an EAR with Ant

- [ ] Identified the target application server and Java EE/Jakarta EE version.
- [ ] Identified all WAR, EJB JAR, RAR, or application client modules to package.
- [ ] Built each module successfully before the EAR target.
- [ ] Determined whether `application.xml` is needed and which schema version to use.
- [ ] Synchronized module names in the descriptor with actual archive names.
- [ ] Verified the `lib` directory and shared libraries.
- [ ] Excluded Ant-only, test, and compiler dependencies from the EAR.
- [ ] Checked that no conflicting versions of the same library exist.
- [ ] Preserved vendor descriptors required by the existing system.
- [ ] Inspected the EAR structure using `jar tf` or an equivalent archive tool.
- [ ] Tested deployment on a compatible application server.
- [ ] Verified datasources, JNDI, transactions, security, messaging, and context roots.
- [ ] Ran integration tests in a production-like environment.

## 15. Maintenance Principles

- Treat the EAR as the application-level packaging unit, with WAR/JAR/RAR as internal modules or components.
- Use EAR when existing architecture and operational workflows need multiple modules managed together.
- Keep `application.xml` and module names synchronized with actual archives.
- Choose descriptors and APIs matching the exact Java EE or Jakarta EE generation.
- Manage EAR-level libraries deliberately and avoid duplicate packaging.
- Do not arbitrarily put application-server-provided APIs into the EAR.
- Retain vendor descriptors if current deployments rely on them.
- Use Ant for assembling and packaging; use the application server or management tools for deployment.
- Inspect the archive first, then test deployment to confirm real-world compatibility.
- Do not attempt to migrate Java EE to Jakarta EE merely by editing descriptor namespaces; upgrade modules, dependencies, and runtime together.

An EAR enables a multi-module Java EE/Jakarta EE system to be released and managed as a unified enterprise application. When the roles of descriptors, modules, shared libraries, and the application server are clearly understood, an Ant build can produce an archive suited to existing architecture while preserving clean boundaries between packaging and deployment.