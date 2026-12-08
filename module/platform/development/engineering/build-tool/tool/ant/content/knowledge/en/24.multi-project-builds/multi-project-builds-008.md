# Separating Shared Configuration from Project-Specific Configuration in Apache Ant

When an organization has multiple Java applications, projects often share compilation, testing, packaging, and code-checking workflows. However, each project still has its own values such as source directories, artifact names, libraries, Java versions, or output directories. Copying the entire `build.xml` for every project makes builds drift apart easily: one project gets updated compilation rules while another remains on an old configuration.

Apache Ant allows separating shared parts from project-specific parts through properties, `.properties` configuration files, shared targets, and the `import`/`include` mechanisms. A clean structure lets multiple projects follow a unified workflow while retaining control over their own specific values.

`include` has been available since Apache Ant 1.8.0. If a project uses an older version of Ant, verify compatibility or use `import`/child buildfiles suited to the version in use.

In this lesson, we organize configuration into four layers:

1. **Shared build rules:** reusable targets and tasks.
2. **Shared defaults:** encoding, debug settings, directory conventions, and default options.
3. **Project-specific configuration:** source directories, libraries, artifact names, and build outputs.
4. **Runtime environment configuration:** deployment URLs, endpoints, credentials, and environment-varying values.

## 1. Identifying Shared vs. Project-Specific Parts

Suppose an organization has two projects, `catalog` and `billing`. Both need to compile Java, copy resources, and build a JAR, yet they have different source layouts and product names.

| Attribute | Shared | Project-specific |
|---|---|---|
| Source encoding | UTF-8 by team convention | Can be overridden for legacy sources |
| Debug compilation | Enabled by default in development | Can be disabled for release |
| `init`, `compile`, `package`, `clean` targets | Shared logic | Shared logic, receiving values via properties |
| Source directory | Default convention | `apps/catalog/src/main/java`, `apps/billing/src/main/java` |
| Output directory | Same organizational convention | `build/catalog`, `build/billing` |
| Artifact name | Naming convention | `catalog.jar`, `billing.jar` |
| Dependencies | Same way of declaring paths | Each project has its own set of JARs |
| Deployment endpoint | Mechanism can be shared | URL per environment/project |

The key principle is keeping **logic** in the shared layer and passing **configuration data** into that logic. A shared compile target should not know whether the specific project is `catalog` or `billing`; it only needs `project.src.dir`, `project.classes.dir`, and `project.compile.classpath`.

## 2. Organizing Configuration Directories

A simple layout can look like:

```text
workspace/
├── build.xml
├── build/
│   └── common-targets.xml
├── config/
│   ├── common.properties
│   ├── catalog.properties
│   └── billing.properties
├── apps/
│   ├── catalog/
│   │   ├── src/main/java/
│   │   └── lib/
│   └── billing/
│       ├── src/main/java/
│       └── lib/
└── build-output/
    ├── catalog/
    └── billing/
```

Role of each component:

- `build.xml`: entry point of the workspace, selects the project and loads configuration.
- `build/common-targets.xml`: defines shared targets.
- `config/common.properties`: default values applied across all projects.
- `config/catalog.properties`, `config/billing.properties`: values specific to each project.
- `apps/<project>/`: project-specific sources and libraries.
- `build-output/<project>/`: outputs isolated per project to prevent overwriting each other.

You do not have to follow this exact layout. In a large monorepo, shared buildfiles can sit in `build-logic/`, configuration in `config/`, or inside each module's subdirectory. What matters is that paths are computed consistently and project outputs do not collide.

## 3. Using Property Files to Separate Configuration

Ant provides the `<property>` task to read `.properties` files. For example, `config/common.properties`:

```properties
# Shared defaults
build.encoding=UTF-8
build.debug=true
build.optimize=false
project.src.dir=src/main/java
project.lib.dir=lib
project.artifact.name=application.jar
```

The `config/catalog.properties` file lists only values that differ from defaults:

```properties
project.src.dir=apps/catalog/src/main/java
project.lib.dir=apps/catalog/lib
project.build.dir=build-output/catalog
project.artifact.name=catalog-service.jar
```

The `config/billing.properties` file can be:

