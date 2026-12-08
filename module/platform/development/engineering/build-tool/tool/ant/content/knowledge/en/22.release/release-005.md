# Separating Build, Publish, and Deploy Into Explicit Operations

In a Java project, compiling and packaging the application is only part of delivering software to users. After producing a JAR or WAR, the team must also store the artifact in a shared distribution location and deploy the right version to runtime environments such as development, staging, or production.

These three activities have different goals and impacts:

- **Build:** compile, test, and package an artifact from source code.
- **Publish:** upload the built artifact to a shared repository or storage location so other systems can retrieve it.
- **Deploy:** take a selected artifact version and place it into a runtime environment, such as installing it on a server or updating a service.

Apache Ant lets you represent each activity with a separate target. When separated clearly, developers can build repeatedly without accidentally releasing or altering running environments. CI systems can also control permissions, conditions, and history for each step.

After this lesson, you will be able to:

- Distinguish build, publish, and deploy.
- Create separate Ant targets for each operation.
- Organize artifacts and release versions consistently.
- Publish JARs to a repository using Apache Ivy or an appropriate distribution mechanism.
- Deploy a published version using the environment's deployment tool.
- Validate inputs, environment, and version before executing impactful operations.
- Design optional composite targets while keeping each operation invokable separately.
- Integrate steps into a CI/CD pipeline and support rollback.

## 1. Distinguishing Build, Publish, and Deploy

These three terms are often used in the same workflow but should not be treated as a single operation.

| Activity | Question to answer | Output or impact |
|---|---|---|
| Build | Does the source code compile, pass tests, and package? | Local artifact, e.g., `sample-app-1.4.0.jar`. |
| Publish | Which artifact is placed into the repository for others to use? | A versioned artifact stored in the distribution repository. |
| Deploy | Which version is installed or activated in which environment? | Application updated in the runtime environment. |

You can visualize the data flow as follows:

```text
Source code
   |
   v
 BUILD
   |  compile + test + package
   v
Local artifact
   |
   v
PUBLISH
   |  upload/copy to repository
   v
Published artifact
   |
   v
 DEPLOY
   |  fetch exact version and install into environment
   v
Running application
```

Build is usually a repetitive activity during development. Publish and deploy typically have broader impact: publish alters repository contents; deploy can alter a service accessed by end users.

### 1.1. Build Produces the Artifact

Build is the process of turning source code and resources into a distributable product. A `build` target typically executes:

1. Prepare output directories.
2. Compile Java source code.
3. Compile and run tests.
4. Run code quality checks if required by the project.
5. Copy resources.
6. Package JAR, WAR, or ZIP.
7. Generate metadata or checksums if needed.

Artifacts usually reside in a directory like `build/dist` or `dist`. Build should not need to write to shared repositories or connect to deployment servers.

### 1.2. Publish Puts the Artifact Into a Repository

Publish is the step of storing the built artifact in a shared accessible location. Depending on the project type, the repository can be:

- An Ivy repository.
- A Maven repository or internal repository manager.
- A CI system artifact store.
- A container image registry.
- An organizational release file store.

When publishing a Java library, the repository typically stores both the artifact and metadata so other projects can declare dependencies by module coordinates and version.

Publishing does not mean the application has been installed on a server. A JAR can be published without having been deployed to any environment.

### 1.3. Deploy Places a Version Into a Runtime Environment

Deploy uses a selected artifact to update a target environment. Specific actions depend on how the application is operated:

- Copy the JAR to a server and restart a service.
- Update a WAR in an application server.
- Update the image tag of a container workload.
- Call a cloud platform or orchestration system API.
- Install the release package through an internal deployment tool.

Deploy needs at least the artifact/version and target environment. It also typically requires configuration, credentials, and appropriate access permissions. Such details should come from the CI environment or secret store rather than being hardcoded in the buildfile.

## 2. Why Separate the Three Operations?

If the default target builds, publishes, and deploys all at once, a simple Ant command can cause unintended changes. For instance, a developer merely wanting to verify source code could accidentally push a JAR to the repository or update the staging environment.

Separating targets helps:

