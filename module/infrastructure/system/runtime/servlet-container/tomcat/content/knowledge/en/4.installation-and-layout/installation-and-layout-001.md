# Choosing a Distribution and Checking Java Compatibility

Choosing the right Apache Tomcat distribution and the right Java version is the first step to deploying a stable servlet container. An installation package may start successfully on a personal machine yet still be unsuitable for production if the Tomcat branch has reached end of support, the Java runtime does not meet requirements, the application uses the wrong Servlet namespace, or the actual service runs on a different Java version than the one in the terminal.

Tomcat is a servlet container for Java web applications. It provides an HTTP Connector, a Jakarta Servlet execution environment, web application management, and related container services. Therefore, when choosing a distribution, you must evaluate the deployment model, operating system, CPU architecture, Java version, the Servlet API used by the application, security update processes, and operability together. This article explains how to choose a Tomcat package, read compatibility requirements, check the actual Java version, and verify everything before putting an application into operation.

## 1. Start with the Deployment Model

Before downloading files, determine which model Tomcat will run under. The same Java application can run on standalone Tomcat, embedded Tomcat inside a Spring Boot application, or a container image. These models have different version management and lifecycle approaches.

| Model | How It Works | When Suitable |
|---|---|---|
| Standalone Tomcat | Install a separate Tomcat instance, deploy WARs into webapps, or configure Contexts | Need centralized management of Connectors, multiple web applications, server configuration, and container lifecycle |
| Embedded Tomcat | The application initializes Tomcat through dependencies and embedded libraries | The application self-packages the server, commonly seen in Spring Boot or self-managed Java processes |
| Container image | Package Java, Tomcat, and the application into an image; run with Docker or a compatible platform | Need reproducible deployment environments, image pipelines, and orchestration |
| OS package | Install Tomcat via apt, dnf, yum, or the OS vendor's repository | The organization wants to use OS package mechanisms, service managers, and centralized patching workflows |
| Managed platform service | The provider operates part or all of the runtime | Teams want to reduce server management overhead and accept platform configuration limits |

There is no single right choice for every system. An organization may use standalone Tomcat for legacy WAR applications, embedded Tomcat for new services, and container images for both within a unified deployment platform. What must remain consistent are the supply source, versions, configuration, and update process for each model.

### Standalone Tomcat vs. Embedded Tomcat

With standalone Tomcat, the operations team manages the installation directory, service, Connectors, TLS, logs, JVM options, web applications, and container upgrades. Applications are typically packaged as WAR files and deployed into a Tomcat instance. This model is useful when multiple applications need to share a single container or when the organization already has established Tomcat operational procedures.

With embedded Tomcat, Tomcat libraries are dependencies of the application. The application typically launches a single process and manages the server along with its lifecycle. The Tomcat version is usually determined by direct dependencies or the framework's dependency management. If using Spring Boot, check the Spring Boot version and corresponding BOM instead of adding an arbitrary Tomcat version and causing dependency conflicts.

Do not manage the same application simultaneously as both an embedded server and a WAR deployed to an external Tomcat without a clear purpose. The two packaging methods can differ in classpath, configuration, context path, process management, and library update procedures.

## 2. Common Types of Tomcat Distributions

The Apache Tomcat download page provides binary packages for direct use, source packages for building from scratch, and several packages for specific environments. File names and distribution formats may vary by version, but they can be categorized as follows.

### Binary Core: ZIP and tar.gz

These are the standard packages when installing standalone Tomcat:

- The **tar.gz** package is typically suited for Linux and Unix; it preserves file permissions and directory structure conveniently when extracted on those systems.
- The **zip** package is typically convenient on Windows and can also be used on other operating systems.
- Both generally contain the Tomcat installation structure consisting of `bin`, `conf`, `lib`, `logs`, `temp`, `webapps`, and `work`.

Binary Core is a good choice when you need upstream version control, deliberate layout of installation directories, and multi-instance configuration using `CATALINA_HOME`/`CATALINA_BASE`. In production, you must set up the service, process user, permissions, log rotation, security updates, and monitoring yourself.

### Windows Service Installer

The Windows installer package can provide a setup wizard and Windows Service integration through a service wrapper. This option is convenient when operating under the Windows Service model, needing automatic startup with the OS, or managing JVM options via the service configuration tool.