```properties
project.src.dir=apps/billing/src/main/java
project.lib.dir=apps/billing/lib
project.build.dir=build-output/billing
project.artifact.name=billing-service.jar
build.debug=false
```

As a result, `catalog.properties` only needs to declare values that differ from defaults; missing values fall back to `common.properties` or defaults in the buildfile.

## 4. Understanding Ant Property Immutability Rules

Regular Ant properties follow a **set-once** rule. Once a property name has a value, a subsequent declaration with the same name normally does not change that value. This dictates the order in which configuration is loaded.

The following example does not allow `catalog.properties` to override `project.src.dir` already loaded from `common.properties`:

```xml
<property file="config/common.properties"/>
<property file="config/catalog.properties"/>
```

If both files declare `project.src.dir`, the value in `common.properties` is kept because it was loaded first.

To let project-specific values take precedence over shared defaults, load the specific file first and the default file second:

```xml
<property name="project.key" value="catalog"/>
<property name="config.dir" location="config"/>

<property file="${config.dir}/${project.key}.properties"/>
<property file="${config.dir}/common.properties"/>
```

Because properties are set once, values already present in the project-specific file are preserved; the shared file only fills in missing properties. The precedence order is then:

1. Properties passed from the command line `-Dname=value`.
2. Properties in the project-specific file, if loaded first.
3. Properties in the shared default file, if the name does not yet have a value.
4. Fallback values declared afterward via `<property name="..." value="..."/>`.

User properties passed from the command line have high precedence because Ant sets them before executing the buildfile and prevents properties in files from overwriting them.

### A Note on References Between Property Files

Because the project-specific file is loaded before the shared file, do not make a value in the specific file depend on a property declared only later in the shared file. For example, avoid writing in `catalog.properties`:

```properties
project.classes.dir=${project.build.dir}/classes
```

if `project.build.dir` is only defined in `common.properties` loaded afterward. Instead, declare raw input values in property files and derive computed values in the buildfile after both files have been loaded:

```xml
<property name="project.classes.dir"
          location="${project.build.dir}/classes"/>
```

This also makes it clear which values are supplied by project configuration and which paths are derived from configuration.

## 5. Selecting a Project via a Command-Line Property

You can use a single shared buildfile for multiple projects and select a project using `-Dproject.key=...`:

```bash
ant -Dproject.key=catalog build
ant -Dproject.key=billing build
```

In the buildfile, declare a default value for `project.key`, then load the corresponding file:

```xml
<project name="multi-project" default="build" basedir=".">
    <property name="project.key" value="catalog"/>
    <property name="config.dir" location="${basedir}/config"/>

    <property file="${config.dir}/${project.key}.properties"/>
    <property file="${config.dir}/common.properties"/>

    <!-- Derived properties are declared after loading the files. -->
</project>
```

When a user runs `ant -Dproject.key=billing build`, the command-line value already exists before the buildfile is evaluated. The line `<property name="project.key" value="catalog"/>` does not alter it, so Ant loads `billing.properties`.

Do not attempt to mutate a property inside a target to pick a configuration file within the same run. Regular properties cannot change once set. If you want to build two projects in a single command, invoke each sub-build with its own property or use `subant` to orchestrate independent projects.

## 6. Completing the Main Buildfile

The following `build.xml` example selects a project, loads specific configuration before shared configuration, constructs derived paths, and includes shared targets:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="multi-project" default="build" basedir=".">

    <!-- Can be overridden with -Dproject.key=billing. -->
    <property name="project.key" value="catalog"/>
    <property name="config.dir" location="${basedir}/config"/>

    <!-- Specific first, shared defaults second. -->
    <property file="${config.dir}/${project.key}.properties"/>
    <property file="${config.dir}/common.properties"/>

    <!-- Fallbacks if neither file declares the property. -->
    <property name="project.src.dir"
              location="${basedir}/apps/${project.key}/src/main/java"/>
    <property name="project.lib.dir"
              location="${basedir}/apps/${project.key}/lib"/>
    <property name="project.build.dir"
              location="${basedir}/build-output/${project.key}"/>
    <property name="project.artifact.name"
              value="${project.key}.jar"/>
    <property name="build.encoding" value="UTF-8"/>
    <property name="build.debug" value="true"/>

    <!-- Directories derived from the project's build directory. -->
    <property name="project.classes.dir"
              location="${project.build.dir}/classes"/>
    <property name="project.dist.dir"
              location="${project.build.dir}/dist"/>

    <path id="project.compile.classpath">
        <fileset dir="${project.lib.dir}" includes="**/*.jar"/>
    </path>

    <include file="${basedir}/build/common-targets.xml" as="shared"/>

    <target name="build" depends="shared.package"
            description="Build the currently selected project"/>

    <target name="clean" depends="shared.clean"
            description="Delete output of the currently selected project"/>