- **Reduce unintended impact:** `ant build` only creates local artifacts.
- **Control permissions:** the build account may only need read access to dependencies; the publish account needs repository write access; the deploy account needs environment update access.
- **Simplify investigation:** determine whether a failure occurred during compilation, artifact upload, or deployment.
- **Simplify retries:** when publish fails due to a network issue, publish can be retried using the already-built artifact without necessarily recompiling.
- **Support promotion:** the same artifact can be deployed sequentially to staging and production.
- **Support rollback:** a previously published artifact version can be reselected.
- **Clear CI integration:** each stage has its own conditions and approval gates.

A helpful principle is to build once for a release version, then publish and promote that exact artifact across environments. Do not rebuild source code separately per environment if doing so alters artifact contents; environment configuration should be supplied at deploy time when the application architecture allows.

## 3. Directory Organization and Artifact Identification

A simple structure:

```text
sample-app/
├── build.xml
├── ivy.xml
├── ivysettings.xml
├── src/
│   └── main/java/
├── config/
│   └── deploy/
└── build/
    ├── classes/
    ├── test-classes/
    └── dist/
        ├── sample-app-1.4.0.jar
        └── sample-app-1.4.0.jar.sha256
```

The `build` directory holds reproducible temporary outputs. The release repository should sit outside the build directory so `clean` does not delete published artifacts.

### 3.1. Using Properties for Name and Version

Declare shared values at the top of the buildfile:

```xml
<property name="module.name" value="sample-app" />
<property name="release.version" value="1.4.0" />
<property name="build.dir" location="build" />
<property name="dist.dir" location="${build.dir}/dist" />
<property name="artifact.file"
          location="${dist.dir}/${module.name}-${release.version}.jar" />
```

To build a different version, pass the property from the command line:

```bash
ant -Drelease.version=1.4.1 build
```

Ant properties are immutable once set. A value passed via `-D` exists before the buildfile sets a default of the same name, so it is preserved.

### 3.2. Release Versions Should Be Stable

Artifacts need clear identifiers, typically module name and version. Example:

```text
sample-app-1.4.0.jar
sample-app-1.4.1.jar
sample-app-1.5.0.jar
```

For official releases, treat a version as immutable after publishing. If a fix is needed, create a new version instead of silently overwriting a published JAR. This keeps checksums, dependency resolution, and deployment history meaningful.

During development, snapshot versions or build numbers can be used per repository conventions. Standardize the rule so experimental artifacts are never confused with official releases.

## 4. Designing the `build` Target in Ant

The `build` target should produce local artifacts and return success/failure status for required steps. It should not automatically publish or deploy.

Minimal example:

```xml
<project name="sample-app" default="build" basedir=".">
    <property name="module.name" value="sample-app" />
    <property name="release.version" value="1.4.0" />
    <property name="src.dir" location="src/main/java" />
    <property name="build.dir" location="build" />
    <property name="classes.dir" location="${build.dir}/classes" />
    <property name="dist.dir" location="${build.dir}/dist" />
    <property name="artifact.file"
              location="${dist.dir}/${module.name}-${release.version}.jar" />

    <target name="init">
        <mkdir dir="${classes.dir}" />
        <mkdir dir="${dist.dir}" />
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>

    <target name="package" depends="compile">
        <jar destfile="${artifact.file}"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Implementation-Title" value="${module.name}" />
                <attribute name="Implementation-Version" value="${release.version}" />
            </manifest>
        </jar>
    </target>

    <target name="build" depends="package">
        <checksum file="${artifact.file}"
                  algorithm="SHA-256"
                  fileext=".sha256" />
        <echo message="Built ${artifact.file}" />
    </target>
</project>
```

In this example:

- `init` creates output directories.
- `compile` compiles source code.
- `package` creates a JAR whose manifest contains name and version.
- `build` generates a SHA-256 checksum after the JAR is created.
- `default="build"` ensures running `ant` performs only a local build.

In a real project, the `build` target typically also depends on test targets and mandatory checks. It can be extended to `build depends="test,package"` or have `package` depend on `test`, depending on how project dependencies are organized.

### 4.1. Verifying the Artifact After Build

After building, you need to know the exact file to be published. You can check existence before proceeding to the next step:

```xml
<available file="${artifact.file}" property="artifact.exists" />
<fail unless="artifact.exists"
      message="Artifact was not created: ${artifact.file}" />
```

The `<available>` task sets a property if the file exists; `<fail>` halts the build if the condition is not met. This is useful in the publish target to avoid uploading a missing path or an old artifact with the wrong version.

