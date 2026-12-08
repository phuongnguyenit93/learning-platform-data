# Packaging a WAR with `WEB-INF/classes`, `WEB-INF/lib`, and `web.xml` When Needed in Apache Ant

Java web applications are commonly distributed as WAR (Web Application Archive) files. A WAR is a standardized archive structure for servlet containers such as Tomcat to deploy an application. Apache Ant provides the `war` task to package static files, compiled classes, runtime libraries, and deployment descriptors into the proper locations.

Three key locations inside a WAR are:

- `WEB-INF/classes/`: Java classes of the application and resources on the classpath.
- `WEB-INF/lib/`: JAR libraries required by the application at runtime and not provided by the container.
- `WEB-INF/web.xml`: the deployment descriptor if required by the application or deployment environment.

The `war` task is responsible for creating the archive and mapping input groups into the WAR layout. It does not compile Java sources, automatically distinguish container-provided dependencies, or verify whether the application runs properly on a container. Compilation, resource copying, and library selection must be organized explicitly in the buildfile.

## 1. Standard Structure of a WAR

A typical WAR has the following structure:

```text
inventory-web.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/web/InventoryServlet.class
    │   └── config/app.properties
    └── lib/
        ├── commons-lang3-3.14.0.jar
        └── jackson-databind-2.17.1.jar
```

| Path in WAR | Contents |
|---|---|
| `/` | HTML pages, CSS, JavaScript, images, and public web contents |
| `/WEB-INF/web.xml` | Web application deployment descriptor, if present |
| `/WEB-INF/classes/` | Compiled classes and resources on the classpath |
| `/WEB-INF/lib/` | Runtime JAR dependencies of the application |
| `/META-INF/` | Archive metadata, such as the manifest or other metadata when needed |

Contents under `WEB-INF` are not served directly by the servlet container as public web resources. The container uses `WEB-INF/classes` and `WEB-INF/lib` to set up the application's classloader. Files like `index.html` and `assets/app.css` sit outside `WEB-INF` and can be accessed via URLs according to application configuration.

## 2. Preparing Source and Build Directories

Separate Java sources, resources, web contents, and libraries by purpose. Example:

```text
project/
├── build.xml
├── src/
│   └── main/
│       ├── java/
│       │   └── com/example/web/InventoryServlet.java
│       ├── resources/
│       │   └── config/app.properties
│       └── webapp/
│           ├── index.html
│           ├── assets/app.css
│           └── WEB-INF/
│               └── web.xml
├── lib/
│   ├── runtime/              # JARs needed by the application at runtime
│   └── provided/             # APIs provided by the container at runtime
│       └── servlet-api.jar
└── build/
    ├── classes/
    └── dist/
```

The `src/` and `lib/` directories are project-managed inputs. `build/` holds auto-generated outputs and can be deleted and recreated.

Assign paths to properties at the top of the buildfile:

```xml
<property name="src.java.dir" location="src/main/java"/>
<property name="src.resources.dir" location="src/main/resources"/>
<property name="webapp.dir" location="src/main/webapp"/>

<property name="build.dir" location="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
<property name="dist.dir" location="${build.dir}/dist"/>
<property name="war.file" location="${dist.dir}/inventory-web.war"/>

<property name="runtime.lib.dir" location="lib/runtime"/>
<property name="servlet.api.jar" location="lib/provided/servlet-api.jar"/>
```

Properties allow compilation and packaging to share the same paths. When changing artifact names or directory layouts, you only need to update configuration in one place.

## 3. Compiling Java into `WEB-INF/classes`

Ant's `javac` task writes `.class` files into `destdir`. Typically, you compile into a separate build directory, and the `war` task places that directory's contents into `WEB-INF/classes`.

```xml
<path id="compile.classpath">
    <pathelement location="${servlet.api.jar}"/>
    <fileset dir="${runtime.lib.dir}" includes="**/*.jar"/>
</path>

<target name="init">
    <mkdir dir="${classes.dir}"/>
    <mkdir dir="${dist.dir}"/>
</target>

<target name="compile" depends="init">
    <javac srcdir="${src.java.dir}"
           destdir="${classes.dir}"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="compile.classpath"/>
    </javac>
</target>
```

During packaging, the nested `<classes>` element takes contents from `${classes.dir}` and places them under `WEB-INF/classes/`. For example, `com.example.web.InventoryServlet` stored at `build/classes/com/example/web/InventoryServlet.class` appears in the WAR at `WEB-INF/classes/com/example/web/InventoryServlet.class`.