</project>
```

This buildfile contains only input configuration and orchestration targets. Actual build operations are defined in `common-targets.xml`.

## 7. Writing Shared Targets in a Separate File

The `build/common-targets.xml` file contains only build logic and references properties supplied by the calling buildfile:

```xml
<project name="shared-build">

    <target name="init">
        <mkdir dir="${project.classes.dir}"/>
        <mkdir dir="${project.dist.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${project.src.dir}"
               destdir="${project.classes.dir}"
               encoding="${build.encoding}"
               debug="${build.debug}"
               includeantruntime="false">
            <classpath refid="project.compile.classpath"/>
        </javac>
    </target>

    <target name="package" depends="compile">
        <jar destfile="${project.dist.dir}/${project.artifact.name}"
             basedir="${project.classes.dir}"/>
    </target>

    <target name="clean">
        <delete dir="${project.build.dir}"/>
    </target>

</project>
```

Because the file is loaded using `<include ... as="shared"/>`, its targets are exposed as `shared.init`, `shared.compile`, `shared.package`, and `shared.clean`. Internal dependencies within the file are also prefixed: `shared.compile` depends on `shared.init`, and `shared.package` depends on `shared.compile`.

Shared targets contain no hardcoded paths like `build/catalog` or `apps/billing`. They use only `project.*` properties, so the same logic can run for multiple projects.

## 8. Running Two Projects with the Same Buildfile

With the structure above, you can build each project in separate Ant invocations:

```bash
ant -Dproject.key=catalog build
ant -Dproject.key=billing build
```

Output directories remain separate:

```text
build-output/
├── catalog/
│   ├── classes/
│   └── dist/catalog-service.jar
└── billing/
    ├── classes/
    └── dist/billing-service.jar
```

Separating output directories is essential. If both projects wrote to `build/classes` or both created `build/application.jar`, the second build could overwrite or mix files from the first project.

When you want to run both, invoke Ant twice from an external script or create an orchestration target using `<ant>` so each project runs in a child project with its own properties.

### Orchestrating Multiple Subprojects with `<ant>`

When you need to build multiple projects within a single invocation, separate the single-project configuration buildfile (for example, saving the content in Section 6 as `build-project.xml`) from an orchestrating buildfile at the workspace root. The orchestrating buildfile can invoke that configuration buildfile multiple times with different properties:

```xml
<project name="workspace" default="build-all" basedir=".">

    <target name="build-catalog">
            <ant antfile="build-project.xml" dir="." target="build"
             inheritAll="false">
            <property name="project.key" value="catalog"/>
        </ant>
    </target>

    <target name="build-billing">
            <ant antfile="build-project.xml" dir="." target="build"
             inheritAll="false">
            <property name="project.key" value="billing"/>
        </ant>
    </target>

    <target name="build-all" depends="build-catalog,build-billing"/>

</project>
```

Here, `build-project.xml` is the single-project configuration buildfile presented in Section 6; `build.xml` is the orchestrating buildfile. Each `<ant>` task creates a child project and passes a separate `project.key`. When using `inheritAll="false"`, regular properties from the parent project are not inherited wholesale; explicitly pass the values needed by the child project. User properties follow Ant's own inheritance rules, so to ensure each sub-build receives the right project key, pass the property explicitly as shown and avoid running the coordinator with an incompatible global `-Dproject.key`.

For a large set of module directories sharing the same structure, the `subant` task can iterate over multiple subprojects. Each subproject should have its own buildfile or use a generic buildfile accepting passed properties. Do not assume that invoking multiple targets in the same project will yield separate properties per project.

## 9. Separating Configuration by Environment

Project-specific configuration and environment configuration are two different dimensions. `catalog` and `billing` are two projects; `dev`, `staging`, and `prod` are deployment environments. Do not mix everything into one giant file with hard-to-control names.

You can organize them as:

```text
config/
├── common.properties
├── projects/
│   ├── catalog.properties
│   └── billing.properties
└── environments/
    ├── dev.properties
    ├── staging.properties
    └── prod.properties
