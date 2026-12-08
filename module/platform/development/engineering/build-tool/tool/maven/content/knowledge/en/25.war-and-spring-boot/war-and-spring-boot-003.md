# Web Resources, WAR Configuration, and Deliverable Inspection in Maven and Spring Boot

## 1. Objectives and Scope

When building a Java application serving HTTP on a servlet container, **WAR (Web Application Archive)** is a common deliverable format. Unlike a regular library JAR, a WAR has specific conventions for **web root**, **application classpath**, **libraries in `WEB-INF/lib`**, and **deployment descriptors**. The Maven WAR Plugin generates that structure; the Spring Boot Maven Plugin can further **repackage** it into a WAR that both deploys in a compatible servlet container and runs standalone with `java -jar`.

A seemingly minor change—such as placing an HTML file in `src/main/resources` instead of `src/main/webapp`—can change where the file ends up inside the WAR. A file appearing in `target/classes` does not prove the final file has the right path; a `BUILD SUCCESS` build also does not prove the WAR runs on the target container.

After this lesson, readers can:

1. Understand `<packaging>war</packaging>`, the `package` phase, and the `war:war` goal.
2. Properly separate **web assets**, **application classpath resources**, **test fixtures**, and runtime configuration data.
3. Use `src/main/webapp`, `src/main/resources`, `webResources`, `targetPath`, `includes`, and `excludes` for their intended purposes.
4. Configure the Maven WAR Plugin, handle `web.xml`, or initialize Servlets via Java/Spring Boot.
5. Distinguish a **traditional WAR** from a **Spring Boot executable WAR**, and `WEB-INF/lib` from `WEB-INF/lib-provided`.
6. Read and verify the final artifact with `jar tf`, `java.util.zip.ZipFile`, tests, and HTTP smoke tests.
7. Isolate deployment errors, 404 resources, context paths, servlet API conflicts, missing dependencies, and secrets leaking into the WAR.
8. Build a Java 17 + Spring Boot 3.3.5 project with unit/integration-style MockMvc tests and a post-package WAR inspection program.

**Key takeaway:** a WAR deliverable must be evaluated from **the final `.war` file and the real deployment environment**, not just from the source tree or IDE state.

## 2. How Do WAR, JAR, Plugins, and Lifecycle Differ?

| Concept | Example | Effect |
| --- | --- | --- |
| Project packaging | `war` | Selects WAR main artifact and default lifecycle bindings |
| Maven build phase | `package` | Packaging milestone in the default lifecycle |
| Plugin | `org.apache.maven.plugins:maven-war-plugin:3.4.0` | Builds WAR contents and archive |
| Plugin goal | `war:war` | Packages WAR from the current project |
| Main artifact | `demo:war-delivery-lab:1.0.0`, extension `war` | Main artifact to install/deploy |
| Web root | `src/main/webapp` | Resources near the WAR root or under `WEB-INF` |
| Classpath resource | `src/main/resources` | Resources flowing through `target/classes` to `WEB-INF/classes` |
| Dependency | `spring-webmvc`, `jakarta.servlet-api`, Tomcat... | Placed in the WAR according to Maven scope and repackaging |
| Spring Boot repackage | `spring-boot:repackage` | Builds executable WAR with Boot loader and corresponding layout |

A normal Maven project might have:

```xml
<modelVersion>4.0.0</modelVersion>
<groupId>demo</groupId>
<artifactId>war-delivery-lab</artifactId>
<version>1.0.0</version>
<packaging>war</packaging>
```

In the default lifecycle, `war:war` is bound to the `package` phase. With the default `finalName`, Maven produces:

```text
target/war-delivery-lab-1.0.0.war
```

Unlike a `.jar` file, a `war` project is designed around the **Servlet web application** layout. It does not inherently require a `main` method if it is only deployed to an external servlet container.

### 2.1. Maven Commands to Distinguish

```bash
mvn -B test
mvn -B package
mvn -B clean verify
mvn org.apache.maven.plugins:maven-war-plugin:3.4.0:war
```

- `mvn test` runs compile and test per the lifecycle, usually **not** packaging the WAR yet.
- `mvn package` runs earlier phases and builds the WAR.
- `mvn clean verify` clears old output, goes through packaging and subsequent phases; suitable for verifying a clean build.
- Calling **the `war:war` goal directly** does not automatically run all default lifecycle phases. If classes, resources, or generated outputs are missing, the WAR may be wrong or the build may fail.

**Do not replace `clean verify` with a direct call to `war:war`** in QA workflows. An archive may still be produced even if the test pipeline has not run properly.

## 3. Standard Structure of a Traditional WAR

A WAR can be visualized as follows:

```text
war-delivery-lab-1.0.0.war
├── META-INF/
│   └── MANIFEST.MF
├── pages/
│   └── about.html
├── meta/
│   └── release.txt
└── WEB-INF/
    ├── classes/
    │   ├── demo/war/WarLabApplication.class
    │   ├── demo/war/GreetingController.class
    │   ├── application.properties
    │   └── static/assets/site.css
    ├── lib/
    │   └── <runtime-libraries>.jar
    ├── lib-provided/          (when Spring Boot repackages an executable WAR)
    │   └── <container-provided-libraries>.jar
    └── private-note.txt
```

This is a **selective diagram**, not an exhaustive list of every plugin/framework entry. A real WAR may also have the Boot loader, Maven metadata, other resources/classes, and ZIP directory entries.

Important regions:

- **Web root**: `pages/about.html`, images, CSS, JS at the webapp root. The servlet container can serve suitable resources per its protection/servlet mapping rules.
- **`WEB-INF`**: internal area of the web application. A standard servlet container does not directly serve files here as public static URLs.
- **`WEB-INF/classes`**: production classes and application resources. This acts as a classpath root when the application is deployed as a WAR.
- **`WEB-INF/lib`**: JARs needed at runtime per scope/packaging, loaded into the application classloader by the container.
- **`WEB-INF/lib-provided`**: area used by a Spring Boot executable WAR for dependencies supplied by an external container upon deploy; the Boot loader uses them when running `java -jar`.
- **`META-INF/MANIFEST.MF`**: metadata, not equivalent to full deployment contents.

**Do not treat `WEB-INF` as an absolute secret vault.** Direct HTTP access is blocked by container standards, but anyone who obtains the WAR can still extract the archive and read the files. Secrets belong in a secret manager/runtime config, not embedded in the WAR.

## 4. Four Resource Groups to Separate

| Group | Common Input Path | Path Inside WAR | Meaning |
| --- | --- | --- | --- |
| Web-root assets | `src/main/webapp/pages/about.html` | `pages/about.html` | Content belonging to webapp root |
| App classpath resources | `src/main/resources/static/assets/site.css` | `WEB-INF/classes/static/assets/site.css` | Spring Boot static resource handler serves over HTTP when default config applies |
| Java bytecode | `src/main/java/demo/war/...java` | `WEB-INF/classes/demo/war/...class` | Application servlet/controller code |
| Test-only files | `src/test/resources/fixtures/test-only.txt` | Typically **absent** from WAR | Present only on test classpath |
| Extra webResources | `src/main/war-assets/release.txt` | e.g. `meta/release.txt` | Adds resources from a separate directory via WAR Plugin |
| External runtime secrets | Environment variable / secret mount / config service | **Not packaged** | Data supplied only at deploy/runtime |

The distinction between the two most important directories:

### 4.1. `src/main/webapp` Is the Web Root

