# Inspecting Package Contents Before Deploying to the Server

A WAR file that builds cleanly is not necessarily ready for deployment. The package may be missing classes or libraries, contain the wrong Servlet API version, use the wrong `javax`/`jakarta` namespace, bundle development environment configurations, leak secrets, or be incompatible with the Java and Tomcat versions on the target server. These issues often surface only at deployment time or when the first request hits an untested branch.

Inspecting package contents is the artifact control gate before handing it to Tomcat. The goal is to prove the WAR is the right application, right version, contains all required components, contains no unintended components, is runtime-compatible, and can be deployed, verified, and rolled back in a controlled manner.

This lesson covers inspecting WAR structure, deployment descriptors, dependencies, Java/Jakarta compatibility, configurations and secrets, archive integrity, supply-chain security, deployment workflows, and the pre-production acceptance checklist.

## 1. Why Inspect the Artifact Before Deployment?

A WAR is a ZIP archive structured for web applications. Tomcat can unpack and deploy a WAR, yet a valid archive proves only that the ZIP format is readable. It does not prove the application will run properly.

A flawed package can cause many types of failures:

- Tomcat refuses to deploy due to missing classes, broken descriptors, or incompatible bytecode.
- The Context starts, yet a Servlet, Filter, or Listener fails to initialize.
- Requests throw `ClassNotFoundException`, `NoClassDefFoundError`, or `NoSuchMethodError` due to missing or mismatched library versions.
- The application runs on the build machine but fails on the server due to different Java, Tomcat, or Servlet API versions.
- The package contains local configuration files, staging endpoints, test accounts, or secrets.
- The WAR was packaged from the wrong branch, commit, profile, or version.
- Static resources, JSPs, or migration scripts are missing.
- The WAR was rebuilt under the same version with different contents, making rollbacks and investigations unreliable.

### 1.1. What Questions Does Package Inspection Answer?

| Inspection Group | Question to Answer |
|---|---|
| Identity | Is this the exact application, commit, version, and build intended for release? |
| Structure | Does the WAR have all required directories and files? |
| Descriptor | Are `web.xml`, metadata, and Context configs valid? |
| Compatibility | Are Java, Tomcat, Servlet API, and dependencies compatible? |
| Dependency | Are any libraries missing, duplicated, or mistakenly packaged? |
| Configuration | Is environment config handled properly without embedded secrets? |
| Security | Are there sensitive files, vulnerable libraries, or unintended contents? |
| Integrity | Is the archive readable and does the checksum match? |
| Deployment | Are context path, file permissions, disk space, and deploy workflow suitable? |
| Recovery | Can the new version be verified and rolled back to the previous artifact? |

### 1.2. Distinguishing Build, Package, and Deploy

These three operations serve different goals:

1. **Build:** compiles source code, processes resources, runs checks, and generates output.
2. **Package:** bundles classes, dependencies, descriptors, and web resources into a WAR.
3. **Deploy:** delivers the artifact to Tomcat so the container creates a Context and initializes the application.

A successful build does not prove the package is complete. A valid package does not prove deployment will succeed. Successful deployment also does not prove every business function works.

Inspect the exact artifact file that will be placed onto the server. Do not inspect one WAR in a build directory and then upload a different file sharing the same name.

## 2. Standard Structure of a WAR

A typical WAR has the following structure:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── images/
│   └── logo.svg
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   ├── com/
│   │   │   └── example/
│   │   │       └── orders/
│   │   │           └── OrdersServlet.class
│   │   └── application.properties
│   └── lib/
│       ├── orders-service.jar
│       ├── json-library.jar
│       └── database-driver.jar
└── META-INF/
    └── MANIFEST.MF
~~~

Meaning of each component:

| Path | Role | Check |
|---|---|---|
| `/` | Static resources servable by the web server per application config | Ensure no internal files or secrets sit here |
| `WEB-INF/` | Internal web application content, not directly accessible as public resources | Check descriptors and packaged contents |
| `WEB-INF/classes/` | Classes and resources on the application classpath | Check packages, classes, properties, and config files |
| `WEB-INF/lib/` | JAR dependencies of the web application | Check versions, duplicates, licenses, and compatibility |
| `WEB-INF/web.xml` | Application deployment descriptor | Check schema, Servlet version, and mappings |
| `META-INF/` | Archive metadata, possibly including manifest or Tomcat Context descriptor | Check for intentional contents and provenance |