### 4.2. Why Should Build Be Independent of the Deploy Environment?

The build should not require production server addresses or deployment passwords. It should be runnable on developer machines and CI with minimal privileges to fetch dependencies and write local outputs.

If an artifact would otherwise have to vary by environment, consider moving configuration to environment variables, configuration files supplied at deploy time, or a configuration management system. This allows the exact same JAR to be tested in staging and promoted to production.

## 5. Designing the `publish` Target

The `publish` target pushes the built artifact to a repository. It needs to know:

- Which artifact to publish.
- Which module and version are attached to the artifact.
- Which target repository and resolver are used.
- Policy for overwriting or rejecting an existing version.
- How credentials are supplied securely.

With Ant, Apache Ivy can publish modules and artifacts to an Ivy repository. If the project uses a Maven repository manager or another artifact system, use a publishing mechanism supported by that repository, such as the Maven Deploy Plugin, a CLI, or the repository manager's API.

### 5.1. Describing the Artifact in `ivy.xml`

Minimal `ivy.xml` example:

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="sample-app" />

    <configurations>
        <conf name="default" visibility="public" />
    </configurations>

    <publications>
        <artifact name="sample-app"
                  type="jar"
                  ext="jar"
                  conf="default" />
    </publications>
</ivy-module>
```

`organisation` and `module` identify the module. The `<publications>` section describes the JAR artifact the module provides. The release revision can be supplied by the Ivy publish target via `pubrevision`.

### 5.2. Configuring the Ivy Repository

For local practice, a filesystem resolver can be used. Example `ivysettings.xml`:

```xml
<ivysettings>
    <settings defaultResolver="company-release" />

    <resolvers>
        <filesystem name="company-release">
            <ivy pattern="${user.home}/.ivy2/company-release/[organisation]/[module]/[revision]/ivy.xml" />
            <artifact pattern="${user.home}/.ivy2/company-release/[organisation]/[module]/[revision]/[artifact]-[revision].[ext]" />
        </filesystem>
    </resolvers>
</ivysettings>
```

This resolver writes artifacts into a repository on the user's filesystem, suitable for learning how publishing works. For shared environments, replace it with an internal repository/resolver with appropriate write policies, authentication, and retention. Do not treat a personal cache directory as an official release repository.

### 5.3. Publish Target Using Ivy

In `build.xml`, declare the Ivy namespace and publish target:

```xml
<project name="sample-app" default="build"
         xmlns:ivy="antlib:org.apache.ivy.ant">

    <property name="module.name" value="sample-app" />
    <property name="release.version" value="1.4.0" />
    <property name="dist.dir" location="build/dist" />
    <property name="artifact.file"
              location="${dist.dir}/${module.name}-${release.version}.jar" />

    <target name="publish">
        <available file="${artifact.file}" property="artifact.exists" />
        <fail unless="artifact.exists"
              message="Build the artifact before publishing: ${artifact.file}" />

        <ivy:settings file="ivysettings.xml" />
        <ivy:publish resolver="company-release"
                     pubrevision="${release.version}"
                     status="release"
                     overwrite="false">
            <artifacts pattern="${dist.dir}/[artifact]-[revision].[ext]" />
        </ivy:publish>
    </target>
</project>
```

The `publish` target does not depend on `build`. Therefore, when calling `ant publish`, Ant requires the artifact for that version to already exist. If not built yet, the target stops with a clear message.

This separation allows a workflow to execute two separate commands:

```bash
ant -Drelease.version=1.4.0 build
ant -Drelease.version=1.4.0 publish
```

Within a single Ant run, properties are set only once. When running as two separate processes, pass the same version in both commands so `publish` selects the right built artifact.

### 5.4. Publish Should Not Overwrite Existing Releases

For official releases, `overwrite="false"` enforces the policy of not overwriting an artifact of the same version if it already exists in the repository. If contents must be fixed, create a new revision per release conventions.

This matters because other systems may have already downloaded the old artifact, old checksum, or deployed that version. Silent overwriting causes the same module/version coordinates to represent different contents on different machines.

### 5.5. Publishing to a Maven Repository or Internal Store

Not every repository supports Ivy's publish protocol. A Maven repository manager may require the Maven Deploy Plugin, a dedicated CLI, or an upload API. In that case, the `publish` target keeps the same role but invokes the appropriate tool:

```xml
<target name="publish-maven" >
    <available file="${artifact.file}" property="artifact.exists" />
    <fail unless="artifact.exists"
          message="Artifact does not exist: ${artifact.file}" />

    <exec executable="repository-cli" failonerror="true">
        <arg value="upload" />
        <arg value="--repository" />
        <arg value="${release.repository}" />
        <arg value="--file" />
        <arg value="${artifact.file}" />
        <arg value="--version" />
        <arg value="${release.version}" />
    </exec>