`javac` processes only Java sources. `.properties`, XML, or JSON files in `src/main/resources` must be copied into the same classes directory so the application can read them via the classpath:

```xml
<target name="copy-resources" depends="init">
    <copy todir="${classes.dir}">
        <fileset dir="${src.resources.dir}"/>
    </copy>
</target>
```

For example, `src/main/resources/config/app.properties` is placed at `WEB-INF/classes/config/app.properties`. Using `ClassLoader.getResource("config/app.properties")`, the application can locate this file.

## 4. Putting Libraries into `WEB-INF/lib`

The nested `<lib>` element of the `war` task places JARs into `WEB-INF/lib`. The source directory should contain only dependencies required when the application runs:

```xml
<war destfile="${war.file}">
    <lib dir="${runtime.lib.dir}" includes="**/*.jar"/>
</war>
```

For example, `lib/runtime/commons-lang3-3.14.0.jar` is placed at `WEB-INF/lib/commons-lang3-3.14.0.jar`.

### Distinguishing Runtime and Provided Dependencies

Not every JAR on the compile classpath should be packaged into the WAR. A servlet container supplies foundational web-environment APIs. For applications using the Servlet API, the `servlet-api` JAR is usually needed to compile sources but should not be placed in `WEB-INF/lib`, because the container already supplies the corresponding implementation/API.

| Dependency Type | Compile Classpath | `WEB-INF/lib` |
|---|---:|---:|
| Libraries needed by the application at runtime, e.g., JSON library | Yes | Yes |
| Container-provided Servlet API | Yes | No |
| Test-only libraries | Test compile/runtime only | No |
| Build tools such as Ant task JARs | Not needed for application | No |

Therefore, keep container-provided libraries in a separate directory such as `lib/provided` and include only `lib/runtime` in nested `<lib>`. Using a single directory for all JARs and packaging everything can place `servlet-api.jar` or unnecessary libraries inside the WAR, causing classloader conflicts.

For Java EE/Jakarta EE applications, there are also other container-provided APIs such as JSP, JPA, WebSocket, or CDI depending on the platform. Identify which dependencies belong to the deployment environment and avoid repackaging APIs already supplied by the container.

## 5. Creating `web.xml` When Needed

`web.xml` is the deployment descriptor placed at `WEB-INF/web.xml`. It can declare servlets, servlet mappings, filters, listeners, session configurations, welcome files, security constraints, and other deployment metadata.

Example `src/main/webapp/WEB-INF/web.xml` for a Servlet 4.0 application:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="http://xmlns.jcp.org/xml/ns/javaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://xmlns.jcp.org/xml/ns/javaee
                             http://xmlns.jcp.org/xml/ns/javaee/web-app_4_0.xsd"
         version="4.0">

    <display-name>Inventory Web</display-name>

    <servlet>
        <servlet-name>inventory</servlet-name>
        <servlet-class>com.example.web.InventoryServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>inventory</servlet-name>
        <url-pattern>/inventory</url-pattern>
    </servlet-mapping>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

</web-app>
```

The declaration above maps the URL `/inventory` to the servlet `com.example.web.InventoryServlet`. `display-name` is the descriptive application name; `welcome-file-list` specifies the default page when accessing the context root.

To include the descriptor file in the WAR, use the `webxml` attribute of the `war` task:

```xml
<war destfile="${war.file}"
     webxml="${webapp.dir}/WEB-INF/web.xml">
    <!-- Other source elements -->
</war>
```

Ant places the specified file at `WEB-INF/web.xml` inside the archive. Once you use the `webxml` attribute, avoid copying the same file again via a FileSet or nested `<webinf>` to prevent duplicate entries.

### When Can `web.xml` Be Omitted?

With Servlet 3.0 and later, applications can declare servlets, filters, and listeners via annotations or other configuration mechanisms without needing a deployment descriptor. Many modern frameworks also register components automatically at startup. In such cases, the `war` task can omit the `webxml` attribute and package the remaining components.

`web.xml` remains useful when centralized configuration, security declarations, welcome files, error pages, session timeouts, or deployment ordering/metadata control are needed. Whether the descriptor can be omitted depends on the Servlet/Jakarta Servlet version and the target container. If the application or deployment process requires a descriptor, provide the file explicitly.

**API Compatibility Note:** Servlet 4.0 uses the `javax.servlet` namespace and package (e.g., Tomcat 9). Jakarta Servlet 5.0 and later use the Jakarta namespace and `jakarta.servlet` package (e.g., Tomcat 10+). Do not compile an application against `javax.servlet-api` and deploy it on a container supporting only `jakarta.servlet`, or vice versa. Match descriptor version, API JAR, and container to the same platform.

## 6. Putting Static Web Content and `WEB-INF` Config into the WAR

Static web files such as `index.html`, CSS, JavaScript, and images normally reside directly at the root of the WAR. You can use a FileSet at the `war` task level:

```xml
<war destfile="${war.file}"
     webxml="${webapp.dir}/WEB-INF/web.xml">
    <fileset dir="${webapp.dir}" excludes="WEB-INF/**"/>