Not every WAR needs all of the files above. For example, an annotation-based application may omit `web.xml`; an application without static pages may omit `index.html`. Compare against the application's build and design.

### 2.1. Files That Must Never Appear in Public Locations

Any file at the WAR root or in static directories can potentially be served over HTTP depending on configuration. Never place there:

- `.env` files containing credentials.
- Private keys, password-protected keystores, or backups.
- Database dump files.
- Source code, build logs, or developer machine configuration files.
- `.git`, `.svn`, `.idea`, `.vscode` directories.
- Temporary files, exports, or test data.
- Administrative configuration files containing internal details.

`WEB-INF` blocks direct access under Servlet rules, yet it should not be treated as a default long-term secret vault. A WAR can be downloaded, backed up, or opened by anyone with access on the server. Secrets should be supplied from a secret manager or secure runtime configuration mechanism.

## 3. Inspecting the File List Inside a WAR

The first step is listing every entry to see what the package contains.

### 3.1. Using the jar Tool

The JDK provides the `jar` command:

~~~bash
jar tf orders.war
~~~

This lists entries inside the archive. You can save the listing to an inspection file:

~~~bash
jar tf orders.war > war-contents.txt
~~~

Compare the listing against the application's expected structure and the list of files approved for release.

### 3.2. Using unzip

On Linux:

~~~bash
unzip -l orders.war
unzip -t orders.war
~~~

- `unzip -l` lists files and sizes.
- `unzip -t` tests whether the archive extracts cleanly and verifies entry CRCs.

On Windows, you can use `jar`, 7-Zip, or an organization-approved ZIP utility. Use the exact same artifact for inspection and deployment.

### 3.3. Checking Required Files

Depending on the application type, the minimum checklist may include:

- Servlet classes or framework bootstrap classes.
- `WEB-INF/web.xml` if the application uses a descriptor.
- `WEB-INF/classes` containing required resources.
- Mandatory JARs inside `WEB-INF/lib`.
- JSPs, templates, or static resources.
- Migration scripts or metadata if required by the deployment workflow.
- Manifest or build metadata for version identification.

Do not check only for existence. Check that files have sensible sizes, exact names, and expected versions. An empty file still appears in listings yet is unusable.

### 3.4. Detecting Unwanted Extra Files

Signs of a dirty package:

~~~text
WEB-INF/lib/library-old.jar
WEB-INF/lib/library-new.jar
WEB-INF/classes/application-local.properties
WEB-INF/classes/application-test.properties
WEB-INF/classes/com/example/DebugServlet.class
WEB-INF/classes/dump.sql
.git/config
.idea/workspace.xml
logs/build.log
~~~

The names above are illustrative. Some profile or debug files might be valid in special workflows, but they must be explicitly permitted. Do not ship everything merely because the build tool copied it into the output directory.

## 4. Inspecting Deployment Descriptors and Metadata

`WEB-INF/web.xml` describes the components and deployment behavior of a web application when a deployment descriptor is used.

### 4.1. Checking Schema and Version

Example Jakarta Servlet 6.0 on Tomcat 10.1:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Orders</display-name>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

</web-app>
~~~

Verify:

- XML namespace matches the Servlet specification.
- Version fits the runtime.
- XML is well-formed with no out-of-order elements.
- `servlet-name` in mappings matches declarations.
- Filters, listeners, security constraints, and welcome files match requirements.
- Init parameters contain no secrets or developer machine values.
- `metadata-complete` is intentional and does not accidentally turn off annotation scanning.

Tomcat 9 uses the `javax.servlet` Servlet API namespace; Tomcat 10+ uses `jakarta.servlet`. Do not look solely at the version number in XML to conclude compatibility; check actual bytecode and dependencies.

### 4.2. Checking Annotation Configuration

If the application uses `@WebServlet`, `@WebFilter`, `@WebListener`, or other annotations, verify:

- Annotated classes are actually present in the WAR.
- Annotations belong to `jakarta.servlet.annotation` or `javax.servlet.annotation` matching the runtime.
- Annotation scanning is not unintentionally disabled.
- The deployment descriptor does not override configuration in a way that alters mappings.
- Classes can be loaded without missing library dependencies.

### 4.3. Checking Context Descriptors

Tomcat supports dedicated Context descriptors, usually placed outside the WAR as Host-scoped XML files, for example:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Some applications may package `META-INF/context.xml`. Whether this descriptor is used or copied depends on Host configuration and deployment policy, so verify on the actual instance.