</target>
```

`repository-cli` here is an illustrative name for the repository manager's tool. Replace it with the real command for your system and configure authentication using your build environment's secure mechanism.

## 6. Designing the `deploy` Target

Deploy takes a published artifact and delivers it to a runtime environment. The target needs an explicit version and target environment.

Example invocation:

```bash
ant -Drelease.version=1.4.0 -Ddeploy.environment=staging deploy
```

This command requests deploying version `1.4.0` to `staging`. The `deploy` target should not build or publish a new version itself, as doing so makes it harder to determine which exact artifact is being installed.

### 6.1. Validating Parameters Before Deploy

You can use `<fail>` and `<condition>` to confirm the environment is allowed:

```xml
<target name="deploy">
    <fail unless="release.version"
          message="Set -Drelease.version to the version to deploy." />
    <fail unless="deploy.environment"
          message="Set -Ddeploy.environment to staging or production." />

    <condition property="deploy.environment.valid">
        <or>
            <equals arg1="${deploy.environment}" arg2="staging" />
            <equals arg1="${deploy.environment}" arg2="production" />
        </or>
    </condition>

    <fail unless="deploy.environment.valid"
          message="Unsupported deployment environment: ${deploy.environment}" />

    <!-- Invoke the deployment tool in the next step. -->
</target>
```

`unless` checks whether a property exists, not whether its contents equal the string `true`. Therefore, the example uses `<condition>` to validate that the environment value is in the allowed list.

### 6.2. Invoking the Deployment Tool From Ant

Ant does not have a single universal deploy task for every platform. Deployment depends on whether the application runs on a Java server, container platform, cloud service, or internal system.

You can invoke the platform's CLI using `<exec>`:

```xml
<target name="deploy">
    <fail unless="release.version"
          message="Set -Drelease.version before deployment." />
    <fail unless="deploy.environment"
          message="Set -Ddeploy.environment before deployment." />

    <exec executable="deploy-cli" failonerror="true">
        <arg value="deploy" />
        <arg value="--module" />
        <arg value="${module.name}" />
        <arg value="--version" />
        <arg value="${release.version}" />
        <arg value="--environment" />
        <arg value="${deploy.environment}" />
    </exec>
</target>
```

`deploy-cli` is a placeholder. The actual tool should be able to fetch the specified module/version from the repository and deploy it to the designated environment. Separating each argument into `<arg>` elements lets Ant pass parameters individually, reducing risk from spaces in paths.

A deployment tool may perform steps such as:

1. Download the exact artifact version from the repository.
2. Verify checksum or signature if required by policy.
3. Place the artifact at the deployment location.
4. Update runtime configuration from the environment's configuration source.
5. Start or update the service.
6. Wait for health checks and return an appropriate exit code.

Ant receives the exit code from the tool. With `failonerror="true"`, a failing deployment command causes the target to fail.

### 6.3. Deploy Should Not Automatically Publish

In the example, the `deploy` target does not depend on `publish`. It accepts a published version and asks the deployment tool to fetch that version from the repository.

This creates a clear boundary:

- `ant build`: builds a local artifact.
- `ant publish`: pushes the built artifact to the repository.
- `ant deploy`: deploys a version already in the repository.

If `deploy` invokes `publish` itself, an operator may accidentally release a new artifact while intending only to update an environment. Separating targets allows CI to apply distinct permissions and approval gates for publish and deploy.

## 7. Default Target and Composite Targets

The `default` attribute on `<project>` determines which target runs when invoking `ant` with no target name. Set the default target to a safe operation, usually `build`.

```xml
<project name="sample-app" default="build">
    <!-- Targets declared here. -->