The Maven WAR Plugin has the `warSourceDirectory` parameter, defaulting to `${basedir}/src/main/webapp`. Its contents are placed into the webapp root per configuration.

Example:

```text
src/main/webapp/
├── pages/about.html
└── WEB-INF/private-note.txt
```

When `war:war` runs, the files correspond to entries:

```text
pages/about.html
WEB-INF/private-note.txt
```

`pages/about.html` is a web root asset. `WEB-INF/private-note.txt` is internal to the container; the name "private" here only illustrates placement, **do not store real sensitive information** in it.

### 4.2. `src/main/resources` Is Java Classpath Resources

With the Maven Resources Plugin, `src/main/resources` is normally copied to `target/classes` in the `process-resources` phase. The WAR Plugin places these files under `WEB-INF/classes`:

```text
src/main/resources/static/assets/site.css
     ↓ resources:resources
target/classes/static/assets/site.css
     ↓ war:war
WEB-INF/classes/static/assets/site.css
```

In Spring Boot MVC, the classpath directory `/static` is one of the default static resource locations. With appropriate configuration, the HTTP path `/assets/site.css` maps to the resource `/static/assets/site.css`. **Do not confuse the HTTP path with the physical path inside the WAR.**

A plain Servlet application does not automatically inherit Spring Boot's static resource rules; the Servlet container and servlet mappings determine how resources are served.

### 4.3. `src/test/resources` Is Not a Release Web Asset

Files in `src/test/resources` go to `target/test-classes` for unit/integration tests and **are not added to the main WAR by default**. If a test fixture appears inside the WAR, check the build/resource roots or whether the WAR Plugin configuration copies too broadly.

A JUnit test being able to read a fixture **does not prove** whether the fixture was or was not packaged; you must inspect the `.war` archive after the `package` phase.

## 5. Maven WAR Plugin: Which Settings Affect Contents?

Notable parameters of `maven-war-plugin:3.4.0:war`:

| Parameter | Effect and Risk |
| --- | --- |
| `warSourceDirectory` | Web root input, defaults to `src/main/webapp` |
| `warSourceIncludes` / `warSourceExcludes` | Selects files in web root; may accidentally drop assets |
| `webResources` | Adds resources from other directories, with `filtering`, `targetPath`, include/exclude |
| `webXml` | Specifies deployment descriptor when needed by project |
| `failOnMissingWebXml` | Behavior when `web.xml` is missing; modern Servlet projects may not need it |
| `packagingIncludes` / `packagingExcludes` | Filters entries before packaging; wrong patterns can drop `WEB-INF/lib` |
| `webappDirectory` | Exploded WAR staging directory, usually `target/<finalName>` |
| `outputDirectory` | Directory holding the WAR file, usually `target` |
| `primaryArtifact` | Whether to treat this output as primary artifact; defaults to true |
| `classifier` | Produces an attached WAR when set, instead of main WAR |
| `overlays` | Merges contents from WAR dependencies; collisions must be managed |
| `resourceEncoding` / `propertiesEncoding` | Encoding for filtered resources |
| `delimiters` / `useDefaultDelimiters` | Placeholder interpolation rules |
| `outputTimestamp` | Supports deterministic archive entry timestamps |

**Do not assume every parameter has a CLI `-D` user property of the same name.** Check the goal documentation for the exact version. In particular, `packagingExcludes` is a final filter on the archive, **not an excuse to skip asset testing**.

### 5.1. Staging Directory and WAR File Are Two Different Outputs

When the Maven WAR Plugin runs, it may create:

```text
target/war-delivery-lab-1.0.0/
target/war-delivery-lab-1.0.0.war
```

The first is the **exploded/staging webapp directory**; the second is the **deliverable artifact**. A file present in staging but excluded during packaging might be absent from `.war`. Final QA must inspect the **ZIP entries inside the WAR**, not just the staging directory.

If the Spring Boot Maven Plugin runs `repackage` after the WAR Plugin, the `.war` file may be rewritten with the Boot loader and nested dependencies. In that case, inspect the **final WAR after repackaging**, not just the intermediate archive before it.

## 6. Is `WEB-INF/web.xml` Needed?

In older Servlet applications, `WEB-INF/web.xml` declares servlets, filters, listeners, mappings, startup settings, and other deployment metadata. Conceptual example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <!-- Servlets/filters can be declared here if needed -->
</web-app>
```

This is only a **structural pattern to recognize a descriptor**, not the configuration of a runnable application in this lesson. A real `web.xml` must conform to the specific Jakarta EE/Servlet version schema of the container.

With Servlet 3.0+ and Spring Boot following annotations/`SpringBootServletInitializer`, projects usually **do not need** `web.xml`. Maven WAR Plugin 3.4.0 has `failOnMissingWebXml`; per documentation, since 3.1.0 it can default to false if the project has a Servlet 3.0 API or newer dependency. To avoid relying on inference, the lesson's example sets it explicitly:

```xml
<failOnMissingWebXml>false</failOnMissingWebXml>
```

**Do not add an empty `web.xml` just to "fix" a missing descriptor in a Spring Boot WAR.** Determine whether the app uses `ServletInitializer`/annotations or a traditional descriptor. Conversely, if a legacy system depends on `web.xml`, merely toggling the flag will not make it work without the required configuration.

## 7. Configuring Additional Web Resources with `webResources`

By default, `src/main/webapp` is recognized by the WAR Plugin. However, you may need to bring files from another directory into the WAR, such as public build metadata or assets pre-built by a pipeline.

POM example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-war-plugin</artifactId>
    <version>3.4.0</version>
    <configuration>
        <webResources>
            <resource>
                <directory>${project.basedir}/src/main/war-assets</directory>
                <targetPath>meta</targetPath>
                <filtering>true</filtering>
                <includes>
                    <include>release.txt</include>
                </includes>
            </resource>
        </webResources>
        <delimiters>
            <delimiter>@</delimiter>
        </delimiters>
        <useDefaultDelimiters>false</useDefaultDelimiters>
        <resourceEncoding>UTF-8</resourceEncoding>
    </configuration>
</plugin>
```

This is a **plugin snippet**; when adding it to a real POM, merge it with the existing WAR Plugin configuration rather than declaring two plugins with different versions that inadvertently override each other.

If `src/main/war-assets/release.txt` contains:

```text
build.version=@project.version@
```

and the project version is `1.0.0`, the expected output in the WAR is:

```text
meta/release.txt
```

with contents:

```text
build.version=1.0.0
```

`targetPath` specifies the file's location in the WAR **relative to the web root**; it does not create a main Java source root. `<filtering>true</filtering>` enables token substitution, while restricting `includes` avoids accidentally filtering images or binary JARs.

### 7.1. Filtering and Sensitive Data

Filtering substitutes **build-time values** into files. It works well for non-sensitive versions/names, but carries risks:

- Environment-specific values cause WARs from the same commit to differ byte-for-byte.
- A JavaScript/template/framework token is replaced unintentionally.
- Binary files get corrupted when filtered as text.
- Secrets are written directly into artifacts or CI logs.

Only filter **explicitly specified text files**; leave other assets unfiltered. For complex JSON/YAML files, parse/validate the output rather than merely checking that a token was replaced. For runtime tokens such as `${DB_PASSWORD}` or `${SPRING_PROFILES_ACTIVE}`, do not let Maven filtering substitute and embed secrets into the WAR. Use runtime configuration from the deployment environment.

### 7.2. Binary Assets Need Byte Preservation