Check that the descriptor:

- Has the right Context path or descriptor filename.
- Has appropriate Resource, DataSource, and Environment entries.
- Contains no absolute paths from the build machine.
- Does not point to files or directories missing on the server.
- Contains no plaintext credentials.
- Does not alter host settings or access permissions beyond intended scope.

Do not package machine-specific configuration inside an artifact shared across environments when the deployment pipeline manages configuration externally.

## 5. Checking Java, Tomcat, and Servlet API Compatibility

A WAR runs only when its bytecode and dependencies are compatible with the runtime.

### 5.1. Verifying the Java Version

Check the Java version Tomcat actually uses on the server, not just Java on a developer machine:

~~~bash
java -version
~~~

If Tomcat runs as a Windows Service, systemd service, or container, running the command in an interactive terminal might point to a different JDK. Check `JAVA_HOME`, service environment variables, and the command line of the running process.

Class files carry a major version tied to the Java release. Common examples:

| Java Release | Class File Major Version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |

If classes are compiled targeting a newer Java version than supported by the server's Java runtime, Tomcat can throw `UnsupportedClassVersionError`.

You can check bytecode version with:

~~~bash
javap -verbose -classpath WEB-INF/classes com.example.orders.OrdersServlet
~~~

This command illustrates checking unpacked classes. When inspecting a WAR directly, extract into a temporary directory first or use an appropriate bytecode analysis tool.

### 5.2. Verifying Tomcat and Servlet Specification

Reference table:

| Runtime | Primary Servlet API | Namespace |
|---|---|---|
| Tomcat 9 | Jakarta EE 8 / Servlet 4.0 | `javax.servlet` |
| Tomcat 10.0 | Jakarta EE 9 / Servlet 5.0 | `jakarta.servlet` |
| Tomcat 10.1 | Jakarta EE 10 / Servlet 6.0 | `jakarta.servlet` |
| Tomcat 11 | Jakarta EE 11 / Servlet 6.1 | `jakarta.servlet` |

Verify strictly against the Tomcat versions supported by your organization. An application compiled against a newer Servlet API than runtime can encounter missing class or method errors.

### 5.3. Do Not Package the Servlet API into WEB-INF/lib

The Servlet API is supplied by Tomcat. In Maven, the dependency typically requires `provided` scope:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

For Tomcat 9 and `javax` applications, dependency coordinates differ. Pick the version matching the target runtime.

Packaging the Servlet API into `WEB-INF/lib` by mistake can cause classloading conflicts or violate the boundary between container APIs and application libraries. Inspect the WAR to confirm no `servlet-api`, `jakarta.servlet-api`, or similar container API JARs slipped in unintentionally.

## 6. Inspecting Dependencies in WEB-INF/lib

The `WEB-INF/lib` directory holds libraries needed by the web application at runtime. This is where errors commonly arise due to missing, duplicate, or mismatched versions.

### 6.1. Checking Required Dependencies

Generate a runtime dependency list from the build report or dependency lock/report. Reconcile against the actual JARs in the WAR:

- JSON/XML libraries.
- JDBC driver if the application packages the driver itself.
- HTTP client.
- Logging bridges or adapters if required by the architecture.
- Framework runtime.
- Internal business libraries.
- Modules packaged from multi-module projects.

Do not rely on the IDE's dependency tree. The WAR may be built using a different profile or task than the IDE setup.

### 6.2. Detecting Duplicate JARs

Common scenarios:

- Two versions of the same library coexisting in `WEB-INF/lib`.
- A library copied into both `WEB-INF/classes` and `WEB-INF/lib`.
- A JAR containing classes overlapping with application classes.
- Multiple libraries pulling different versions of the same transitive dependency.
- Packaging a library already supplied by Tomcat or by a shared library.

For example:

~~~text
WEB-INF/lib/
├── jackson-core-2.15.jar
├── jackson-core-2.17.jar
├── commons-logging-1.2.jar
└── jcl-over-slf4j-2.0.jar
~~~

Having two Jackson versions in the same application signals an issue to investigate. `commons-logging` alongside a bridge can be valid in certain architectures, yet you must verify log routing works without forming loops.

### 6.3. Finding Duplicate Classes Across Multiple JARs

You can list the contents of individual JARs using:

~~~bash
jar tf WEB-INF/lib/example.jar
~~~

After extracting the WAR into a temporary directory, use dependency analysis tools to detect duplicate classes and conflicting libraries.