</project>
```

Then:

| Command | Behavior |
|---|---|
| `ant` | Runs the default `build` target. |
| `ant build` | Only builds the artifact and required dependencies. |
| `ant publish` | Publishes an already-built artifact. |
| `ant deploy -Drelease.version=1.4.0 -Ddeploy.environment=staging` | Deploys a published version to staging. |

If you want one command to run the whole chain, create an explicitly named composite target:

```xml
<target name="release" depends="build,publish,deploy" />
```

The `release` target is an opt-in operation. When calling `ant release`, Ant runs dependencies in declared order: `build`, then `publish`, then `deploy`. When calling `ant` or `ant build`, the two operations with external side effects do not run automatically.

A composite target suits fully configured pipelines. For production, you can separate `deploy-staging` and `deploy-production`, or let the CI system require an approval step before the production deploy target.

## 8. Complete Buildfile Example

The example below illustrates three independent targets and an optional composite target. The Ivy repository in the example is a filesystem repository for learning; replace it with your organization's real repository in practice.

```xml
<project name="sample-app" default="build"
         xmlns:ivy="antlib:org.apache.ivy.ant"
         basedir=".">

    <property name="module.name" value="sample-app" />
    <property name="release.version" value="1.4.0" />
    <property name="src.dir" location="src/main/java" />
    <property name="build.dir" location="build" />
    <property name="classes.dir" location="${build.dir}/classes" />
    <property name="dist.dir" location="${build.dir}/dist" />
    <property name="artifact.file"
              location="${dist.dir}/${module.name}-${release.version}.jar" />

    <target name="init">
        <mkdir dir="${classes.dir}" />
        <mkdir dir="${dist.dir}" />
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false" />
    </target>

    <target name="package" depends="compile">
        <jar destfile="${artifact.file}"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Implementation-Title" value="${module.name}" />
                <attribute name="Implementation-Version" value="${release.version}" />
            </manifest>
        </jar>
    </target>

    <!-- Build only creates the local artifact. -->
    <target name="build" depends="package">
        <checksum file="${artifact.file}"
                  algorithm="SHA-256"
                  fileext=".sha256" />
        <echo message="Built ${artifact.file}" />
    </target>

    <!-- Publish requires the artifact to exist; does not auto-invoke build. -->
    <target name="publish">
        <available file="${artifact.file}" property="artifact.exists" />
        <fail unless="artifact.exists"
              message="Run build before publish: ${artifact.file}" />

        <ivy:settings file="ivysettings.xml" />
        <ivy:publish resolver="company-release"
                     pubrevision="${release.version}"
                     status="release"
                     overwrite="false">
            <artifacts pattern="${dist.dir}/[artifact]-[revision].[ext]" />
        </ivy:publish>
    </target>

    <!-- Deploy fetches a published version; does not implicitly build or publish. -->
    <target name="deploy">
        <fail unless="release.version"
              message="Set -Drelease.version to the published version." />
        <fail unless="deploy.environment"
              message="Set -Ddeploy.environment to staging or production." />

        <condition property="deploy.environment.valid">
            <or>
                <equals arg1="${deploy.environment}" arg2="staging" />
                <equals arg1="${deploy.environment}" arg2="production" />
            </or>
        </condition>
        <fail unless="deploy.environment.valid"
              message="Unsupported environment: ${deploy.environment}" />

        <exec executable="deploy-cli" failonerror="true">
            <arg value="deploy" />
            <arg value="--module" />
            <arg value="${module.name}" />
            <arg value="--version" />
            <arg value="${release.version}" />
            <arg value="--environment" />
            <arg value="${deploy.environment}" />
        </exec>
    </target>

    <!-- Runs only when caller explicitly requests the entire chain. -->
    <target name="release" depends="build,publish,deploy" />

    <target name="clean">
        <delete dir="${build.dir}" />
    </target>
</project>
```

`ivy.xml` file:

```xml
<ivy-module version="2.0">
    <info organisation="com.example"
          module="sample-app" />

    <configurations>
        <conf name="default" visibility="public" />
    </configurations>

    <publications>
        <artifact name="sample-app"
                  type="jar"
                  ext="jar"
                  conf="default" />
    </publications>