A WAR may contain PNGs, JPEGs, fonts, PDFs, ZIPs, and many other binary files. If byte integrity must be preserved, pass them through an **unfiltered copy** and compare SHA-256 hashes before and after extraction from the WAR.

The Maven WAR Plugin supports `nonFilteredFileExtensions` when using `webResources` filtering; however, separating filtered text into its own directory/`includes` is usually easier to review. Do not treat a filename extension as proof of file validity; tooling should inspect actual content.

### 7.3. Excludes Can Remove Critical Files

The configuration snippet:

```xml
<packagingExcludes>**/*.bak,**/.DS_Store</packagingExcludes>
```

is used in the runnable example to exclude backup/editor noise from the archive. Be very careful when writing broader patterns, such as accidentally excluding `WEB-INF/lib/**`, `WEB-INF/classes/**`, service descriptors, or JSP dependencies. The WAR may still be built, yet fail to run.

## 8. Traditional WAR vs. Spring Boot WAR

| Characteristic | Traditional WAR | Spring Boot Executable WAR |
| --- | --- | --- |
| Maven packaging | `war` | `war` |
| Main steps | `maven-war-plugin:war` | WAR Plugin, then Boot `repackage` |
| External container required? | Usually yes | Can deploy externally **or** run embedded |
| `java -jar` launch | Not by default | Yes, when Boot plugin packages executable WAR |
| Manifest entry | Java `Main-Class` not mandatory | Boot launcher `WarLauncher` and `Start-Class` |
| Production classes | `WEB-INF/classes` | `WEB-INF/classes` |
| Regular libraries | `WEB-INF/lib` | `WEB-INF/lib` |
| Provided dependencies | Not packaged into runtime libs of traditional WAR | Boot repackage can place them in `WEB-INF/lib-provided` |
| Web app initialization | `web.xml`/Servlet initializer/annotations | `SpringBootServletInitializer` on external deploy |
| Static files | Decided by Servlet container/framework config | Boot MVC auto-configures static locations such as `classpath:/static/` |
| Compatibility | Depends on Servlet spec and container | Also depends on Boot/Spring/Jakarta namespace versions |

**Not every Spring Boot application should use WAR.** Many Spring Boot services are shipped as executable JARs. WAR makes particular sense when deploying to an externally managed servlet container, integrating with a legacy WAR environment, or meeting specific distribution requirements.

### 8.1. Spring Boot WAR Needs `SpringBootServletInitializer`

With Spring Boot MVC, an application class can extend `SpringBootServletInitializer` and override `configure(SpringApplicationBuilder)`. When a traditional servlet container starts the WAR, this path builds the Spring `ApplicationContext`.

A `public static void main` method is still needed for standalone execution with the Boot launcher. The example project in Section 12 supports **both**.

### 8.2. `provided` Scope for Embedded Tomcat

When a WAR is deployed to an external Tomcat, the servlet container supplies the Tomcat/Servlet engine. If the app also puts a different engine version into `WEB-INF/lib`, classloader or API conflicts can occur.

Per Spring Boot guidelines, in Maven you can declare `spring-boot-starter-tomcat` with `provided` scope. With an executable WAR repackaged by the Boot plugin, `provided` dependencies needed for standalone execution can be placed in `WEB-INF/lib-provided`. Boot `WarLauncher` knows how to read them on `java -jar`; an external Tomcat does not automatically treat them as application libraries in `WEB-INF/lib`.

Note that Spring Boot dependency scopes are resolved by the Maven Resolver from the effective POM. Do not guess solely from the dependency tree of `spring-boot-starter-web` when a project has many direct/transitive dependencies.

### 8.3. Choosing a Compatible Servlet Container and JDK

Spring Boot 3.x uses the **Jakarta** ecosystem; Tomcat 10.1 is an example servlet container matching the Servlet 6.0 line. Tomcat 9 uses legacy `javax.servlet` APIs and is **not** an equivalent environment for deploying a Spring Boot 3.x WAR like the example.

Check:

- Java bytecode target release, JDK running Maven, and JDK running the servlet container.
- Servlet API/package namespace and supported Tomcat/Jetty/Undertow version.
- Context path and reverse proxy configuration of the target environment.
- How the container supplies the servlet engine and `provided`-scoped JARs.
- Actual release notes for the Boot/container version, rather than assuming "any `.war` file" is compatible.

**Spring WebFlux** is not supported for traditional Servlet WAR deployment in Spring Boot guidelines; do not change the `packaging` of a reactive Netty app to `war` and assume it behaves like Spring MVC.

## 9. Security of `WEB-INF`, `META-INF`, and Deliverable Data

Files inside `WEB-INF` are usually not served directly by the servlet container over a URL. However:

1. **A WAR can be extracted with ZIP tools**, so data inside it must not be considered secret.
2. Java classes/resources on the classpath can read `WEB-INF/classes/...` if the program has access.
3. Static assets in the web root can be served by the container or resource handler, depending on configuration.
4. If a misconfiguration copies `secrets.properties` into the web root instead of runtime config, the system risks data exposure.
5. Even unused files inside a WAR increase security audit surface and distribution size.

Do not package passwords, private keys, database dumps, test fixtures containing real data, or internal environment files into a WAR. Use a secret manager, environment variables, mounted files, or an appropriate config provider.

**A `WEB-INF/private-note.txt` file in the example only holds demo text**; it does not mean credentials should be stored there.

## 10. Build Outputs to Verify in Order

For a WAR project:

```text
src/main/java                   → compile                → target/classes
src/main/resources              → process-resources     → target/classes
src/main/webapp                 → war:war               → root entries of the WAR
src/main/war-assets             → war:webResources      → meta/... inside the WAR
src/test/java                   → test-compile          → target/test-classes
src/test/resources              → process-test-resources → target/test-classes
target/classes                  → war:war               → WEB-INF/classes
Maven runtime dependencies      → war:war               → WEB-INF/lib
Spring Boot Maven Plugin        → repackage             → Boot loader + executable WAR layout
```

This is a logical diagram; actual plugin goals/phases and execution order depend on the POM. The demo uses the Spring Boot starter parent, WAR Plugin, and Boot Maven Plugin with the `repackage` binding provided by the parent.

### 10.1. Do Not Inspect the Wrong Intermediate Output

- `target/classes`: proves compiler/resources ran.
- `target/test-classes`: proves test sources/resources were prepared.
- `target/<finalName>/`: WAR staging/exploded layout.
- `target/<finalName>.war`: **the deliverable file**.
- `target/surefire-reports`: unit test evidence, not WAR contents.
- `target/<finalName>.war.original` or similar backup: may be created by Boot Plugin on repackage; not automatically the deliverable artifact.
- `target/reports`: not the location of the main WAR.

In CI, collect the exact WAR **after all post-processing plugins**, avoiding uploading the pre-repackage WAR to the server by mistake.

## 11. Context Path and URLs on Deployment

The same WAR can run in two ways:

1. **Standalone** via `java -jar`: Boot uses the embedded container; with default configuration it typically listens on port 8080 and root context path `/`.
2. **Deployed to external Tomcat**: the WAR is placed at a context; Tomcat typically derives the context path from the WAR filename when using auto-deployment, e.g. `war-delivery-lab.war` → `/war-delivery-lab`, though specific host/context configurations can override it.

Thus, the controller endpoint `/api/hello` can be called via:

```text
http://localhost:8080/api/hello                    (standalone, root context)
http://localhost:8080/war-delivery-lab/api/hello    (external Tomcat, corresponding context path)
```