Not every pair of JARs with similar names has identical binaries. Compare versions, checksums, and manifest contents. Conversely, two differently named JARs can still carry the same classes.

### 6.4. Checking Container-Owned Libraries

Tomcat has internal libraries and APIs that applications should not bundle into a WAR. Do not place `catalina.jar`, `tomcat-util.jar`, or internal Tomcat implementations inside `WEB-INF/lib` unless there is an extraordinary, verified requirement.

Applications should compile against appropriate public APIs and let Tomcat provide the implementation. Direct reliance on internal classes can lock the application to one specific version and break during upgrades.

### 6.5. Checking Service Providers and META-INF/services

Some libraries register implementations via files in:

~~~text
META-INF/services/<fully-qualified-interface-name>
~~~

When bundling multiple JARs, build tools can drop or overwrite service descriptor files if shading/fat-JAR merging is misconfigured. Verify required providers—especially for logging, JDBC drivers, serializers, crypto providers, and framework extensions.

Not every WAR merges service files manually; inspect based on actual dependencies and build setup.

## 7. Checking Environment Configuration and Secrets

Artifacts should have a consistent structure across dev, staging, and production. Environment-specific values should be supplied at runtime.

### 7.1. Configurations Typically Checked

| Group | Example | Management Approach |
|---|---|---|
| Database | JDBC URL, pool size, timeout | JNDI Resource or secret/config injection |
| HTTP service | Base URL, connect/read timeout | Environment-specific configuration |
| Logging | Log level, log path | Logging config and runtime policy |
| Feature flags | Toggle features on/off | Config service or managed configuration |
| File storage | Upload path, temp path | Environment-provided paths |
| TLS | Keystore path, truststore, certificates | Secret store or restricted mount |
| Session | Cookies, timeout, persistence | Tomcat/app configuration |
| Security | OAuth issuer, client ID, key reference | Secret manager and secure config |

### 7.2. Searching for Accidentally Packaged Secrets

Scan contents for indicators such as:

- Passwords, API tokens, private keys.
- JDBC URLs containing username/password.
- OAuth client secrets.
- Cloud access keys.
- Keystores/truststores containing private keys.
- `.env`, `credentials.json`, `application-local.yml` files.
- Backups or dumps holding real data.

Automated secret scanning is necessary but does not guarantee catching everything. Combine scanning with configuration file reviews and file-list inspections. If a credential is found inside an artifact or repository, treat it as potentially compromised and follow your organization's credential rotation procedure.

### 7.3. Do Not Include Build-Machine Config in the WAR

Example configuration that should not be released:

~~~properties
db.url=jdbc:postgresql://localhost:5432/orders_dev
db.username=developer
db.password=local-password
upload.path=C:/Users/developer/tmp/uploads
service.url=http://localhost:8081/mock
~~~

The values above are illustrative. Use environment variables, JNDI Resources, mounted configuration, or a secret manager to supply values per environment.

If a framework packages multiple profile files into the WAR, check which profile is activated and whether files containing secrets were copied into the artifact. Simply naming a file `application-prod.properties` does not make its contents safe.

## 8. Inspecting Web Resources, JSPs, and Uploads

A WAR can contain all classes yet still lack resources the application relies on at runtime.

### 8.1. Static Resources

Verify:

- CSS, JavaScript, images, fonts, and favicons.
- Relative paths and context paths.
- Whether filenames respect case sensitivity on Linux.
- Whether resources were excluded from the package by build settings.
- Whether manifest or cache-busting hashes match between HTML and static files.

An application running on Windows can inadvertently use wrong filename casing and still work. Once deployed on Linux, requests can return 404.

### 8.2. JSPs and Templates

If the application uses JSP:

- Check that JSPs are in the right locations and copied into the WAR.
- Check tag libraries and related dependencies.
- Check file encodings.
- Check include paths and resource paths.
- If precompiling JSPs, verify generated classes are runtime-compatible and not missing metadata.

JSPs can be compiled on demand by Jasper. Having JSPs inside the WAR does not prove every JSP compiles cleanly. Consider adding a compile/precompile step or smoke-testing key views in the pipeline.

### 8.3. Uploads and Runtime Files

Do not package uploaded data or runtime files into the WAR. Such data belongs in dedicated storage with appropriate access permissions.

Verify:

- `location` for multipart temp files.
- The upload directory exists and is writable by the Tomcat account.
- Disk quotas and size limits.
- Temporary files are cleaned up.
- Paths do not point into the source tree or deploy directory where redeploy could overwrite them.
- Client-supplied filenames are never used directly as filesystem paths.

## 9. Security Checks on Package Contents

Security inspection must consider both the files and how they are deployed.

### 9.1. Sensitive Files and Directories

Exclude from the WAR unless intentionally part of the release:

~~~text
.git/
.svn/
.idea/
.vscode/
target/
build/
tmp/
logs/
*.log
*.bak
*.orig
*.swp
*.dump
.env
id_rsa
*.p12
*.jks
~~~

Do not apply this list blindly: some valid applications require files with certain extensions. Maintain a reviewed allowlist/denylist and inspect actual contents.

### 9.2. Inspecting Public Files

Every file at the web root should be assumed public. Verify:

- Source maps do not expose source code or internal paths.
- JSON files do not contain test data or secret configurations.
- Backups, debug endpoints, or admin pages were not copied in.
- Directory listings are not accidentally enabled in the application or web server.
- Sample upload files do not contain real data.

`WEB-INF` and `META-INF` have special web application access rules, yet they must not be treated as secret vaults. Anyone authorized to download the artifact can read them.

### 9.3. Inspecting Libraries and Licenses

Before release:

- Generate a Software Bill of Materials (SBOM) if supported by the pipeline.
- Scan dependencies for vulnerabilities.
- Check for end-of-life libraries or versions with relevant CVEs.
- Review licenses and distribution obligations.
- Store scan results alongside the build record.
- Ensure dependencies originate from trusted registries with matching checksums/provenance.

Do not conclude a package is safe simply because a vulnerability scanner reports zero issues. Scanners can lack data, miss runtime configuration context, or overlook custom-written code.

## 10. Verifying Artifact Integrity and Identity

Before deployment, prove that the artifact on the release host is the exact artifact that passed verification.

### 10.1. Attaching Version and Build Identity

The artifact should carry identifying metadata:

- Application name.
- Release version.
- Git commit or source revision.
- Build number.
- Build timestamp.
- Java/toolchain version.
- Profile or build variant.
- Artifact digest.

Non-secret build info can be written into `META-INF/MANIFEST.MF` or a dedicated metadata file:

~~~text
Manifest-Version: 1.0
Implementation-Title: Orders Web Application
Implementation-Version: 2.4.0
Build-Revision: 8f31c2a
Build-Jdk-Spec: 21
~~~

This is an illustrative example; custom fields should be standardized with your pipeline and metadata readers. Do not rely on `Implementation-Version` alone if it is not tied to a specific source revision.

### 10.2. Computing Checksums

Use SHA-256 to uniquely identify the file:

~~~bash
sha256sum orders.war
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\orders.war -Algorithm SHA256
~~~

Store the checksum in the release record. After uploading or copying to the server, recompute the checksum and compare. Identical filenames do not prove identical contents.

### 10.3. Reproducible Builds

If identical source revision, dependencies, and build environment produce a different WAR on each build, investigate causes such as timestamps, unstable file ordering, unpinned dependency versions, or build scripts pulling content from local machines.

Reproducible builds help:

- Verify artifacts.
- Investigate differences between releases.
- Rebuild releases when needed.
- Reduce the risk of an unverified-origin artifact entering production.

Do not rebuild an already-approved artifact right before deployment without reason and re-verification. Promote the exact verified artifact across environments.

## 11. Checking WAR Filename and Context Path

Tomcat can derive the Context path from the WAR filename when deploying per Host rules. For example:

| Artifact Name | Typically Derived Context Path |
|---|---|
| `orders.war` | `/orders` |
| `ROOT.war` | `/` |
| `admin-console.war` | `/admin-console` |
| `orders##002.war` | `/orders` with parallel deployment version `002` |

Naming and deployment behavior also depend on the Host, Context descriptors, and Tomcat's versioning rules. Confirm the actual application path to avoid accidentally deploying a new parallel Context alongside an old Context.

Check:

- The WAR filename matches the release plan.
- The Context path does not conflict with existing applications.
- `ROOT.war` is used only when intentionally replacing the root application.
- Parallel deployment versions are used deliberately with compatible session routing.
- External Context descriptors have matching names and paths.
- Reverse proxies route to the right context.

## 12. Checking File Permissions and Target Server Conditions

A valid WAR can still fail to deploy if Tomcat cannot read the file or write to runtime directories.

### 12.1. Read and Write Permissions