</ivy-module>
```

`ivysettings.xml` file using a filesystem repository for the exercise:

```xml
<ivysettings>
    <settings defaultResolver="company-release" />
    <resolvers>
        <filesystem name="company-release">
            <ivy pattern="${user.home}/.ivy2/company-release/[organisation]/[module]/[revision]/ivy.xml" />
            <artifact pattern="${user.home}/.ivy2/company-release/[organisation]/[module]/[revision]/[artifact]-[revision].[ext]" />
        </filesystem>
    </resolvers>
</ivysettings>
```

Targets can be invoked individually:

```bash
# Create JAR and checksum on the build machine
ant -Drelease.version=1.4.0 build

# Push version 1.4.0 into the Ivy repository
ant -Drelease.version=1.4.0 publish

# Deploy the published version to staging
ant -Drelease.version=1.4.0 -Ddeploy.environment=staging deploy
```

`deploy-cli` is an illustrative command and must be replaced with your real deployment tool. The example also assumes Ivy is installed and Ant can load Ivy tasks. If the repository is a Maven repository manager or another artifact service, replace the `publish` target with the appropriate upload mechanism.

## 9. Keeping Artifacts Consistent Across Environments

A key practice in releasing is building once and then promoting the same artifact across environments.

Example:

```text
Build version 1.4.0
        |
        v
Publish sample-app:1.4.0
        |
        v
Deploy sample-app:1.4.0 -> staging
        |
        +-- acceptance testing
        |
        v
Deploy sample-app:1.4.0 -> production
```

Staging and production receive the same module/version coordinates. What changes across environments are typically runtime configuration, secrets, endpoints, replica counts, or operational parameters.

If you build one JAR for staging and a separate JAR for production, it is difficult to prove that the product tested in staging is the exact product running in production. Keeping artifacts immutable makes promotion much more reliable.

### 9.1. Recording Checksums

Checksums help confirm that an artifact retrieved from a repository or transferred across a network has the same contents as the built artifact.

Ant has the `<checksum>` task:

```xml
<checksum file="${artifact.file}"
          algorithm="SHA-256"
          fileext=".sha256" />
```

Depending on the repository and deploy tool, checksums may be stored beside the artifact or provided as metadata. The tool receiving the artifact should verify the checksum per organizational policy before installation.

Checksums detect content differences; they do not prove origin or authenticity of the artifact on their own. If release origin verification is required, add digital signatures and verify signatures with an appropriate tool.

### 9.2. Attaching Release Metadata

Besides filenames, you can write the version into the JAR manifest:

```xml
<jar destfile="${artifact.file}" basedir="${classes.dir}">
    <manifest>
        <attribute name="Implementation-Title" value="${module.name}" />
        <attribute name="Implementation-Version" value="${release.version}" />
        <attribute name="Build-Jdk" value="${java.version}" />
    </manifest>
</jar>
```

Metadata helps inspect running artifacts. Record only necessary information and avoid placing secrets or sensitive internal data into the manifest.

## 10. Environment Configuration and Credentials

Deployment usually requires different configurations across environments. Example:

| Attribute | Development | Staging | Production |
|---|---|---|---|
| `deploy.environment` | `dev` | `staging` | `production` |
| API endpoint | Developer machine or service | Integration test endpoint | Production endpoint |
| Database | Dev database | Staging database | Production database |
| Deploy permissions | Development team | CI or release team | Controlled account with approval |

Do not embed endpoints, passwords, or tokens inside artifacts when they can be supplied at deploy time. The artifact should contain the application; environment configuration comes from a configuration source matching the target environment.

### 10.1. Reading Environment Configuration

Ant can read environment variables using `<property environment="env" />`:

```xml
<property environment="env" />

<target name="deploy">
    <fail unless="env.DEPLOY_ENV"
          message="Environment variable DEPLOY_ENV is required." />
    <echo message="Deploying to ${env.DEPLOY_ENV}" />