These are **example URLs for an environment the learner has started**, not a live service. If deploying to another context, update the URL prefix to match the container or reverse proxy configuration.

**Do not try to solve every 404 by copying resources into multiple places.** First check the context path, dispatcher mappings, static resource handler, welcome file, and the actual URL the HTTP client is requesting.

## 12. Complete Hands-On Project: Java 17 + Spring Boot WAR

This example includes:

- **Spring Boot MVC** with a REST endpoint `GET /api/hello`.
- A CSS file in **classpath static resources**.
- An HTML file in the **web root** `src/main/webapp`.
- An internal resource file under `WEB-INF` (demo text only).
- `webResources` filtering a release metadata file into `meta/release.txt`.
- A fixture present only on the **test classpath**.
- Four JUnit tests using Spring Boot MockMvc and the classpath.
- `spring-boot-maven-plugin:repackage` so the WAR both runs with `java -jar` and fits an external container when the environment is compatible.
- A Java 17 tool reading the final WAR itself to verify layout, file filtering, manifest, and absence of the test fixture.

### 12.1. Prerequisites and Versions

- **JDK 17+**; the example compiles targeting Java 17.
- Maven 3.6.3+ compatible with the selected plugins.
- Spring Boot **3.3.5** and dependency versions managed by the Spring Boot BOM.
- Maven WAR Plugin **3.4.0**, declared explicitly.
- Access to a Maven repository containing dependencies/plugins, or a valid cache.
- For external deployment, a compatible servlet container such as **Tomcat 10.1** on a supported Java runtime.

These versions are chosen for lab stability and **are not claimed to be the latest at the time of reading**. For production projects, follow security/support policies and apply approved patches.

### 12.2. Directory Tree

```text
war-delivery-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/demo/war/
│   │   │   ├── WarLabApplication.java
│   │   │   └── GreetingController.java
│   │   ├── resources/
│   │   │   ├── application.properties
│   │   │   └── static/assets/site.css
│   │   ├── webapp/
│   │   │   ├── pages/about.html
│   │   │   └── WEB-INF/private-note.txt
│   │   └── war-assets/
│   │       └── release.txt
│   └── test/
│       ├── java/demo/war/WarLabApplicationTests.java
│       └── resources/fixtures/test-only.txt
└── tools/
    └── InspectWar.java
```

`tools/InspectWar.java` sits outside Maven Java source roots; it is a post-package inspection tool run via Java source-file mode. It does not need to be added to the main WAR.

### 12.3. Complete `pom.xml`

File `war-delivery-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.5</version>
        <relativePath/>
    </parent>

    <groupId>demo</groupId>
    <artifactId>war-delivery-lab</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>
    <name>war-delivery-lab</name>

    <properties>
        <java.version>17</java.version>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-tomcat</artifactId>
            <scope>provided</scope>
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
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
                <configuration>
                    <warSourceDirectory>${project.basedir}/src/main/webapp</warSourceDirectory>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                    <warSourceExcludes>**/*.bak,**/.DS_Store</warSourceExcludes>

                    <webResources>
                        <resource>
                            <directory>${project.basedir}/src/main/war-assets</directory>
                            <targetPath>meta</targetPath>
                            <filtering>true</filtering>
                            <includes>
                                <include>release.txt</include>
                            </includes>
                        </resource>
                    </webResources>

                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                    <resourceEncoding>UTF-8</resourceEncoding>
                    <propertiesEncoding>UTF-8</propertiesEncoding>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why does this configuration work?**

1. `spring-boot-starter-parent:3.3.5` manages a set of dependency/plugin versions and configures **`repackage`** for the Spring Boot Maven Plugin when declared in the build.
2. `packaging=war` makes the Maven WAR Plugin build the WAR in the `package` phase; the Boot Plugin then runs `repackage` into an executable WAR per parent config.
3. `spring-boot-starter-web` provides MVC and web application components.
4. Directly declaring `spring-boot-starter-tomcat` with `provided` scope follows Spring Boot guidance to avoid container conflicts on external deployment. With Boot `repackage`, `provided` dependencies needed for standalone runs go into `WEB-INF/lib-provided`.
5. The WAR Plugin uses `webResources` to copy/filter a single text file. Other `src/main/webapp` files are copied as war sources.
6. There is no `web.xml`; the Spring Boot application uses `SpringBootServletInitializer` and the Servlet initializer mechanism.
7. `*.java` files compile into `WEB-INF/classes`; `src/test` is not packaged into the main WAR.
8. `project.build.outputTimestamp` stabilizes archive entry timestamps; it **does not by itself guarantee** byte-for-byte WAR reproducibility if other inputs change.

**Note:** because the starter parent is used, the sample POM **does not declare a second `spring-boot:repackage` execution**. If your project does not use the starter parent, you must configure the plugin execution per Boot Maven Plugin documentation; do not copy this configuration blindly into a POM with a different parent/BOM.

### 12.4. Application Class: `WarLabApplication.java`

File `src/main/java/demo/war/WarLabApplication.java`:

```java
package demo.war;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class WarLabApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(WarLabApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(WarLabApplication.class, args);
    }
}
```

The `configure` method handles startup when the WAR is deployed into an external servlet container. The `main` method runs the executable WAR with the Boot loader. Both must share the same application sources configuration so the two launch paths do not behave differently.

We use `demo.war` as the root package so Spring Boot component scanning detects the controller in the same package.

### 12.5. REST Endpoint: `GreetingController.java`

File `src/main/java/demo/war/GreetingController.java`:

```java
package demo.war;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {

    @GetMapping(value = "/api/hello",
                produces = MediaType.TEXT_PLAIN_VALUE)
    public String hello() {
        return "WAR OK";
    }
}
```

This is a minimal REST endpoint with no external database/network access. With Spring MVC running at the root context, HTTP GET `/api/hello` returns the exact response body:

```text
WAR OK
```

That line is the **HTTP response body**, not the full Spring Boot startup console log. Headers, status line, and startup output are not represented as a fixed stdout block.

### 12.6. Application Properties and Static CSS on the Classpath

File `src/main/resources/application.properties`:

```properties
spring.application.name=war-delivery-lab
```

Neither `server.servlet.context-path` nor `server.port` is set in the lesson so defaults apply when running standalone. On external deployment, the servlet container/context settings determine the URL prefix.

File `src/main/resources/static/assets/site.css`:

```css
body {
    color: navy;
}
```

After `process-resources`, the CSS is in `target/classes/static/assets/site.css`. In the WAR, the corresponding path is:

```text
WEB-INF/classes/static/assets/site.css
```

With the default Spring Boot MVC static resource handler, the corresponding HTTP path when running at the root context is:

```text
/assets/site.css
```

Do not open `/WEB-INF/classes/static/assets/site.css`: that is an **internal archive path**, not a public HTTP URL.

### 12.7. Web-Root Page and Internal `WEB-INF` Resource

File `src/main/webapp/pages/about.html`:

```html
<!doctype html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <title>WAR Delivery Lab</title>
</head>
<body>
    <h1>WAR Delivery Lab</h1>
    <p>Đây là trang HTML được đóng gói từ src/main/webapp.</p>