Verify:

- The account running Tomcat has read access to the WAR.
- Tomcat has permission to create and write inside `CATALINA_BASE/webapps` if the Host uses that directory.
- `work`, `temp`, and log directories have proper permissions.
- Upload paths and external config paths have proper permissions.
- Tomcat does not run under a more privileged account than necessary.
- The WAR and deploy directories are not writable by users lacking release privileges.

### 12.2. Disk Space and Filesystem

Verify capacity for:

- The original WAR.
- The exploded deployment directory.
- Compiled JSP output.
- Temporary uploads.
- Logs and heap dumps per policy.
- Previous release artifacts retained for rollback.

If the filesystem fills up during unpacking or JSP compilation, the Context may deploy partially or fail to initialize. Monitor inodes on Linux as well, not only byte capacity.

### 12.3. Exploded Deployment and autoDeploy

Tomcat can deploy a WAR as an exploded directory. Host settings such as `unpackWARs`, `autoDeploy`, and `deployOnStartup` govern how artifacts are detected and deployed.

Before deploying:

- Determine whether the Host uses `unpackWARs` or runs directly from the WAR.
- Determine whether `autoDeploy` and watchers may trigger redeployment when files change.
- Never copy an incomplete WAR into a directory actively watched by autoDeploy.
- Use a temporary name and atomic rename operation if supported by the deployment process.
- Avoid manually editing files inside an exploded directory when the WAR is the primary artifact source.

## 13. Automated Pre-Release Inspection Pipeline

The following steps can be embedded into a CI/CD pipeline.

~~~mermaid
flowchart TD
    A["Build WAR"] --> B["Record build identity"]
    B --> C["Check archive integrity"]
    C --> D["List and reconcile files"]
    D --> E["Validate descriptors and namespace"]
    E --> F["Check Java/Tomcat compatibility"]
    F --> G["Dependencies, duplicate classes, and SBOM"]
    G --> H["Secret scan and security scan"]
    H --> I["Compute SHA-256 and save release record"]
    I --> J["Deploy to staging"]
    J --> K["Smoke tests and log review"]
    K --> L{"Meets criteria?"}
    L -->|Yes| M["Promote the exact artifact"]
    L -->|No| N["Block release and preserve evidence"]
~~~

### 13.1. Recommended Inspection Gates

| Gate | PASS Condition | On FAIL |
|---|---|---|
| Archive | WAR readable, valid CRCs | Stop pipeline |
| Structure | Required entries match expected manifest | Stop and investigate build |
| Descriptor | Valid XML/schema, correct mappings | Stop pipeline |
| Runtime compatibility | Java/Tomcat/Servlet API match target | Stop pipeline |
| Dependency | No missing/duplicate dependencies outside allowlist | Stop or require review |
| Secret scan | No unresolved secrets detected | Block release and rotate if needed |
| Security scan | No findings exceeding policy | Block or require approved exception |
| Identity | Version, commit, and checksum saved | Do not promote artifact |
| Staging | Deploy and smoke tests pass | Do not promote to production |

Some findings may require manual review. If granting an exception, record scope, justification, owner, and review expiration date.

## 14. Inspecting a WAR with Practical Commands

Example manual verification sequence on Linux:

~~~bash
# 1. Test archive integrity
unzip -t orders.war

# 2. List contents
jar tf orders.war > war-contents.txt

# 3. Check key entries
grep -E 'WEB-INF/web.xml|WEB-INF/classes|WEB-INF/lib|META-INF/MANIFEST.MF' war-contents.txt

# 4. Compute checksum
sha256sum orders.war

# 5. Extract into a dedicated inspection directory
mkdir -p /tmp/orders-war-inspect
unzip -q orders.war -d /tmp/orders-war-inspect

# 6. List runtime libraries
find /tmp/orders-war-inspect/WEB-INF/lib -maxdepth 1 -type f -name '*.jar' -print
~~~

PowerShell example on Windows:

~~~powershell
$war = ".\orders.war"
$inspect = ".\orders-war-inspect"

Get-FileHash $war -Algorithm SHA256
jar tf $war
New-Item -ItemType Directory -Force $inspect
Push-Location $inspect
jar xf ..\orders.war
Get-ChildItem .\WEB-INF\lib -Filter *.jar
Pop-Location
~~~

These commands are examples. Use a dedicated temporary directory, clean up after inspection per policy, and avoid extracting untrusted artifacts into executable directories or locations holding sensitive data.