```

A simple option is to select both project and environment via command-line properties, then load specific files before defaults:

```xml
<property name="project.key" value="catalog"/>
<property name="environment" value="dev"/>
<property name="config.dir" location="config"/>

<property file="${config.dir}/environments/${environment}.properties"/>
<property file="${config.dir}/projects/${project.key}.properties"/>
<property file="${config.dir}/common.properties"/>
```

The order above means project configuration can override environment configuration, while `common` only fills in missing values. If the team's policy wants the environment to take higher precedence than the project, swap the order of the first two files. What matters is defining and documenting the precedence order consistently.

Running the example:

```bash
ant -Dproject.key=catalog -Denvironment=staging build
```

Values such as deployment URLs, context names, or feature flags can reside in environment files. Passwords, tokens, and private keys should not be committed to the repository. Obtain secrets from environment variables, secret stores, or CI credentials mechanisms.

## 10. Reading Environment Variables and Passing Sensitive Configuration

Ant can load environment variables into properties using the `environment` attribute:

```xml
<property environment="env"/>

<target name="show-deployment-endpoint">
    <echo message="Endpoint: ${env.DEPLOYMENT_URL}"/>
</target>
```

This example creates properties prefixed with `env.`. If the `DEPLOYMENT_URL` environment variable exists, the buildfile can reference `${env.DEPLOYMENT_URL}`.

Do not print passwords or tokens to logs using `<echo>`. If a task requires credentials, pass them via CI secret mechanisms or a file outside the workspace with restricted permissions. The buildfile should only reference the needed variable or property names, without containing secret values.

For non-sensitive configuration, the command line is also a convenient override mechanism:

```bash
ant -Dproject.key=catalog -Dbuild.debug=false build
```

Command-line properties are useful for a single run, but avoid stuffing too many parameters into scripts that invoke Ant. Stable values belong in version-controlled configuration files; environment-specific values or secrets should be provided by CI.

## 11. Separating Shared Properties from Project Properties

Namespace property names to reduce the risk of collisions:

| Prefix | Example | Suggested scope |
|---|---|---|
| `build.*` | `build.encoding`, `build.debug` | Shared build rules |
| `project.*` | `project.src.dir`, `project.artifact.name` | Configuration of the project being built |
| `test.*` | `test.classes.dir`, `test.reports.dir` | Testing configuration |
| `env.*` | `env.DEPLOYMENT_URL` | Values retrieved from environment |
| `publish.*` | `publish.repository`, `publish.channel` | Release/publishing configuration |

Ant does not automatically namespace properties when using `import` or `include`. Prefixes on target names apply only to targets. Therefore, if two child files both declare `output.dir`, they can still collide in the same project. Manually prefixing property names is simple and easy to control.

## 12. When to Use Property Files, `import`, `include`, or `<ant>`?

These mechanisms solve different problems:

| Mechanism | Used for |
|---|---|
| `<property file="..."/>` | Reading configuration values from a `.properties` file |
| `<import file="..."/>` | Loading shared targets and allowing the main buildfile to override targets |
| `<include file="..." as="..."/>` | Loading a group of targets under a separate namespace, prefixing dependencies |
| `<ant>` | Running another buildfile in a child project and passing properties |
| `<subant>` | Orchestrating multiple subprojects by directory or buildfile list |

Do not use property files to hold target logic; do not use import/include to replace data configuration; and do not use a single mutable-like global property to simulate multiple independent projects within the same Ant project.

## 13. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Specific value overridden by shared value or has no effect | Loaded common before project-specific; property was already set and does not change | Load project-specific first, common second so common acts only as fallback |
| Second project overwrites first project's output | Both projects use the same build directory or artifact name | Include project key in build path and artifact name |
| Shared target cannot find property | Buildfile invokes included target before declaring properties, or missing required property | Declare configuration in the main project before loading shared targets |
| Derived property has empty or unresolved value | References a property loaded only in a later step | Create derived properties after all configuration files are loaded |
| One project accidentally uses another project's libraries | Sharing `lib.dir` or an unscoped classpath | Use `project.lib.dir` and a separate path per project |
| Build works locally but CI lacks configuration | Relies on local uncommitted files or unset environment variables | Put non-sensitive configuration in the repo and declare CI variables explicitly |
| Two included files collide on properties | Prefix applies only to targets, not properties | Give properties distinct namespaced names |
| Cannot change property between clean and build targets | Regular Ant properties are immutable once set | Use separate invocations with `-D`, or pass parameters into sub-builds |
| Release build uses dev endpoint | Wrong environment file loaded or unclear precedence order | Check `-Denvironment`, loaded files, and override order |
| Secret appears in logs or Git | Secret written directly into buildfile/property file or echoed to console | Use secret store/CI variables and never print sensitive values |

When debugging configuration, print non-sensitive properties such as project key, source directory, build directory, and artifact name. Avoid printing tokens, passwords, or URLs containing credentials.

## 14. Design Rules for Multiple Projects

- Keep a single source of truth for shared targets instead of copying the same logic across many buildfiles.
- Use a separate property file for each project to declare differing values.
- Load specific configuration before shared defaults if project-specific values should take precedence.
- Declare derived properties after configuration files have been loaded.
- Use `-Dproject.key=...` to select a project for an invocation; do not try to change properties while targets are running.
- Isolate build outputs by project key so classes, resources, and artifacts do not overwrite each other.
- Isolate dependencies per project or functional group; do not use one overly broad classpath for every module.
- Prefix property names such as `project.*`, `build.*`, `env.*` because import/include do not namespace properties.
- Use import/include for targets and property files for configuration data.
- Use `<ant>` or `<subant>` when you need to execute multiple independent projects with separate parameters.
- Keep secrets out of source control and do not print sensitive values to logs.
- Document configuration precedence order in team documentation so everyone knows which value wins on name collisions.

## 15. Self-Check Exercises

**Exercise 1.** `common.properties` and `catalog.properties` both declare `project.src.dir`. To give catalog's value precedence, which file should be loaded first?

**Answer:** Load `catalog.properties` first, then `common.properties`. Regular Ant properties are not overwritten, so the shared file only supplies missing values.

**Exercise 2.** Why shouldn't both `catalog` and `billing` write outputs to `build/classes`?

**Answer:** Because class files can be mixed or overwritten. Each project needs its own build directory, such as `build-output/catalog/classes` and `build-output/billing/classes`.

**Exercise 3.** Can `-Dproject.key=billing` be overridden by `<property name="project.key" value="catalog"/>`?

**Answer:** No. User properties from the command line are set first and take higher precedence than regular properties in the buildfile.

**Exercise 4.** When should derived properties such as `project.classes.dir` be declared?

**Answer:** After loading both the project-specific file and the shared file, so derived properties can reference all input values such as `project.build.dir`.

**Exercise 5.** Does `include as="java"` automatically rename property `output.dir` in the included file to `java.output.dir`?

**Answer:** No. Prefixes apply only to targets. Properties must be manually given namespaced names.

**Exercise 6.** Should production passwords be stored in `config/prod.properties` committed to Git?

**Answer:** No. Secrets should be supplied via secret stores, environment variables, or CI credentials mechanisms; configuration files in the repository should contain only non-sensitive values.

## Conclusion

Separating shared configuration from project-specific configuration allows multiple Ant projects to share the same workflow while keeping independent sources, dependencies, outputs, and artifacts. Property files hold configuration data; shared targets hold build logic; import/include loads logic into the project; and `<ant>` or `<subant>` orchestrates independent projects. Because regular Ant properties are immutable once set, file loading order determines which value is retained. By loading project configuration first, using common properties as fallbacks, creating derived properties last, and isolating outputs per project, multi-application builds become consistent and easier to control.