</body>
</html>
```

After WAR packaging, the archive must contain the entry:

```text
pages/about.html
```

Whether an HTTP request to `/pages/about.html` is served is also affected by the Servlet container, DispatcherServlet mappings, and resource handler, especially on external deployment. This lab **verifies the WAR entry** and does not assume an untested URL works.

File `src/main/webapp/WEB-INF/private-note.txt`:

```text
Internal demo resource, not a secret.
```

The output is `WEB-INF/private-note.txt`. Standard servlet containers do not expose this file at a public static URL, yet anyone with the WAR file can extract and read it. Do not replace the demo content with real credentials.

### 12.8. File Filtered by the WAR Plugin

File `src/main/war-assets/release.txt`:

```text
build.version=@project.version@
```

The WAR Plugin is configured with `webResources`, `filtering=true`, delimiter `@`, and `targetPath=meta`. Since the POM declares `<version>1.0.0</version>`, the file inside the WAR must be:

```text
meta/release.txt
```

with contents:

```text
build.version=1.0.0
```

This is an example of **non-sensitive** build metadata. Using `@DB_PASSWORD@` with the same mechanism would embed secrets into the WAR artifact and must be avoided.

### 12.9. Test-Only Fixture

File `src/test/resources/fixtures/test-only.txt`:

```text
fixture-only
```

Maven copies this to `target/test-classes/fixtures/test-only.txt` when running tests. It is **not** included in the main WAR by default. The test confirms the fixture is on the test classpath, while the WAR inspection tool confirms `fixtures/test-only.txt` is absent.

### 12.10. Four Tests Using Spring Boot Test and MockMvc

File `src/test/java/demo/war/WarLabApplicationTests.java`:

```java
package demo.war;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class WarLabApplicationTests {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void helloEndpointReturnsBody() throws Exception {
        mockMvc.perform(get("/api/hello"))
                .andExpect(status().isOk())
                .andExpect(content().string("WAR OK"));
    }

    @Test
    void classpathCssIsServedBySpringMvc() throws Exception {
        mockMvc.perform(get("/assets/site.css"))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        containsString("color: navy;")));
    }

    @Test
    void cssExistsOnTestClasspath() throws IOException {
        try (InputStream stream = getClass().getResourceAsStream(
                "/static/assets/site.css")) {
            assertNotNull(stream);
            String css = new String(stream.readAllBytes(),
                                    StandardCharsets.UTF_8);
            assertTrue(css.contains("color: navy;"));
        }
    }

    @Test
    void testOnlyFixtureExistsForTests() throws IOException {
        try (InputStream stream = getClass().getResourceAsStream(
                "/fixtures/test-only.txt")) {
            assertNotNull(stream);
            String value = new String(stream.readAllBytes(),
                                      StandardCharsets.UTF_8).strip();
            assertEquals("fixture-only", value);
        }
    }
}
```

Explanation:

- `@SpringBootTest` and `@AutoConfigureMockMvc` create a Spring context and simulate HTTP via MockMvc **without starting a real Tomcat on a TCP port**.
- The first two tests verify the controller and static resource handler.
- The third test confirms the CSS also exists on the classpath, not just via an HTTP mapping returning something else.
- The last test proves the fixture is present on the test classpath, **not yet proving** it is absent from the WAR. That is verified in `tools/InspectWar.java`.
- All four tests use Java 17, JUnit Jupiter 5, and test libraries managed by `spring-boot-starter-test`.
- MockMvc tests **do not** replace a smoke test on an external Tomcat. A separate deployment smoke test is required to verify context path, container API, classloading, and real static resources.

## 13. Inspecting the Project After `mvn clean verify`

From `war-delivery-lab/`:

```bash
mvn -version
mvn -B clean verify
```

With matching project, Maven repository, and JDK, expected sequence:

1. Clean Plugin deletes old `target`.
2. Resources Plugin copies `application.properties` and `static/assets/site.css`.
3. Compiler Plugin compiles `WarLabApplication` and `GreetingController`.
4. Test resources and test compilation prepare the fixture and test class.
5. Surefire runs **4 tests**, expecting `0 failures, 0 errors, 0 skipped`.
6. WAR Plugin builds `target/war-delivery-lab-1.0.0.war` in Servlet WAR layout.
7. Spring Boot Maven Plugin repackages the WAR, adding the Boot loader, nested dependencies, and manifest for an executable WAR.
8. Maven reaches the `verify` phase and reports success if all required goals completed.

Main deliverable file:

```text
target/war-delivery-lab-1.0.0.war
```

Unit test reports are typically at:

```text
target/surefire-reports/
```

**Do not infer that 4 tests ran just from the Maven exit code** if the POM was modified to skip tests. Read the fresh Surefire XML/TXT files.

### 13.1. Inspecting WAR Entries with `jar tf`

From the project root:

```bash
jar tf target/war-delivery-lab-1.0.0.war
```

Look for entries:

```text
META-INF/MANIFEST.MF
WEB-INF/classes/demo/war/WarLabApplication.class
WEB-INF/classes/demo/war/GreetingController.class
WEB-INF/classes/application.properties
WEB-INF/classes/static/assets/site.css
pages/about.html
WEB-INF/private-note.txt
meta/release.txt
org/springframework/boot/loader/launch/WarLauncher.class
```

This is the **set of key entries**, not the full `jar tf` output. Spring Boot repackaging also creates nested JARs under `WEB-INF/lib` and `WEB-INF/lib-provided`, plus additional metadata.

The main WAR **should not contain**:

```text
WEB-INF/classes/demo/war/WarLabApplicationTests.class
fixtures/test-only.txt
WEB-INF/classes/fixtures/test-only.txt
```

Test classes and fixtures do not belong in production sources. If they appear, investigate Maven `resources`/`testResources` and plugin copy/packaging rather than treating it as normal just because tests passed.

### 13.2. Checking That the Release File Placeholder Was Replaced

Seeing `meta/release.txt` in `jar tf` **is not enough** to prove filtering succeeded. You must read the entry contents. You can use `jar xf` into a temporary directory or the Java program in Section 14.

Exact expected value:

```text
build.version=1.0.0
```

If `@project.version@` still appears, check `webResources`, `filtering`, `delimiters`, and plugin version. If the output differs from the POM version, inspect user properties/profiles/effective POM instead of editing the WAR file manually.

## 14. Java 17 Tool to Inspect the **Actual Deliverable WAR**

Use `java.util.zip.ZipFile` to read the archive and `java.util.jar.Manifest` to read the manifest. Because this is a WAR repackaged by Spring Boot, we inspect both **standard WAR layout** and **Boot launcher**, not merely file existence.

File `tools/InspectWar.java`:

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.Manifest;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public final class InspectWar {
    private InspectWar() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Provide exactly one WAR path");
        }

        try (ZipFile zip = new ZipFile(Path.of(args[0]).toFile())) {
            ZipEntry manifestEntry =
                    zip.getEntry("META-INF/MANIFEST.MF");
            if (manifestEntry == null) {
                throw new IllegalStateException("Missing WAR manifest");
            }

            Manifest manifest;
            try (InputStream stream = zip.getInputStream(manifestEntry)) {
                manifest = new Manifest(stream);
            }

            Attributes attrs = manifest.getMainAttributes();
            System.out.println("WAR main: "
                    + attrs.getValue(Attributes.Name.MAIN_CLASS));
            System.out.println("WAR start: "
                    + attrs.getValue("Start-Class"));
            System.out.println("API class: "
                    + (zip.getEntry(
                        "WEB-INF/classes/demo/war/GreetingController.class")
                       != null));
            System.out.println("Static asset: "
                    + (zip.getEntry(
                        "WEB-INF/classes/static/assets/site.css")
                       != null));
            System.out.println("Webroot page: "
                    + (zip.getEntry("pages/about.html") != null));

            ZipEntry release = zip.getEntry("meta/release.txt");
            if (release == null) {
                throw new IllegalStateException("Missing release metadata");
            }
            String releaseText;
            try (InputStream stream = zip.getInputStream(release)) {
                releaseText = new String(stream.readAllBytes(),
                        StandardCharsets.UTF_8).strip();
            }
            System.out.println("Filtered metadata: " + releaseText);

            System.out.println("Test class: "
                    + (zip.getEntry(
                        "WEB-INF/classes/demo/war/WarLabApplicationTests.class")
                       != null));
            System.out.println("Test fixture: "
                    + (zip.getEntry("fixtures/test-only.txt") != null));
            System.out.println("Boot loader: "
                    + (zip.getEntry(
                        "org/springframework/boot/loader/launch/WarLauncher.class")
                       != null));
            boolean hasProvided = zip.stream().anyMatch(
                    entry -> entry.getName().startsWith("WEB-INF/lib-provided/")
                          && entry.getName().endsWith(".jar"));
            System.out.println("Provided libs: " + hasProvided);
        }
    }
}
```