Before installing, determine the 64-bit or 32-bit architecture, the Java version to use, and the service account. The Java path configured for the Windows Service may differ from the Java an administrator sees when running `java -version` in a terminal window. After installation, you must verify the actual service configuration.

### Source Distribution

The source package is intended for those who need to read the code, build from source, conduct research, or apply internal patches. It is not the default choice for normal application deployment. Building from source requires build tools and a suitable JDK, and creates additional responsibility for tracking patches and reproducing the build process.

If the goal is simply to run an application, prefer a released binary distribution. Only build from source when there is a clear technical requirement and the organization has the capability to maintain that code branch.

### OS Packages

Packages maintained by apt/dpkg, rpm, or OS vendors can integrate well with systemd, system users, log directories, and server update mechanisms. However, the directory structure may differ from the upstream distribution:

- configuration files may reside in `/etc`;
- libraries and program files may reside in system directories;
- logs may be routed to journald or a separate log directory;
- the service unit may define `JAVA_HOME`, `CATALINA_BASE`, and JVM options on its own;
- versions in the repository may lag behind upstream or receive backported patches from the vendor.

An OS package can be a good choice if the operations team has standardized package workflows and understands the vendor's update policy. Verify the exact Tomcat version, support status, and security backport source instead of just looking at the version number in the package name.

### Container Images

Tomcat images help pin the runtime environment in pipelines. When choosing an image, check the tag tied to the Tomcat major version and Java version, CPU architecture, base OS, default user, deployment paths, and image update policy.

Do not use ambiguous tags like `latest` for production because contents can change when built or pulled at different times. Pin tags with specific versions; for workflows requiring high immutability, pin the image digest and proactively update the digest after testing. Images must be rebuilt periodically to receive patches for Tomcat, Java, and the base OS.

A smaller image is not automatically more secure. Verify the image source, signatures or digest, SBOM if available, installed packages, application runtime user, and log output handling. Never embed passwords, private keys, or credentials into image layers.

### Dependencies for Embedded Tomcat

In an embedded application, Tomcat is pulled from a Maven repository or an equivalent dependency system. Distinguish between compile, runtime, and test dependencies; inspect the dependency tree to detect multiple versions of Tomcat or the Servlet API appearing together. When using a framework, follow the versions managed by the framework to ensure compatibility among the container, Servlet API, and related libraries.

## 3. Choosing a Distribution by Scenario

| Scenario | Reasonable Starting Point | What to Verify |
|---|---|---|
| Linux machine running one or more WARs | Binary Core tar.gz or OS package | File permissions, service, config directories, security updates, logs |
| Windows machine running Tomcat as a service | ZIP or Windows Service Installer | Architecture, service Java path, service account, JVM options |
| Spring Boot service packaged as executable JAR | Embedded Tomcat managed by Spring Boot | Spring Boot version, BOM, Tomcat dependency, Servlet namespace |
| Docker/Kubernetes platform | Image with explicit Tomcat and Java tags | Digest, user, volumes, health check, logs, image patching |
| Need to modify Tomcat source code | Source distribution and custom build process | JDK, build tools, internal patches, reproducible builds, and long-term support |
| Legacy app using `javax.servlet` | Tomcat branch compatible with the app's Java EE/Servlet namespace | Minimum JDK, legacy frameworks and libraries, end-of-support timeline |
| New app using `jakarta.servlet` | Tomcat branch supporting the Jakarta Servlet level required by the app | Minimum JDK, Servlet level, frameworks and dependencies |

When multiple options exist, prioritize the approach your team can update regularly and reproduce reliably. A newer Tomcat version without clear patching, logging, and rollback procedures can pose greater operational risk than a distribution well-managed by the organization.

## 4. Understanding the Compatibility Matrix Between Tomcat and Java

Tomcat runs on the Java Virtual Machine. Each Tomcat branch specifies a minimum Java version and the Servlet/Jakarta APIs it implements. Two separate questions must be answered:

1. Is the Java runtime new enough to run the Tomcat version?
2. Does the Tomcat version provide the Servlet API required by the application and its libraries?

The minimum Java version is only a technical prerequisite to start. It does not equate to the recommended Java version for a new system, nor does it prove the Tomcat branch still receives security support.

### Common Tomcat Branches