</war>
```

The `WEB-INF/**` pattern excludes everything under `WEB-INF` from the root FileSet. As a result, static files go to their right places, while components inside `WEB-INF` are added via specialized elements.

Nested `<webinf>` places additional configuration files into the `WEB-INF` directory. Example:

```xml
<webinf dir="${webapp.dir}/WEB-INF"
        excludes="web.xml,classes/**,lib/**"/>
```

Files such as `jboss-web.xml`, `beans.xml`, tag library descriptors, or container configurations can be included via `webinf` when needed by the application. Since `web.xml` is handled by the `webxml` attribute, and `classes` and `lib` come from separate build/runtime directories, exclude them from the `webinf` source to avoid duplicate entries.

Do not copy the entire `src/main/webapp/WEB-INF` directory into the WAR while simultaneously using `classes`, `lib`, and `webxml` for those same contents. Clearly decide which groups are supplied by `war` task elements and which come from webapp sources.

## 7. Role of Nested Elements in the `war` Task

The `war` task extends archive packaging capabilities and provides nested elements matching the web application structure:

| Nested element | Location in WAR | Contents |
|---|---|---|
| `fileset` | WAR root by relative path | HTML, CSS, JS, images, or static web files |
| `classes` | `WEB-INF/classes/` | Application classes and resources |
| `lib` | `WEB-INF/lib/` | Runtime JARs |
| `webinf` | `WEB-INF/` | Additional web application configuration files |
| `metainf` | `META-INF/` | Archive metadata |
| `manifest` | `META-INF/MANIFEST.MF` | Archive manifest |

You can visualize how the `war` task maps sources into the structure:

```mermaid
flowchart TD
    A["Ant war task"] --> B["fileset"]
    A --> C["classes"]
    A --> D["lib"]
    A --> E["webinf / webxml"]
    A --> F["metainf / manifest"]
    B --> G["WAR Root: HTML, CSS, JS"]
    C --> H["WEB-INF/classes"]
    D --> I["WEB-INF/lib"]
    E --> J["WEB-INF"]
    F --> K["META-INF"]
```

Nested elements avoid manually building the WAR directory tree. Using regular FileSets to copy classes or JARs would require ensuring destination paths yourself; `classes` and `lib` express packaging intent directly.

## 8. Complete Buildfile Example

Suppose the application uses Servlet 4.0 and deploys on a compatible container such as Tomcat 9. `lib/provided/servlet-api.jar` contains the Servlet API used at compile time; `lib/runtime` holds the JARs to package into the WAR.

Buildfile `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory-web" default="war" basedir=".">

    <property name="src.java.dir" location="src/main/java"/>
    <property name="src.resources.dir" location="src/main/resources"/>
    <property name="webapp.dir" location="src/main/webapp"/>

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
    <property name="war.file" location="${dist.dir}/inventory-web.war"/>

    <property name="runtime.lib.dir" location="lib/runtime"/>
    <property name="servlet.api.jar" location="lib/provided/servlet-api.jar"/>

    <path id="compile.classpath">
        <pathelement location="${servlet.api.jar}"/>
        <fileset dir="${runtime.lib.dir}" includes="**/*.jar"/>
    </path>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.java.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

    <target name="copy-resources" depends="init">
        <copy todir="${classes.dir}">
            <fileset dir="${src.resources.dir}"/>
        </copy>
    </target>

    <target name="war" depends="compile,copy-resources">
        <war destfile="${war.file}"
             webxml="${webapp.dir}/WEB-INF/web.xml">

            <!-- Public web content at WAR root. -->
            <fileset dir="${webapp.dir}"
                     excludes="WEB-INF/**"/>

            <!-- Classes and resources placed under WEB-INF/classes. -->
            <classes dir="${classes.dir}"/>

            <!-- Package only runtime dependencies. -->
            <lib dir="${runtime.lib.dir}"
                 includes="**/*.jar"/>

            <!-- Other WEB-INF configs besides web.xml/classes/lib. -->
            <webinf dir="${webapp.dir}/WEB-INF"
                    excludes="web.xml,classes/**,lib/**"/>

        </war>
    </target>