Java 17 supports **source-file mode**. After creating `tools/InspectWar.java`, run from the project root:

```bash
java tools/InspectWar.java target/war-delivery-lab-1.0.0.war
```

With the sample POM and proper Spring Boot 3.3.5 repackaging, **expected stdout for this command alone**:

```text
WAR main: org.springframework.boot.loader.launch.WarLauncher
WAR start: demo.war.WarLabApplication
API class: true
Static asset: true
Webroot page: true
Filtered metadata: build.version=1.0.0
Test class: false
Test fixture: false
Boot loader: true
Provided libs: true
```

These lines follow the declared structure. If actual stdout differs, **do not alter the expected output to hide errors**: use the discrepancy to diagnose Spring Boot repackaging, WAR Plugin/`webResources`, or mispackaged test sources. The inspection program prints `false` without returning a non-zero exit code, so for real CI use you should add assertions/exit policy for every mandatory condition or a script that validates the output.

### 14.1. Java Inspection API vs. Manual Unzip

`jar tf` shows **filenames inside the WAR**. `ZipFile` verifies:

- Does the manifest have the right `Main-Class`/`Start-Class`?
- Did the controller/application classes land in `WEB-INF/classes`?
- Does the CSS have the right entry for classpath static resources?
- Are the webroot HTML and filtered metadata present in the archive?
- Were test classes/fixtures excluded from the deliverable?
- Are the Boot loader and `WEB-INF/lib-provided` present after repackaging?

This validates the **artifact from the actual build**, which is stronger than merely seeing a `target` directory in the workspace.

To verify binary assets, read the exact bytes of the `ZipEntry` and compare checksums with the input. Do not use `String` to compare binary files such as PNG or PDF.

## 15. Running the Standalone Executable WAR

After `mvn -B clean verify`:

```bash
java -jar target/war-delivery-lab-1.0.0.war
```

This is a continuous server process, **not a command that prints one line and exits**. If port 8080 is free and the environment is valid, Spring Boot starts embedded Tomcat. The console produces many startup logs depending on Boot/logging/JDK, so the lesson does not pretend to provide exact startup stdout.

Open a **second terminal** to test the API:

```bash
curl -fsS http://localhost:8080/api/hello
```

Expected response body:

```text
WAR OK
```

Check the CSS:

```bash
curl -fsS http://localhost:8080/assets/site.css
```

Expected response body contains:

```css
body {
    color: navy;
}
```

If checking byte-for-byte, the result may or may not have a trailing newline depending on how the file was created; the CSS content is `site.css` from source.

**Do not ask `curl` to access `/WEB-INF/classes/...`**: that is an internal packaging path, not a public Spring MVC static resource URL.

Stop the server normally (e.g., Ctrl+C in the terminal that launched it). If port 8080 is busy, pass the Boot-supported runtime option:

```bash
java -jar target/war-delivery-lab-1.0.0.war --server.port=8081
```

Then test `http://localhost:8081/api/hello`. This option applies when running Boot standalone; on external Tomcat, HTTP connectors/ports are usually managed by the external container rather than just changing `server.port` in the WAR.

## 16. Deploying the Same WAR to External Tomcat

A Spring Boot MVC WAR configured with `SpringBootServletInitializer` and Tomcat `provided` scope can be deployed to a **compatible external Tomcat**, such as Tomcat 10.1 with a supported Java version and no application/container conflicts.

Conceptual procedure:

1. Confirm the final WAR passed Maven build/tests and artifact inspection.
2. Confirm Tomcat/Servlet/JDK versions against the compatibility matrix.
3. Stop or use safe deployment mechanisms per operational procedures.
4. Deploy the verified WAR file to the permitted context.
5. Wait for the container to report successful application startup.
6. Test endpoints with the actual context path.
7. Verify static assets and external configuration/secret injection.
8. Monitor server logs and rollback procedures.

If Tomcat uses auto-deploy in the `webapps` directory and the file is named `war-delivery-lab.war`, the context is typically `/war-delivery-lab`. The URL can then be:

```text
http://localhost:8080/war-delivery-lab/api/hello
```

The response body remains `WAR OK` if the app starts properly. **Do not assume the context path from `artifactId` if the deployment environment uses custom configuration**, such as `context.xml`, virtual hosts, proxy rewrites, or root context.

### 16.1. Why Does External Deployment Not Need Embedded Tomcat in `WEB-INF/lib`?

External Tomcat provides the Servlet engine itself; `tomcat-embed` libraries inside `WEB-INF/lib-provided` of a **Boot executable WAR** are not treated by the container as regular webapp libraries from `WEB-INF/lib`. When running `java -jar`, the Boot loader adds those `provided` dependencies to the standalone classpath.

This is a core difference between a **Spring Boot executable WAR** and a traditional WAR containing only `WEB-INF/classes` and `WEB-INF/lib`. Do not manually copy JARs from `WEB-INF/lib-provided` into `WEB-INF/lib` as a deployment step unless specifically instructed for compatibility.

### 16.2. Choosing Between JAR and WAR

If the application only needs to run standalone or in a container image, an executable Spring Boot JAR is usually simpler. Choose WAR when there is a clear reason: an organization-managed external servlet container, integration with an existing WAR platform, or a specific deployment contract.

Do not attach an external WAR strategy to a Spring WebFlux application on Reactor Netty assuming it behaves like Spring MVC. Per Spring Boot guidance, **WebFlux traditional WAR deployment is not supported** in this manner.

## 17. Verifying the Deliverable, Not Just File Presence

A WAR delivery verification can include:

| Evidence | What to Confirm |
| --- | --- |
| Maven command | `mvn -B clean verify` from the exact commit/module |
| Maven exit code | Success without masking errors via skip flags |
| Test report | Fresh JUnit/Surefire XML, expected test count, no disallowed failures/errors |
| Artifact path | `target/war-delivery-lab-1.0.0.war` is the final post-repackage file |
| Archive integrity | Readable by `jar tf`/`ZipFile`, uncorrupted |
| Class layout | `WEB-INF/classes` contains controller/application |
| Static assets | `WEB-INF/classes/static/assets/site.css` and `pages/about.html` in right paths |
| Filtered resource | `meta/release.txt` contains exact version, no remaining placeholder |
| Internal resources | No embedded secrets; `WEB-INF` not treated as credential protection |
| Dependencies | `WEB-INF/lib`/`WEB-INF/lib-provided` match deployment mode |
| Boot manifest | `WarLauncher` and `Start-Class` correct when executable WAR is required |
| Test artifacts | No test classes/fixtures/Surefire reports inside WAR |
| Runtime smoke | API, static assets, and context path work in chosen environment |
| Security/provenance | SHA-256, dependency scan, release policy, and artifact storage |
| Rollback | Exact previous version/artifact and recovery plan ready |