## 15. Staging Verification Before Production

Staging should closely mirror production in Java, Tomcat, Connector config, Context, JNDI resources, proxies, and dependencies.

### 15.1. Deploying the Exact Artifact

- Upload the exact WAR that was scanned and checksum-recorded.
- Verify the checksum after copying.
- Use the right Context path.
- Check deploy logs and Context state.
- Verify JNDI resources, file mounts, and permissions.
- Do not rebuild a separate WAR just for staging if the goal is validating the artifact production will run.

### 15.2. Post-Deploy Smoke Tests

Minimum checks:

- Health/readiness endpoint.
- Primary landing page or endpoint.
- Login and authorization.
- Database access.
- One critical downstream HTTP call.
- Static resources and JSPs/templates.
- Upload/download if supported by the application.
- Sessions and cookies.
- Logging and trace IDs.
- Error handling when a dependency is unavailable.

Smoke tests should use test data and avoid creating unintended production transactions.

### 15.3. Reviewing Logs and Metrics

After deploy, inspect:

- Catalina logs and application logs.
- Classloading or dependency errors.
- Deployment descriptor warnings.
- JSP compilation errors.
- JNDI lookup failures.
- Connection pool initialization.
- Context startup duration.
- HTTP 4xx/5xx rates, latency, and thread pool saturation.

Tomcat reporting that the Context started does not guarantee every business flow works. Run smoke tests and inspect metrics.

## 16. Safe Deployment and Rollback

### 16.1. Preserving Approved Artifacts

Each release should retain:

- Exact WAR file.
- SHA-256 checksum.
- Source revision.
- Build metadata.
- SBOM and scan results.
- Staging test results.
- Release notes and corresponding configuration.
- Previous artifact reserved for rollback.

Do not overwrite old artifacts with a different file of the same name without preserving checksums and history.

### 16.2. Rollback Workflow

If post-deploy smoke tests or metrics fail:

1. Halt rollout to remaining nodes.
2. Remove the failing node from the load balancer if needed.
3. Capture logs, metrics, and the checksum of the running artifact.
4. Restore the previously verified artifact.
5. Redeploy following the environment's procedure.
6. Verify Context, health checks, and core functionality.
7. Evaluate whether database migrations are backward-compatible or require separate steps.
8. Return the node to traffic only after verification.

Rolling back a WAR does not automatically roll back database schemas, message formats, caches, or written data. Migrations need forward/backward compatibility strategies and a separate recovery plan.

## 17. Common Errors Found During Package Inspection

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tomcat reports `UnsupportedClassVersionError` | Bytecode built for newer Java than runtime | Match Java target with actual service Java runtime |
| `ClassNotFoundException` | Missing JAR or unpackaged class | Check runtime dependencies and WAR contents |
| `NoSuchMethodError` | Runtime library version differs from compile version | Find duplicate JARs and compare dependency tree |
| `NoClassDefFoundError: javax/servlet/...` on Tomcat 10+ | App still uses legacy namespace | Migrate to Jakarta API or run compatible runtime |
| Servlet API class conflict | WAR bundles Servlet API | Set API scope to provided and remove JAR from WAR |
| Context deploys but requests return 404 | Mapping, Context path, or missing resource | Check web.xml, annotations, WAR filename, and logs |
| JSP compilation error | Missing taglib or dependency, incompatible JSP | Check Jasper logs, tag libraries, and runtime |
| JNDI lookup failure | Resource unconfigured on server or wrong lookup name | Reconcile Context Resource and resource-ref |
| App runs locally but fails on Linux | Case sensitivity differences or absolute paths | Check entry casing and external config paths |
| WAR contains secrets | Local profile or config file copied | Block release, remove file, and rotate credentials |
| Deploy accidentally runs wrong version | Copied wrong WAR or autoDeploy caught partial upload | Verify checksum, use atomic promotion |
| Rollback fails to restore business state | Incompatible database migration or data changes | Use compatible migrations and data recovery plan |

## 18. Lab Exercise: Auditing a WAR Before Deployment

The objective is to execute a repeatable inspection pass and preserve evidence.

### Step 1: Prepare the Artifact

Build a test WAR and record:

- Filename.
- Application version.
- Git commit.
- Java target.
- Intended Tomcat version.
- SHA-256.

Do not use a WAR containing real data or secrets.

### Step 2: Inspect Archive and Structure