</target>
```

This example only illustrates reading an environment variable. Real deployment tools can read credentials directly from the environment or a secret provider. Avoid passing secrets via command-line arguments if the tool has a safer method, because arguments can appear in process lists or logs.

### 10.2. Separating Build, Publish, and Deploy Permissions

In CI, separate credentials or service accounts can be used:

- The build job only needs read access to dependencies and write access to job artifacts.
- The publish job has write access to the release repository.
- The staging deploy job has permission to update staging.
- The production deploy job has production permissions and may require separate approval.

Separating permissions limits blast radius if one step is misconfigured or an account is compromised. The buildfile should receive needed information from the CI environment instead of containing fixed credentials.

## 11. Designing the Corresponding CI/CD Pipeline

Ant targets are units of work. CI/CD can invoke them in separate stages:

```text
                 +----------------+
                 |   Checkout     |
                 +--------+-------+
                          |
                          v
                 +----------------+
                 |     BUILD      |
                 | compile/test   |
                 | package/check  |
                 +--------+-------+
                          |
                          v
                 +----------------+
                 |    PUBLISH     |
                 | upload version |
                 +--------+-------+
                          |
                          v
                 +----------------+
                 | DEPLOY STAGING |
                 +--------+-------+
                          |
                          v
                 +----------------+
                 | Acceptance test|
                 +--------+-------+
                          |
                          v
                 +----------------+
                 | Approval gate  |
                 +--------+-------+
                          |
                          v
                 +----------------+
                 | DEPLOY PROD    |
                 +----------------+