**Goal:** verify the **contents**, **runnability**, and **source provenance** of the artifact, not just that Maven produced a file ending in `.war`.

### 17.1. Local Filename, Artifact Coordinates, and Classifier

For a project with GAV `demo:war-delivery-lab:1.0.0` and `packaging=war`, the main artifact is usually the WAR with an empty classifier. Changing `project.build.finalName` changes the filename in `target` but does not automatically alter the GAV in the Maven repository.

When also building an attached WAR with a classifier or configuring the Boot Plugin to attach a different artifact, know **which file is installed/deployed**. Do not upload an arbitrary `*.war` because names look similar, especially when an `original`/`plain` archive or multiple classifiers exist.

### 17.2. Reproducibility and Checksums

Both the Maven WAR Plugin and Spring Boot Maven Plugin have mechanisms supporting deterministic timestamps. Still, a WAR can differ byte-for-byte across builds due to dependency/plugin versions, dynamic outputs, manifests, file ordering, encoding, and runtime JDK.

On Linux/macOS:

```bash
sha256sum target/war-delivery-lab-1.0.0.war
```

Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 target\war-delivery-lab-1.0.0.war
```

These are commands to read actual checksums; the lesson does not list a fixed SHA-256 because artifact bytes depend on the build. If two clean builds from the same commit produce different hashes, do not jump to blaming the WAR Plugin; analyze all build inputs and packaging stages.

## 18. CI: What Should Be Collected When Building a WAR?

A conceptual CI flow:

```text
Checkout / resolve Maven Wrapper / JDK
          │
          ▼