1. Run `unzip -t` or an equivalent tool.
2. List contents with `jar tf`.
3. Inspect `WEB-INF/classes` and `WEB-INF/lib`.
4. Confirm required static resources, JSPs, and descriptors are present.
5. Search for `.env`, `.git`, logs, dumps, keys, and local configurations.

### Step 3: Check Descriptors and Compatibility

1. Read `WEB-INF/web.xml`.
2. Identify Servlet namespace and version.
3. Verify Java bytecode target.
4. Confirm Servlet API is not packaged in `WEB-INF/lib`.
5. Reconcile runtime dependencies against expected manifest.

### Step 4: Check Configuration and Security

1. Scan for secrets.
2. Scan dependencies for vulnerabilities.
3. Generate or inspect the SBOM.
4. Verify no private keys or credentials exist.
5. Verify public files contain no internal source/config.

### Step 5: Deploy to Staging

1. Copy the exact artifact and verify SHA-256.
2. Deploy onto Tomcat of the matching version.
3. Check Context startup and logs.
4. Run smoke tests.
5. Record metrics and test results.

### Step 6: Compile the Inspection Report

| Item | Result | Evidence |
|---|---|---|
| Archive integrity | PASS/FAIL | Unzip test output |
| WAR structure | PASS/FAIL | war-contents.txt |
| Descriptor | PASS/FAIL | web.xml/schema validation |
| Java/Tomcat compatibility | PASS/FAIL | Runtime version and class major version |
| Dependencies | PASS/FAIL | Dependency report/SBOM |
| Secret/security scan | PASS/FAIL | Scan report |
| Artifact identity | PASS/FAIL | Commit, version, SHA-256 |
| Staging deploy | PASS/FAIL | Tomcat logs and Context state |
| Smoke test | PASS/FAIL | Test report |
| Rollback artifact | PASS/FAIL | Previous artifact and checksum |

Promote only when all mandatory gates pass or an approved exception is recorded per the release process.

## 19. Final Pre-Server Deployment Checklist

### Artifact and Structure

- [ ] Correct application, version, commit, and build profile.
- [ ] WAR is readable and archive integrity passes.
- [ ] `WEB-INF`, `WEB-INF/classes`, and `WEB-INF/lib` structure is valid.
- [ ] Required static resources, JSPs, templates, and runtime files are present.
- [ ] No unintended build files, logs, backups, or source control artifacts exist.

### Compatibility and Dependencies

- [ ] Server Java runtime meets bytecode target.
- [ ] Tomcat and Servlet specification align.
- [ ] `javax`/`jakarta` namespace is right.
- [ ] Servlet API is not packaged in the WAR.
- [ ] No missing dependencies, duplicate JARs, or unresolved class conflicts exist.
- [ ] Service provider descriptors and logging bridges are correct.

### Configuration and Security

- [ ] Descriptors and annotation metadata are valid.
- [ ] Context path and resource configs are correct.
- [ ] No passwords, tokens, private keys, or `.env` files exist.
- [ ] Environment config is supplied from a managed runtime source.
- [ ] Public files contain no internal data.
- [ ] Dependencies and licenses have been checked against policy.

### Release and Operations

- [ ] SHA-256 is recorded and verified after copying.
- [ ] Exact same artifact was deployed to staging.
- [ ] Health checks, smoke tests, and log review passed.
- [ ] File permissions, disk space, and runtime paths are valid.
- [ ] Previous artifact and rollback checksum are ready.
- [ ] Database migrations and backward compatibility have been evaluated.

## 20. Expected Outcomes After This Lesson

After completing this lesson, the learner should be able to:

- Explain WAR structure and the role of key directories.
- List and inspect archive contents using `jar`, `unzip`, or equivalent tools.
- Validate deployment descriptors, annotation metadata, and Context descriptors.
- Verify Java, Tomcat, Servlet API, and `javax`/`jakarta` namespace compatibility.
- Detect missing dependencies, duplicate versions, class conflicts, and missing service providers.
- Detect local configurations, secrets, sensitive files, and content that should not be released.
- Verify checksums, build identity, and artifact provenance.
- Test-deploy on staging, run smoke tests, and evaluate logs/metrics.
- Prepare rollback artifacts and identify database migration risks.
- Establish a repeatable package audit checklist in CI/CD.

A WAR is ready for release when contents, provenance, compatibility, configuration, security, and recoverability have all been verified on the exact artifact. Retain inspection evidence along with checksums so every deployment environment runs the exact approved package.