```

Example of how CI invokes Ant:

```bash
ant -Drelease.version=1.4.0 build
ant -Drelease.version=1.4.0 publish
ant -Drelease.version=1.4.0 -Ddeploy.environment=staging deploy
```

After staging passes acceptance tests and the approval step completes:

```bash
ant -Drelease.version=1.4.0 -Ddeploy.environment=production deploy
```

CI needs to save artifacts and metadata from the build run. When publish or deploy fails, the exact stage can be retried using the same version instead of creating an unnecessary new artifact.

### 11.1. Conditions for Safe Promotion

Before deploying to production, the pipeline usually needs to confirm:

- The artifact version has been published.
- Checksums or signatures are valid per policy.
- Mandatory tests and quality gates succeeded.
- That version has been deployed and verified in staging.
- Proper configuration exists for production.
- An authorized person or system has approved the action.

Ant can check several technical conditions using `<available>`, `<condition>`, and `<fail>`. Approvals and permission management are usually handled by CI/CD or the release system.

## 12. Rollback and Recovery Capability

If a new version causes errors after deployment, rollback is usually redeploying a previously released version.

Example:

```bash
ant -Drelease.version=1.3.2 -Ddeploy.environment=production deploy
```

This is why release artifacts should be immutable and the repository must retain older versions per retention policy. If version `1.3.2` still exists, the deployment system can fetch that exact artifact without rebuilding old source code.

Rollback is not always just swapping a JAR. If the new version changed database schemas or stateful data, a separate compatibility and data recovery plan is required. The buildfile can invoke migration/rollback tools, but you should not assume every change is automatically reversible.

## 13. Common Mistakes When Separating Build, Publish, and Deploy

| Symptom | Possible cause | How to resolve |
|---|---|---|
| `ant` accidentally publishes or deploys | Default target invokes the release chain. | Set `default="build"`; only run impactful targets when explicitly requested. |
| Publish cannot find artifact | Build has not run, wrong version, or wrong path. | Check `artifact.file`, version property, and build target. |
| Publish grabs an old JAR by mistake | Filename has no version or output directory has stale artifacts. | Name by module/version and verify file before publishing. |
| Repository rejects publish | Version already exists, wrong credentials, or missing write permission. | Check revision, overwrite policy, and repository permissions. |
| Artifact published but deploy cannot find it | Deploy CLI uses wrong repository, module, or version. | Pass identical release coordinates and verify deploy tool repository config. |
| Deploy targets wrong environment | Default environment property or passed value is wrong. | Require specifying environment, validate with `<condition>`, and use CI environment protection. |
| Deploy accidentally rebuilds artifact | Deploy target depends on build or publish. | Have deploy accept a published version and create no new artifacts. |
| Staging and production run different artifacts | Rebuilt separately for each environment. | Build once, publish one version, then promote the same artifact. |
| Deploy reports success but service does not work | CLI only uploaded without health checks or restart. | Add health checks and verify application status after deployment. |
| Cannot roll back | Old artifact was overwritten or deleted. | Use immutable versions and an appropriate artifact retention policy. |
| Secret appears in logs | Credentials passed directly via arguments or echo. | Use secret provider/credential helper and avoid printing sensitive values. |
| Publish or deploy fails and rebuilding alters artifact | Artifact was not saved or workflow did not preserve build output. | Save artifact as a CI artifact, record checksum, and retry stage on the same version. |

## 14. Common Ant Commands in the Release Workflow

| Command | Purpose |
|---|---|
| `ant` | Runs the default target, which should be a local build. |
| `ant clean` | Deletes local build outputs. |
| `ant build` | Compiles, tests, and packages the artifact per project configuration. |
| `ant publish` | Pushes the built artifact into the repository. |
| `ant deploy -Drelease.version=1.4.0 -Ddeploy.environment=staging` | Deploys a specific version to staging. |
| `ant release -Drelease.version=1.4.0 -Ddeploy.environment=staging` | Runs the composite build, publish, and deploy target if explicitly declared by the project. |

Target names are project conventions. What matters is clearly describing each target's impact in `description` and build documentation so operators know which commands only produce local output, which write to repositories, and which alter runtime environments.

## 15. Hands-on Exercise

Create a project with the structure:

```text
release-lab/
├── build.xml
├── ivy.xml
├── ivysettings.xml
└── src/main/java/com/example/Hello.java
```

`Hello.java` file:

```java
package com.example;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from release pipeline");
    }
}
```

Complete these requirements:

1. Declare `module.name`, `release.version`, `build.dir`, `dist.dir`, and `artifact.file`.
2. Create `init`, `compile`, `package`, and `build` targets.
3. Set `default="build"` and verify `ant` does not publish or deploy.
4. Create `ivy.xml` describing the module and JAR artifact.
5. Configure a filesystem repository in `ivysettings.xml` for practice.
6. Create a `publish` target that verifies the artifact exists and calls `ivy:publish`.
7. Create a `deploy` target requiring version and environment, then invoking a mock deploy script or CLI available in the learning environment.
8. Ensure `deploy` does not depend on `build` or `publish`.
9. Create an optional `release` target depending on `build,publish,deploy`.
10. Generate a checksum and write the version into the JAR manifest.

Run sequentially:

```bash
ant -Drelease.version=1.0.0 build
ant -Drelease.version=1.0.0 publish
ant -Drelease.version=1.0.0 -Ddeploy.environment=staging deploy
```

Then try:

- Invoke `ant publish` before building and observe the missing-artifact message.
- Invoke `ant deploy` without passing an environment and verify the target stops before calling the CLI.
- Publish the same version again to observe how the repository handles the existing-version policy.
- Build version `1.0.1`, publish, and deploy the new version.
- Redeploy version `1.0.0` to simulate a rollback.
- Inspect checksums of the artifacts stored under each version.

### Self-Check Questions

1. How does build differ from publish in output and impact?
2. Does publishing a JAR mean the application has been deployed?
3. Why should the default target usually be `build`?
4. Why should the `deploy` target take a specific version?
5. Why should deploy not automatically publish a new artifact?
6. How can the exact same artifact be promoted from staging to production?
7. Why should a release version be immutable after publishing?
8. How do checksums help in the release process?
9. When should a composite `release` target be used?
10. Why should credentials not be written directly into the buildfile?

### Suggested Answers

- Build creates a local artifact; publish puts the artifact into a shared repository.
- No. Publish only stores the artifact for retrieval; deploy places the artifact into a runtime environment.
- So a plain `ant` command only produces local output and causes no external side effects.
- To identify the exact artifact to install and support promotion/rollback.
- Because an operator may only intend to deploy an already-released version; implicit publishing blurs permission and impact boundaries.
- Publish one immutable version, then deploy those same coordinates/version to each environment.
- So the same module/version always represents the exact same artifact contents.
- Checksums confirm that the received artifact has the same contents as the created or stored artifact.
- When the caller explicitly wants to execute the entire build, publish, and deploy chain under a controlled workflow.
- Because the buildfile may be committed, shared, or logged; secrets should be supplied from a secure environment.

## Conclusion

In Apache Ant, represent build, publish, and deploy as separate targets. `build` produces local artifacts; `publish` pushes a specifically versioned artifact to a repository; `deploy` takes a published version and updates a runtime environment. Set the default target to build, validate inputs before publishing or deploying, keep release artifacts immutable, and promote the same artifact across environments. If you need to run the entire chain, create an explicit composite target for operators to request intentionally. This organization makes builds reproducible, releases controllable, and deployments traceable with clear history.