The table below lists the minimum Java level and primary Servlet API of common branches. These are branch compatibility baselines, not recommendations to use every branch in production.

| Tomcat Branch | Minimum Java | Servlet API | Servlet Namespace | Selection Notes |
|---|---:|---|---|---|
| Tomcat 11.0 | Java 17 | Jakarta Servlet 6.1 | `jakarta.servlet` | Suitable for new apps ready for Servlet 6.1 and Java 17+ |
| Tomcat 10.1 | Java 11 | Jakarta Servlet 6.0 | `jakarta.servlet` | Mature Jakarta branch for apps needing Servlet 6.0 |
| Tomcat 10.0 | Java 8 | Jakarta Servlet 5.0 | `jakarta.servlet` | Legacy branch past end-of-life; do not choose for new deployments |
| Tomcat 9.0 | Java 8 | Java Servlet 4.0 | `javax.servlet` | For apps still depending on Java EE 8/Servlet 4; needs a migration plan |
| Tomcat 8.5 | Java 7 | Java Servlet 3.1 | `javax.servlet` | Legacy branch past end-of-life; needs upgrading |

According to Apache Tomcat's supported branch list at the time of writing, the stable branches are 11.0.x, 10.1.x, and 9.0.x. The project has announced the end-of-support date for Tomcat 9.0.x as 2027-03-31; therefore, if an application still requires Servlet 4.0, plan to upgrade or migrate before this deadline. Tomcat 10.0.x and 8.5.x have reached end-of-life.