mvn -B clean verify
          │
          ├── Surefire TEST-*.xml to publish test results
          │
          └── packaged and repackaged target/*.war
                    │
                    ▼
            jar tf / ZipFile inspection
                    │
                    ▼
            check manifest, assets, version, test leakage
                    │
                    ▼
            smoke deploy/run in suitable environment
                    │
                    ▼
            archive signed/checksummed artifact, promote if QA passes
```

Commands to verify the demo artifact:

```bash
mvn -B clean verify
jar tf target/war-delivery-lab-1.0.0.war
java tools/InspectWar.java target/war-delivery-lab-1.0.0.war
```

CI must archive Surefire XML **even when Maven fails**. If reports/artifacts are only uploaded on the success branch, critical diagnostic logs may be lost on failure. At the same time, do not publish a WAR to live environments if tests/inspection/smoke checks fail policy.

**Do not archive the entire `target` directory unconditionally**: it can contain intermediate outputs, sensitive test reports, pre-repackage WARs, or temporary files. Collect exact paths/extensions and control artifact access permissions.

### 18.1. If Java `InspectWar` Only Prints true/false, How Should CI Fail?

The demo program is optimized for learning visibility, printing results rather than failing every check with an exit code. In production CI, conditions can be converted to:

```java
if (zip.getEntry("WEB-INF/classes/demo/war/GreetingController.class") == null) {
    throw new IllegalStateException("Required controller missing");
}
```

This is an **enhancement snippet for inside `InspectWar`'s try block**, not a standalone Java class. Likewise, if a test fixture appears, throw a failure. When the program throws an uncaught exception, `java` returns a non-zero exit code, allowing CI to block invalid deliverables.

Checking the **actual HTTP response** should also enforce expected status/body explicitly, rather than running `curl` and ignoring the response.

## 19. Common Failure Scenarios and Diagnostics

| Symptom | Common Cause | Check / Resolution |
| --- | --- | --- |
| Missing `target/*.war` | `packaging` not `war`, build stopped before `package`, or different filename | Check POM, lifecycle log, `project.build.finalName` |
| WAR built but missing classes | Compiler did not run, wrong source root, or output excluded | Check `target/classes` and `WEB-INF/classes` in WAR |
| CSS in `target/classes` but HTTP 404 | Wrong URL/static handler/context path or wrong entry path | Compare `WEB-INF/classes/static/...` and HTTP mapping |
| `src/main/webapp/pages/about.html` missing from WAR | Wrong WAR source directory/includes/excludes | Check `warSourceDirectory`, `jar tf` |
| `meta/release.txt` missing | `webResources` wrong directory/targetPath/includes | Check POM WAR Plugin and WAR entries |
| Release file still shows `@project.version@` | Filtering disabled / different delimiter | Check `webResources` filtering, plugin version |
| PNG/font corrupted | Binary filtering, encoding, or frontend build step | Copy unfiltered, compare input/entry checksums |
| WAR reports missing `web.xml` | WAR plugin/Servlet API/legacy descriptor mismatch | Use `failOnMissingWebXml=false` when app truly needs no descriptor |
| Spring Boot WAR `java -jar` reports missing main | Boot repackage did not run or wrong manifest | Check Boot Plugin, parent/execution, `WarLauncher` |
| `WEB-INF/lib-provided` present but external container fails | Container/JDK/Servlet namespace incompatible | Check Tomcat, Boot, Jakarta Servlet, and dependency scope |
| `ClassNotFoundException javax.servlet.*` | Legacy Servlet library/container used with Boot 3.x Jakarta | Upgrade libraries/container per compatibility |
| `NoClassDefFoundError` for an app library | Wrong dependency scope, missing WAR lib, or collision | Inspect `WEB-INF/lib` and dependency tree |
| Tests pass but deploy fails | MockMvc did not test real container; context path/container config differs | Smoke test on Tomcat and check server logs |
| 404 on external deploy while standalone works | External context path is not root, servlet mapping differs | Check context/virtual host/reverse proxy |
| Test fixture appears in WAR | Copied `src/test` or test output into web root | Check `resources`/`testResources` and WAR excludes |
| Secrets leak into WAR | Filtering/packaging embedded runtime config | Rotate credentials, fix pipeline, and audit released artifacts |
| No WAR file after `mvn test` | `package` phase has not run | Run `mvn package`/`verify` |
| Direct `war:war` produces WAR missing resources | Skipped lifecycle `compile`/`process-resources` | Run `mvn clean package` |
| Spring Boot repackaging creates multiple files | Pre-repackage archive/attached classifier present | Identify the final artifact to install/deploy |
| WAR missing JARs when run outside Tomcat | Wrong scope/transitive resolution or skinny WAR config | Check WAR lib layout and dependency tree |
| Tomcat 9 fails to run Boot 3.x WAR | `javax` namespace incompatible with `jakarta` | Choose Tomcat matching Servlet/Jakarta version |
| File in `WEB-INF` still readable via unzip | It is an archive, not an encrypted vault | Do not store secrets in WAR |
| WAR deploys but server port is busy | Wrong port/container configuration | Check startup logs, port binding, and external server |
| Identical sources produce WARs with different checksums | Timestamps, resource filters, nested dependencies, or JDK differ | Pin build inputs, inspect `outputTimestamp` |
| JSP works locally but fails on another deployment | JSP compiler/servlet container/Jasper differ | Check JSP support and container version |
| CI picks up wrong `.war.original` | Intermediate pre-repackage archive selected | Check `WarLauncher` manifest and final artifact path |

### 19.1. Diagnostic Order When Application Returns 404

1. Record the **full URL** including scheme/host/port/context path.
2. Check whether the app deployed/started successfully in the container.
3. Identify whether the endpoint is a **Spring MVC controller**, **classpath static resource**, **web-root resource**, JSP, or Servlet mapping.
4. If a controller, confirm Spring component scan and path mapping.
5. If static CSS, verify WAR entry `WEB-INF/classes/static/assets/site.css` and URL `/assets/site.css` under the right context.
6. If webroot HTML, verify entry `pages/about.html` and container/DispatcherServlet configuration.
7. Check reverse proxy, auth filters, Spring Security, and error logs if any.
8. Retest with an HTTP client sending an explicit request, without relying on browser cache.

**A 404 error does not prove the WAR is missing the file**; the file may be right inside the archive while the URL is rewritten or the resource handler does not map to that location.

### 19.2. Distinguishing Build, Package, and Runtime Errors

- `mvn compile` fails: prioritize fixing Java source/JDK/dependencies.
- `mvn test` fails: inspect test reports and MockMvc/configuration errors.
- `war:war` fails: inspect `webResources` paths, permissions, filtering, `web.xml`/overlays.
- `spring-boot:repackage` fails: inspect Boot plugin/main class/layout and input artifact.
- `java -jar` fails: check `WarLauncher`, `Start-Class`, `provided` libs, port, configuration.
- External container deploy fails: check Jakarta Servlet compatibility, JDK, context, JNDI/config, classloader, and server logs.
- Deploy succeeds but asset is wrong: check request path, war layout, content filtering/cache, and browser network errors.

These boundaries help avoid tweaking the **Maven WAR Plugin** when the real bug lies in code, the container, or a reverse proxy.

## 20. Specific Pitfalls When Working with Spring Boot WARs

### 20.1. Where Should Static CSS Go?

With Boot MVC, the common and easily verifiable approach is:

```text
src/main/resources/static/assets/site.css
    -> WEB-INF/classes/static/assets/site.css
    -> HTTP /assets/site.css (with default mapping)
```

If you put CSS in `src/main/webapp/assets`, the WAR Plugin packages it in the web root, but how the Servlet container/DispatcherServlet serves it must be tested separately. Do not assume both resource roots share identical semantics.

### 20.2. JSP Is Not Like Static HTML

JSP files usually reside under `src/main/webapp` and require a JSP engine/container; embedded vs. external and executable JAR vs. WAR setups have specific constraints. Do not simply put `.jsp` into `src/main/resources/static` and expect Boot MVC to render JSP. For apps mainly using REST/static HTML, there is no need to include JSP in an example just to make a WAR look "standard".

### 20.3. `WEB-INF/lib-provided` Is Not a Regular WAR Lib

For a Boot executable WAR, `WEB-INF/lib-provided` supports the standalone launcher. Do not assume these JARs are used by an external container upon deploy. An external container has its own engine; copying `provided` Tomcat JARs into `WEB-INF/lib` can cause conflicts.

### 20.4. `Main-Class` of an Executable WAR Is the Boot Launcher

When Boot repackages a WAR, the manifest typically has:

```text
Main-Class: org.springframework.boot.loader.launch.WarLauncher
Start-Class: demo.war.WarLabApplication
```

Do not configure the WAR Plugin like a regular JAR with `Main-Class=demo.war.WarLabApplication` and expect it to handle nested JARs automatically. With a Boot executable WAR, the repackage plugin manages the loader/manifest.

### 20.5. Do Not Hardcode Environments into the WAR

`application.properties` inside the WAR should hold public defaults. Environment-specific values or secrets should be injected from outside the artifact following organizational security standards. A WAR with `build.version=1.0.0` is stable metadata; a WAR containing a production database password is a risk.

### 20.6. Running Tests Then Packaging Is Not Sufficient for Deployment QA

MockMvc verifies Spring MVC handlers, yet **does not** replace an external servlet container test. Therefore, after Maven build and `InspectWar` pass, staging environments must run a real deployment to verify context path, listeners, filters, classpath conflicts, static resource behavior, startup timeout, and external configuration.

## 21. WAR Delivery Checklist

Before marking a WAR ready:

- [ ] `<packaging>war</packaging>` matches goal; plugin versions are pinned?
- [ ] Maven WAR Plugin configured properly for web root, `webResources`, and packaging filters?
- [ ] If `web.xml` is omitted, `ServletInitializer`/annotations verified?
- [ ] Java classes under `WEB-INF/classes` and runtime libraries properly in `WEB-INF/lib`?
- [ ] For Boot executable WAR, `WarLauncher`/`Start-Class` and `WEB-INF/lib-provided` verified?
- [ ] External container/JDK/Servlet namespace compatible with Boot version?
- [ ] Static assets and web-root HTML at exact paths inside WAR?
- [ ] Filtered release metadata has placeholder substituted; binary files remain byte-intact?
- [ ] Fixtures/test classes/reports excluded from main WAR?
- [ ] No credentials, tokens, or sensitive environment config inside the archive?
- [ ] `mvn -B clean verify` actually ran tests; Surefire XML confirms test counts?
- [ ] `jar tf` and `InspectWar` verified the final WAR, not just staging directory?
- [ ] Standalone smoke test via `java -jar` passed when executable WAR is required?
- [ ] External container smoke test checked context path, endpoints, and static assets?
- [ ] Final artifact identified accurately by GAV, without uploading original/attached by mistake?
- [ ] Checksum/provenance, rollback plan, and artifact retention process in place?
- [ ] CI collects test logs even when build fails, without mixing reports across runs?

**Conclusion:** The Maven WAR Plugin packages Java web applications with a layout consisting of **web root, `WEB-INF/classes`, and `WEB-INF/lib`**. The Spring Boot Maven Plugin can further repackage it into an **executable WAR** with `WarLauncher` and `WEB-INF/lib-provided`. Deliverable quality depends on **properly placed resources, safe filtering configuration, dependency/container compatibility, actually executed tests, and inspecting the final WAR file**. A WAR may open cleanly with `jar tf` yet fail on Tomcat; a passing MockMvc build does not prove deployment either. Therefore, combine **archive inspection + test reports + runtime smoke tests**.

### Official Reference Documentation

- [Apache Maven WAR Plugin 3.4.0 — war:war](https://maven.apache.org/plugins-archives/maven-war-plugin-3.4.0/war-mojo.html)
- [Apache Maven WAR Plugin — Adding and Filtering External Web Resources](https://maven.apache.org/plugins/maven-war-plugin/examples/adding-filtering-webresources.html)
- [Apache Maven WAR Plugin — Including and Excluding Files](https://maven.apache.org/plugins/maven-war-plugin/examples/including-excluding-files-from-war.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Spring Boot — Traditional Deployment](https://docs.spring.io/spring-boot/how-to/deployment/traditional-deployment.html)
- [Spring Boot Maven Plugin — Packaging Executable Archives](https://docs.spring.io/spring-boot/3.3/maven-plugin/packaging.html)
- [Spring Boot — Executable WAR Layout and Nested JARs](https://docs.spring.io/spring-boot/3.4/specification/executable-jar/nested-jars.html)
- [Spring Boot — Launching Executable Archives](https://docs.spring.io/spring-boot/specification/executable-jar/launching.html)
- [Spring Boot — Servlet Web Applications / Static Content](https://docs.spring.io/spring-boot/3.3/reference/web/servlet.html)