</project>
```

When running `ant war`, Ant:

1. Creates the `build` and `dist` directories.
2. Compiles Java sources into `build/classes` with the Servlet API and runtime dependencies on the compile classpath.
3. Copies resources into `build/classes`.
4. Builds the WAR with static web contents at the root.
5. Places classes and resources into `WEB-INF/classes`.
6. Places JARs from `lib/runtime` into `WEB-INF/lib`.
7. Places the specified descriptor at `WEB-INF/web.xml` and copies additional `WEB-INF` files.

`servlet-api.jar` is used only during compilation. Because nested `<lib>` includes only `${runtime.lib.dir}`, container-provided APIs are not packaged into the WAR.

## 9. Packaging a WAR Without `web.xml`

If the application uses Servlet 3.0+ annotations or auto-configuring frameworks and does not require a deployment descriptor, omit the `webxml` attribute:

```xml
<war destfile="${war.file}">
    <fileset dir="${webapp.dir}" excludes="WEB-INF/**"/>
    <classes dir="${classes.dir}"/>
    <lib dir="${runtime.lib.dir}" includes="**/*.jar"/>
    <webinf dir="${webapp.dir}/WEB-INF"
            excludes="web.xml,classes/**,lib/**"/>
</war>
```

In this case, the archive has no `WEB-INF/web.xml`. The container relies on annotations, frameworks, or other metadata supported by its web platform version. If the application needs `web.xml` to declare mappings, security constraints, or custom configurations, do not use this configuration.

Do not create an empty `web.xml` just to make the WAR look complete. The descriptor should reflect actual deployment configuration. Conversely, if project standards or the container require a descriptor file, pass its path via the `webxml` attribute and ensure the file exists.

## 10. Inspecting WAR Contents

A WAR is a ZIP archive. You can inspect its contents using the JDK command:

```bash
jar tf build/dist/inventory-web.war
```

The output should contain paths such as:

```text
index.html
assets/app.css
WEB-INF/web.xml
WEB-INF/classes/com/example/web/InventoryServlet.class
WEB-INF/classes/config/app.properties
WEB-INF/lib/commons-lang3-3.14.0.jar
```

Verify the following points:

- Static files appear at the WAR root at expected paths.
- Classes reside in `WEB-INF/classes` with the proper package hierarchy.
- Production resources reside in `WEB-INF/classes` and are discoverable via classloader.
- Runtime dependencies appear in `WEB-INF/lib`.
- Servlet API and container-provided libraries do not appear in `WEB-INF/lib`.
- `web.xml` is present when configured; absent when the application does not require a descriptor.
- No duplicate classes/JARs exist at the WAR root or duplicate entries from adding the same source across multiple nested elements.

Inspecting the archive only verifies packaged structure and components. It does not replace deploying the WAR onto the target servlet container to verify startup, mappings, dependencies, and HTTP behavior.

## 11. Deployment and Container Compatibility

A WAR is deployed into a servlet container. The container unpacks or reads the archive, sets up a classloader, loads JARs in `WEB-INF/lib`, loads classes in `WEB-INF/classes`, and initializes the web application based on metadata and annotations.

For example, deploying `inventory-web.war` to Tomcat with default context settings typically exposes the application at a context path matching the WAR filename, such as `/inventory-web`. A servlet mapping `/inventory` in `web.xml` creates the endpoint `/inventory-web/inventory`.

When selecting a container, align three factors:

1. **Servlet/Jakarta Servlet API:** the version required by compilation and runtime.
2. **Java namespace:** `javax.servlet.*` for legacy Java EE/Servlet platforms, `jakarta.servlet.*` for newer Jakarta EE/Jakarta Servlet.
3. **Descriptor:** namespace and `version` in `web.xml` must match the target container.

Tomcat 9 belongs to the Servlet 4.0 line using `javax.servlet`; Tomcat 10 and above switched to `jakarta.servlet`. Changing only the namespace in `web.xml` is not enough to migrate an application: source imports, API dependencies, and libraries/frameworks must also be compatible.

## 12. Common Errors and Fixes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| WAR has no application classes | Compilation not run or missing nested `<classes>` | Check compile target and `classes dir` |
| WAR has classes but servlet fails to initialize | Missing runtime dependency or incompatible API/container | Check `WEB-INF/lib`, servlet namespace, and container version |
| Resource not found at runtime | Resources not copied into classes output | Copy `src/main/resources` into `${classes.dir}` before packaging |
| JAR dependencies missing from WAR | Nested `<lib>` points to wrong directory or non-matching include pattern | Check `runtime.lib.dir` and `**/*.jar` pattern |
| WAR contains `servlet-api.jar` | Packaged compile/provided libraries as well | Separate `lib/provided` and package only runtime dependencies |
| Two `WEB-INF/web.xml` files or duplicate entries | Used `webxml` while also copying descriptor via FileSet/`webinf` | Exclude `WEB-INF/**` from root fileset and `web.xml` from `webinf` |
| Static page returns 404 | File placed in wrong path or excluded from WAR | Check root fileset and `jar tf` |
| Container reports invalid descriptor | Namespace/version in `web.xml` is incompatible | Use schema/version matching the Servlet/Jakarta Servlet container |
| Application throws `ClassNotFoundException` | Missing runtime JAR or transitive dependency | Add required dependencies to `lib/runtime` |
| `NoSuchMethodError` or `LinkageError` | WAR contains multiple library versions or API conflicting with container | Remove duplicate JARs, inspect dependency tree, and check container-provided libraries |
| Old WAR retains deleted classes | Incremental build left files in classes directory | Run `clean` before release packaging or clean output intentionally |

## 13. Buildfile Organization Rules

- Use `war` for packaging, `javac` for compilation, and `copy` to place resources into output.
- Place application classes and resources in one output directory and map it with `<classes>`.
- Pass runtime dependencies to `<lib>` so they land in `WEB-INF/lib`.
- Keep the Servlet API and container-provided APIs on the compile classpath but outside the WAR.
- Use `webxml` when the application requires `WEB-INF/web.xml`; if not needed, omit this attribute as supported by the target platform.
- Exclude `WEB-INF/**` from the root FileSet when using `webxml`, `classes`, `lib`, and `webinf` separately.
- Use `<webinf>` for extra configs while avoiding re-copying `web.xml`, `classes`, or `lib` handled separately.
- Align Servlet/Jakarta Servlet API version, source namespace, and deployment container.
- Inspect the archive with `jar tf` and test deployment on the target container.
- Keep the WAR output directory separate from class and test outputs so wrong files are not packaged.

## 14. Self-Check Exercises

**Exercise 1.** The class `com.example.web.InventoryServlet.class` is compiled into `build/classes`. Which nested element places the class at the proper location inside the WAR?

**Answer:**

```xml
<classes dir="build/classes"/>
```

The `war` task will place the class under `WEB-INF/classes/com/example/web/InventoryServlet.class`.

**Exercise 2.** The dependency `commons-lang3.jar` is needed by the application at runtime. Where should it reside inside the WAR?

**Answer:** In `WEB-INF/lib/commons-lang3.jar`, added via nested `<lib>`.

**Exercise 3.** Why is `servlet-api.jar` typically excluded from `WEB-INF/lib`?

**Answer:** The servlet container supplies the Servlet API. The WAR only needs that API on the compile classpath; packaging it again can cause classloader or version conflicts.

**Exercise 4.** Once `webxml="${webapp.dir}/WEB-INF/web.xml"` is used, what must you watch out for if also using `<webinf>`?

**Answer:** Exclude `web.xml` from nested `<webinf>` and exclude `WEB-INF/**` from the root FileSet so the same descriptor is not placed into the archive multiple times.

**Exercise 5.** Can a Servlet 4.0 application using `javax.servlet` be deployed directly on Tomcat 10?

**Answer:** Compatibility cannot be assumed. Tomcat 10 uses Jakarta Servlet with the `jakarta.servlet` package; the application must migrate sources, dependencies, and frameworks to the Jakarta namespace or run on a container supporting `javax.servlet` such as Tomcat 9.

**Exercise 6.** Can a Servlet 3.0+ application using annotations and requiring no descriptor package a WAR without `web.xml`?

**Answer:** Yes, if the container and application support annotation configuration and no deployment requirement mandates a descriptor. In that case, omit the `webxml` attribute from the `war` task.

## Conclusion

Apache Ant's `war` task maps each input group into the Web Application Archive layout: `classes` populates `WEB-INF/classes`, `lib` populates `WEB-INF/lib`, `webxml` places the deployment descriptor at `WEB-INF/web.xml`, and FileSet and `webinf` supply web content and extra configuration. By separating runtime dependencies from container-provided APIs, copying resources into class output, and choosing `web.xml` based on platform requirements, the resulting WAR is cleanly structured for deployment with minimal library conflicts.