Detailed requirements can vary depending on patches, configuration, and enabled features. Before locking in a version, read [Which Version?](https://tomcat.apache.org/whichversion.html), the [Migration Guide](https://tomcat.apache.org/migration.html), and the `RUNNING.txt` included with the exact release on the Apache Tomcat site. Also check end-of-life announcements and your organization's support policies. Do not use this summary table as a substitute for release-specific documentation.

### Minimum Java Differs from Recommended Java

For example, a Tomcat branch may start on Java 11, yet the application might still require Java 17 due to bytecode, APIs, or dependencies only available in Java 17. Conversely, running Tomcat on a newer Java version does not guarantee legacy applications will work: removed APIs, changed JVM behaviors, different TLS defaults, or old libraries may be incompatible.

Choose a Java version that is vendor-supported and compatible with your framework, drivers, libraries, operating system, and security policies. For production, maintain a CPU/security patch schedule and a regression test suite before upgrading the JDK.

## 5. Distinguishing JDK, JRE, and Application Compilation Version

The **JDK (Java Development Kit)** provides the runtime along with the compiler and development/diagnostic tools. The **JRE (Java Runtime Environment)** is the Java execution environment; whether a separate JRE is distributed depends on the vendor and Java version. From Java 9 onward, the module system and JDK distributions changed; do not assume every vendor provides a standalone JRE package like older Java releases did.

Tomcat needs a Java runtime to run. Building the application requires a JDK and appropriate build tools. Production can run on a minimal runtime if that runtime contains all necessary modules and tools; however, when diagnostics using `jcmd`, `jstack`, or other JVM tools are needed, confirm the corresponding tools are available in the operational environment.

### Checking Bytecode Target

An application compiled with a newer JDK can run on an older JDK if bytecode and API usage are properly constrained to that compatibility level. Conversely, if classes are compiled with a target newer than the active runtime, the JVM may throw `UnsupportedClassVersionError`.

With the Maven Compiler Plugin, you can specify `release` to align language level, bytecode, and platform APIs:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

The example above sets the target to Java 17. The actual value must match the project baseline and production runtime. With Gradle, configure the Java toolchain and `options.release` accordingly; avoid setting only `sourceCompatibility` while forgetting target bytecode or allowed APIs.

In addition to application bytecode, check the bytecode of all dependencies. A newer library might be compiled for a higher Java version than the main application. Dependency analysis and class file inspection tools help detect this early.

## 6. Understanding the `javax.servlet` and `jakarta.servlet` Namespace Change

This is the most critical compatibility boundary when upgrading from Tomcat 9 to Tomcat 10 or higher.

- Tomcat 9 implements Servlet 4.0 from the Java EE 8 ecosystem, using the `javax.servlet` package.
- Tomcat 10.0 transitioned to Jakarta EE 9 and changed the Servlet package to `jakarta.servlet`.
- Tomcat 10.1 implements Jakarta Servlet 6.0.
- Tomcat 11.0 implements Jakarta Servlet 6.1.

The namespace change is a package-level and binary-level change. A WAR compiled with `javax.servlet` generally cannot simply be dropped into Tomcat 10+ and expected to work automatically. Similarly, an application using `jakarta.servlet` will not run on Tomcat 9 because Tomcat 9 does not provide that namespace.

### Source Code Difference Example

Application using the legacy Servlet API:

~~~java
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
~~~

Application using Jakarta Servlet:

~~~java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
~~~

Do not blindly replace every occurrence of `javax`. Many Java SE packages still retain the `javax` name, such as `javax.sql`, `javax.naming`, `javax.crypto`, and `javax.xml`. Only packages belonging to APIs that moved to Jakarta need to be converted according to the corresponding version.

### Components to Check During Conversion

An application consists of more than just Servlet classes. Check:

- Servlets, Filters, Listeners, and related annotations;
- `web.xml` and descriptors that declare classes or schemas from older versions;
- MVC frameworks, authentication libraries, upload handlers, session libraries, and integration libraries;
- libraries providing the Servlet API in compile/test scope;
- JSP, JSTL, EL, and tag libraries if used by the application;
- auto-generated source code, build plugins, test fixtures, and dependent WARs.

The Apache Tomcat Migration Tool for Jakarta EE can assist in converting some applications from the old namespace to the new namespace. This tool is a migration aid, not a replacement for upgrading frameworks/dependencies and running tests. After conversion, build, deploy, run integration tests, and inspect actual logs.

### Choosing a Tomcat Branch for Existing Applications

If an application depends heavily on `javax.servlet`, you may need to stay on Tomcat 9 during the transition period. However, check the support status of that branch, upgrade deadlines, and the application's Java requirements. If the application already uses `jakarta.servlet`, select Tomcat 10.1 or 11 based on Servlet level, Java baseline, and framework support.

Do not upgrade Tomcat and the JDK simultaneously in one large change without a solid test suite. When possible, change one variable at a time, record the results, and maintain a viable rollback path.

## 7. Checking Full-Stack Compatibility

Checking Tomcat and Java in isolation is not enough. A real-world deployment also depends on frameworks, libraries, drivers, the operating system, and native features.

| Layer to Check | Questions |
|---|---|
| Operating System | Is the OS version still supported? Is the x86_64 or ARM64 architecture supported by Java and native library packages? |
| Java Runtime | Are the vendor, version, patch level, architecture, and modules appropriate? |
| Tomcat | Are the branch and patch release supported? Is it compatible with the chosen Java version? |
| Servlet API | Does the app use `javax.servlet` or `jakarta.servlet`? Which Servlet level is needed? |
| Framework | Which JDK/Tomcat versions do Spring, MVC frameworks, ORMs, and security libraries support? |
| Dependencies | Does any library require newer Java bytecode or a different Servlet namespace? |
| JDBC Driver | Is the driver compatible with Java, the database server, and current TLS policies? |
| TLS/Native | Are OpenSSL, APR, or native libraries used? Do architecture and ABI match? |
| Build Pipeline | Do build JDK, test runtime, and production runtime share the declared baseline? |
| Operations | Are logs, metrics, health checks, service accounts, file permissions, and patching procedures ready? |

### Operating System and CPU Architecture

Tomcat is primarily Java, so it can run on many operating systems with a suitable Java runtime. However, native components, startup scripts, service managers, and monitoring tools are platform-dependent. If using APR/native connectors, native OpenSSL, or native monitoring agents, verify that binaries match the OS, architecture, and ABI.

Do not assume an x86_64 image or package will run directly on ARM64. Check multi-arch manifests of images, JDK distributions, and native dependencies. On Linux servers, also consider system libraries and SELinux/AppArmor policies if active.

### TLS and Cryptographic Libraries

Tomcat can use TLS via Java's JSSE or native OpenSSL-based configurations depending on the version and deployment. Choosing a JDK requires evaluating supported algorithms, trust stores, providers, cipher policies, and organizational security regulations. If enabling native TLS, check the OpenSSL version, update process, and compatibility with Tomcat.

A TLS configuration that works on a development machine can fail in production due to trust stores, certificates, hostnames, private key read permissions, or provider differences. Test the handshake and certificate chain in the actual target environment.

## 8. Checking Which Java Tomcat Actually Uses

A common mistake occurs when a machine has multiple JDKs installed simultaneously. The `java` command in the terminal may point to Java 21, while the Windows Service or systemd unit still launches Tomcat using Java 17. You must check the runtime of the Tomcat process itself, not just the PATH of the login account.

### Checking in the Terminal

On Linux or Unix:

~~~bash
java -version
javac -version
which java
echo "$JAVA_HOME"
~~~

On Windows PowerShell:

~~~powershell
java -version
javac -version
Get-Command java
$env:JAVA_HOME
~~~

Cross-check the results:

- `java -version` shows the runtime invoked via PATH;
- `javac -version` shows the compiler available in the invoked JDK;
- `JAVA_HOME` should point to the root directory of the expected JDK or Java runtime;
- `Get-Command`/`which` shows the actual executable found by the shell.

If `javac` does not exist, the machine may only have a runtime or PATH does not point to a JDK. That does not necessarily prevent Tomcat from running, though it can complicate building or diagnostics.

### Checking the Version from Tomcat

From the Tomcat installation directory, run the version command:

~~~bash
bin/catalina.sh version
~~~

On Windows:

~~~powershell
bin\catalina.bat version
~~~

The output typically includes the Tomcat version, JVM version, operating system, architecture, and Tomcat paths. This is a useful check because it runs through Tomcat's own script and the script's current environment.

That command still does not prove the production service uses the same Java. When Tomcat runs as a service, inspect the service configuration:

- For systemd, inspect the unit file and loaded `EnvironmentFile` files; check `JAVA_HOME`, `JRE_HOME`, `CATALINA_HOME`, `CATALINA_BASE`, and JVM variables.
- For Windows Service, inspect the Java/JVM configuration in the service wrapper or Tomcat configuration monitor; verify the path to `jvm.dll` or the Java executable used by the service.
- For containers, check the image digest, command/entrypoint, environment variables, and `java -version` inside the actual running container.
- For embedded Tomcat, check the application process runtime and packaged dependency tree.

If the service is running, you can use JVM tools like `jcmd -l` or equivalent diagnostics to inspect the Java process. Available tools and access rights depend on the environment. Do not draw conclusions from a terminal under a different user account or container.

## 9. Configuring `JAVA_HOME` and Tomcat Paths

Tomcat uses startup scripts to locate the Java runtime and determine installation directories. Common environment variables:

| Variable | Meaning |
|---|---|
| `JAVA_HOME` | Path to the JDK |
| `JRE_HOME` | Path to the Java runtime if configured separately |
| `CATALINA_HOME` | Tomcat installation directory, containing `bin`, `lib`, and shared components |
| `CATALINA_BASE` | Configuration and data directory for a specific Tomcat instance |
| `CATALINA_OPTS` | JVM options for the Tomcat process, typically heap, GC, and system properties |
| `JAVA_OPTS` | JVM options used by scripts across related commands; understand its scope before setting |

When both `JAVA_HOME` and `JRE_HOME` exist, Tomcat scripts have specific precedence rules to determine the runtime. To avoid confusion, configure only the necessary variables and ensure they point to the same chosen Java installation. Read the `RUNNING.txt` of the exact Tomcat version for specific rules.

Example on Linux:

~~~bash
export JAVA_HOME=/opt/java/jdk-17
export CATALINA_HOME=/opt/tomcat/apache-tomcat
export CATALINA_BASE=/srv/tomcat/shop-instance
export PATH="$JAVA_HOME/bin:$PATH"
~~~

Example on Windows PowerShell for the current session:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-17'
$env:CATALINA_HOME = 'C:\Tomcat\apache-tomcat'
$env:CATALINA_BASE = 'D:\Tomcat\shop-instance'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
~~~

These are examples of configuring a shell's environment. When installing as a Windows Service or systemd service, set variables in the corresponding service configuration. Do not rely on terminal window environment variables to assume the service will receive the same values.

### Why Separate `CATALINA_HOME` and `CATALINA_BASE`?

`CATALINA_HOME` holds the Tomcat installation. `CATALINA_BASE` is the instance-specific data area, typically containing `conf`, `logs`, `temp`, `webapps`, and `work`. Separating the two paths helps:

- run multiple instances from the same installation while keeping separate configurations and applications;
- upgrade the installation by swapping `CATALINA_HOME` through a controlled process;
- back up instance configuration and data independently from binaries;
- restrict write permissions on the installation directory.

Not every OS package uses the same layout as Binary Core. Check the service unit and package documentation before resetting paths manually.

## 10. Download and Distribution Verification Process

A secure download process must verify the source and integrity of the artifact.

1. Open the official Apache Tomcat download page and select the desired version branch.
2. Select the binary package matching the operating system and deployment model.
3. Read the release notes, Java requirements, compatibility changes, and security advisories.
4. Download the corresponding checksum and signature files if provided by the project.
5. Verify the checksum to detect corrupted downloads or mismatches against the published artifact.
6. Verify the PGP signature using a trusted release key when your process requires publisher verification.
7. Record the version, download source, checksum, download timestamp, and approver in deployment records.

Checksums and signatures solve two different goals. A checksum confirms the received file matches a reference value; a digital signature verifies the artifact was signed by the corresponding release key. If both the file and checksum are fetched from the same unverified source, a checksum alone does not guarantee the download source is trustworthy.

Do not download Tomcat from unverified file-sharing sites, repackaged builds without build info, or images with unknown maintainers. For OS packages, verify the repository and package signatures according to OS procedures.

## 11. Preflight Procedure Before Installation

Before extracting or installing a package, create a compatibility record for the application and target environment.

### Step 1: Record Application Requirements

Collect:

- minimum Java version and tested Java version;
- current Tomcat version if upgrading;
- Servlet namespace: `javax.servlet` or `jakarta.servlet`;
- Servlet API, JSP, EL, and JSTL levels used by the application;
- frameworks, security libraries, JDBC drivers, and major dependencies;
- TLS, keystore/truststore, native library, and OS requirements;
- session, JNDI, file upload, writable resources, and connection limit requirements.

### Step 2: Select Tomcat Branch

Select a supported branch that meets the application's Servlet API and Java baseline. If the application still relies on the legacy namespace, create a migration plan and assess remaining support time. If building a new application, prioritize Jakarta Servlet and a supported Tomcat branch aligned with the chosen Java LTS.

### Step 3: Select Java Release

Choose a JDK/runtime from an organization-approved vendor. Check the version, patch level, architecture, and support policy. Cross-check against the Java baselines of Tomcat, frameworks, drivers, and all dependencies.

### Step 4: Select Distribution Package

Choose Binary Core, Windows Service Installer, OS package, container image, or embedded dependency according to the operational model. Specify the exact version and artifact source; avoid ambiguous tags or untested automatic updates.

### Step 5: Verify the Environment

Check the Java executable, `JAVA_HOME`, `CATALINA_HOME`, `CATALINA_BASE`, directory permissions, ports, firewall, TLS, and service account. For containers, verify the running image and volume/secret configurations.

### Step 6: Test Deployment

Deploy a test WAR or minimal verification application, start Tomcat, call an endpoint, and confirm both access logs and application logs. Verify startup has no class loading, Servlet API, bytecode, or TLS errors.

### Step 7: Record and Approve

Document the Tomcat version, Java vendor/version, artifact checksum or image digest, runtime configuration, test results, and rollback plan. Only promote to production once compatibility and operational conditions are verified.

## 12. Common Compatibility Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tomcat fails to start, reporting unsuitable Java version | Runtime is lower than Tomcat's minimum requirement | Check the service's actual Java; install a compatible runtime and reconfigure the service |
| `UnsupportedClassVersionError` | Application or dependency compiled for a newer Java than the runtime | Check class file target, compiler release, and process Java version |
| `ClassNotFoundException` or `NoClassDefFoundError` for `javax.servlet` | Legacy WAR running on Jakarta Tomcat or Servlet API missing from test classpath | Choose a compatible Tomcat or migrate the app and dependencies to Jakarta |
| `ClassNotFoundException` for `jakarta.servlet` | Jakarta app running on Tomcat 9 or dependency/API not provided | Use a Tomcat branch supporting the corresponding Jakarta Servlet |
| `NoSuchMethodError` after upgrading Tomcat | Dependency or Servlet API version mismatch | Inspect dependency tree, exclude container APIs from WAR, and align library versions |
| Service runs old Java despite terminal showing new Java | Service wrapper/systemd/container uses a separate runtime path | Inspect service configuration and process; don't just modify shell PATH |
| Native library error or `UnsatisfiedLinkError` | Wrong architecture, ABI, library path, or native version | Check OS/CPU, native library, loader path, and compatibility |
| TLS handshake failure after changing JDK | Provider, trust store, algorithm, or TLS policy differences | Check certificates, truststore, cipher/protocol, and handshake logs |
| App runs but JSP/JSTL fails | JSP/EL/JSTL dependencies incompatible with Servlet/Jakarta level | Check API and tag library versions; upgrade together |
| WAR runs on personal machine but fails in production | Different JDK, environment variables, dependencies, or file permissions | Compare runtimes, service configs, artifacts, and logs between both environments |

## 13. Selection Examples for Two Applications

### Application A: Legacy WAR Using `javax.servlet`

An internal application is compiled with Java 8, uses Servlet 4.0, and relies on many legacy libraries based on `javax.servlet`. The team wants to deploy it on standalone Tomcat.

Selection process:

1. Confirm the application actually uses Servlet 4.0 and the `javax.servlet` namespace, rather than relying solely on the WAR filename.
2. Check whether the framework and all dependencies support a newer JDK.
3. Tomcat 9 is the branch compatible with Servlet 4.0; verify the minimum Java and patch release of the planned Tomcat version.
4. Assess the remaining support window of Tomcat 9 and plan the application migration to Jakarta Servlet.
5. If support timelines or security policies do not allow continuing on the legacy branch, migrate the application before selecting a Jakarta branch.

Do not simply upgrade Java and keep all libraries unchanged without running tests. Nor should you deploy a `javax.servlet` WAR onto Tomcat 10/11 without conversion.

### Application B: New Service Using Jakarta Servlet

A new service is compiled with Java 17, uses a framework supporting Jakarta Servlet 6.1, and is packaged in a container image.

Selection process:

1. Confirm the framework and dependencies are compatible with Jakarta Servlet 6.1.
2. Select Tomcat 11.0 if libraries and the environment meet its requirements; if the framework requires Servlet 6.0, consider Tomcat 10.1.
3. Select an image with explicit Tomcat and Java tags, pin a specific version tag, and record the digest.
4. Verify the image matches the CPU architecture, application runtime user, health checks, stdout/stderr logging, and secret injection method.
5. Run integration tests against the exact image bound for staging before releasing the tested digest.

Both examples show that choosing Tomcat must start from the application's compatibility contract. The latest version number alone is insufficient to make the decision.

## 14. Selection and Verification Checklist

- [ ] Determined standalone, embedded, OS package, or container image model.
- [ ] Identified the Tomcat branch and checked its support status.
- [ ] Read the Java requirements for the exact release.
- [ ] Confirmed the actual Java runtime of the process/service.
- [ ] Checked build JDK, bytecode target, and dependency Java baselines.
- [ ] Confirmed `javax` vs. `jakarta` Servlet namespace and Servlet API level.
- [ ] Checked frameworks, JSP/EL/JSTL, JDBC drivers, and integration libraries.
- [ ] Confirmed OS, CPU architecture, and native libraries if applicable.
- [ ] Chosen a trusted distribution source and verified checksum/signature or image digest.
- [ ] Checked `JAVA_HOME`, `CATALINA_HOME`, `CATALINA_BASE`, and service configuration.
- [ ] Confirmed file permissions, runtime account, ports, TLS, and logging.
- [ ] Tested startup, WAR deployment, endpoint calls, and log inspection.
- [ ] Recorded artifacts, versions, test results, and rollback plan.

## Conclusion

Choosing a Tomcat distribution is a decision about operational model, supply source, and updatability. Choosing Java is a decision about runtime, bytecode, frameworks, and dependencies. Both decisions must be evaluated alongside the Servlet namespace and API level used by the application.

A solid workflow begins with identifying application requirements, selecting a supported Tomcat branch, cross-checking minimum Java and dependencies, choosing a trusted artifact, and verifying the Java version the service actually executes. When these steps are documented and tested in the actual deployment environment, installation, upgrades, and compatibility troubleshooting have a clear foundation.
