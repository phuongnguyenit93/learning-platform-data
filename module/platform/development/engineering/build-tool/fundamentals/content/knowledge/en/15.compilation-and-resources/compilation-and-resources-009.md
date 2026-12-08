# Avoiding Accidental Packaging of Secrets and Machine-Specific Configuration

A Java project typically requires configuration to connect to databases, call APIs, store files, or enable features. During development, developers may also create configuration files specific to their own machines. If these files reside inside resource directories or are copied into outputs by the build tool, they can accidentally appear in the delivered JAR, WAR, or distribution.

The biggest risk is packaging **secrets** such as passwords, access tokens, API keys, private keys, or login credentials. Another issue is packaging **machine-specific configuration** such as absolute paths, local service addresses, usernames, experimental ports, or IDE settings. Such data can leak sensitive information or cause the artifact to run only on the machine that built it.

An important principle is: **an artifact should contain compiled code, shared resources, and non-sensitive default configuration; secrets and environment-dependent values must be supplied externally at runtime**.

This lesson explains how to separate configuration, how build tools handle resources, common packaging mistakes, and how to inspect artifacts before delivery.

## 1. Distinguishing Secrets, Environment Configuration, and Personal Machine Configuration

Not every configuration file carries the same sensitivity level. Before deciding where to place a file, determine which category it belongs to.

### 1.1. Secrets

A secret is data that unauthorized parties could use to access systems, impersonate identities, or act on behalf of an owner.

Examples:

- Database passwords.
- API keys or access tokens.
- Private keys, signing keys, and certificates with private keys.
- Repository or cloud service credentials.
- SMTP passwords or authentication details for external services.

Secrets must not reside in source code, packaged resource files, build scripts, or Git repositories. Renaming a file to `application-prod.properties` or putting it inside a `config` directory does not make its contents safe.

### 1.2. Environment-Specific Configuration

Environment configuration describes how the application operates in development, test, staging, or production.

Examples:

- Database host and database name.
- URLs of external services.
- Port the application listens on.
- Log level.
- File storage directory.
- Feature flags.

Some values are not secrets yet still vary across environments. If they are hardcoded into the artifact, the team may have to rebuild for every environment and risk deploying the wrong configuration.

### 1.3. Developer Machine-Specific Configuration

These are values meaningful only on a single developer's machine:

- Paths such as `C:\Users\An\workspace\project` or `/home/dev/project`.
- `localhost` addresses of a locally running service.
- Ports already used by another local application.
- Usernames or home directories.
- Personal JDK, SDK, or installed tool directory paths.
- IDE debug configurations.

These values should typically live in uncommitted local files, personal environment variables, or IDE run configurations. They should not go into shared artifacts.

### 1.4. Non-Sensitive Default Configuration

An application may need shared default values, such as a default log level or safe timeout. These values can be packaged if they contain no secrets and do not depend on a specific machine.

A template file can be committed:

```properties
app.name=sample-service
app.timeout-seconds=10
app.log-level=INFO
```

Sample values must not contain real credentials or internal addresses that recipients are not authorized to know.

## 2. How Can Secrets Slip into a JAR or Distribution?

Build tools typically copy resources from source resource directories into the output directory, then bundle outputs into the artifact.

Example project layout:

```text
my-app/
├── src/
│   └── main/
│       ├── java/
│       │   └── com/example/Main.java
│       └── resources/
│           ├── application.properties
│           └── application-prod.properties
├── build.gradle
└── .gitignore
```

Under standard Java configuration, everything inside `src/main/resources` is copied into main output. When creating a JAR from that output, resource files also end up inside the JAR.

General flow:

```mermaid
flowchart TD
    A["src/main/java"] --> B["Compile to .class"]
    C["src/main/resources"] --> D["Copy resources"]
    B --> E["Main output"]
    D --> E
    E --> F["Create JAR or distribution"]
    F --> G["Delivered artifact"]
```

If `application-prod.properties` contains a production password and sits in `src/main/resources`, the build tool can copy that file and package it into the JAR. Naming the file `prod` or using it only in production does not stop it from being packaged.

**Any file located inside resource inputs configured for packaging must be treated as potentially appearing in the artifact.**

## 3. Separating Template Files and Real Configuration Files

A clean organization commits non-sensitive template files, while real files are generated or supplied in the runtime environment.

For example:

```text
my-app/
├── src/main/resources/
│   └── application-default.properties
├── config/
│   └── application.properties.example
├── .env.example
├── .gitignore
└── build.gradle
```

Meaning:

- `application-default.properties` holds non-sensitive default values and can be packaged.
- `application.properties.example` serves as a template for operators to create the real configuration file.
- `.env.example` lists only variable names and illustrative values, without real secrets.
- The real configuration file resides outside source resources and is provided per environment.

Template file example:

```properties
# Copy this file to config/application.properties and set environment values.
app.port=8080
app.log-level=INFO
database.url=jdbc:postgresql://localhost:5432/example
database.username=CHANGE_ME
database.password=CHANGE_ME
```

Template files can be committed when all values are placeholders. Real configuration files must be protected and kept out of artifacts.

If the application uses a framework supporting external configuration, use that framework's mechanism. Otherwise, the application can read a config file path from an environment variable or command-line argument.

## 4. Supplying Configuration Externally at Runtime

A single artifact can be used across multiple environments if varying values are provided at launch time.

Common mechanisms:

- Environment variables.
- JVM system properties.
- Command-line arguments.
- Configuration files outside the artifact.
- Secret managers or secret-injection mechanisms of the deployment platform.

### 4.1. Reading Environment Variables in Java

For example:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        String port = System.getenv().getOrDefault("APP_PORT", "8080");
        String databaseUrl = System.getenv("DATABASE_URL");
        String databaseUser = System.getenv("DATABASE_USERNAME");
        String databasePassword = System.getenv("DATABASE_PASSWORD");

        if (databaseUrl == null || databaseUrl.isBlank()) {
            throw new IllegalStateException("DATABASE_URL is required");
        }

        if (databaseUser == null || databaseUser.isBlank()) {
            throw new IllegalStateException("DATABASE_USERNAME is required");
        }

        if (databasePassword == null || databasePassword.isBlank()) {
            throw new IllegalStateException("DATABASE_PASSWORD is required");
        }

        System.out.println("Starting application on port " + port);
        // Initialize the application using the supplied configuration.
    }
}
```

This snippet illustrates reading configuration from the environment. In a real application, never print passwords or tokens to the console, logs, or exception messages.

Environment variables allow the same JAR to receive different values without rebuilding. However, environment variables can still be exposed via process inspection, diagnostic dumps, logs, or misconfigured CI. Restrict access permissions and use a secret manager when supported by the platform.

### 4.2. Passing Configuration via JVM System Properties

Java can read system properties:

```java
String region = System.getProperty("app.region", "local");
```

Launch:

```bash
java -Dapp.region=staging -jar my-app.jar
```

System properties work well for certain startup settings, though sensitive values can still appear in command history or process argument lists. Avoid passing passwords directly on the command line when safer options exist.

### 4.3. Configuration Files Outside the JAR

Some applications need more extensive configuration files. Files can be placed in a directory outside the artifact and passed by path at startup.

For example:

```bash
java -jar my-app.jar --config=/etc/my-app/application.properties
```

The path above is an example for Linux environments. On Windows or other platforms, paths and argument syntax may vary.

The application needs logic to read external files and define clear precedence across default config, external files, environment variables, and command-line arguments.

A common precedence order:

1. Non-sensitive default config inside the application.
2. External configuration file outside the artifact.
3. Environment variables.
4. Launch arguments having higher priority if specified by the framework.

Actual precedence depends on the framework and application implementation. Document it clearly so operators know which values take effect.

## 5. Never Commit Secret Files to Git

Secret files are typically created on developer machines or provided by deployment environments. Add patterns for those files to `.gitignore`.

For example:

```gitignore
# Local configuration
.env
.env.*
!.env.example

# Real application configuration
config/application.properties
config/application-*.properties
!config/application.properties.example

# Local credentials and keys
*.pem
*.key
secrets/
local-secrets/

# IDE and machine-specific files
.idea/
.vscode/
*.iml
.DS_Store
Thumbs.db
```

These patterns are examples. Adjust them to your project layout so you do not accidentally ignore files that must be committed, such as template config files.

Notes:

- `.gitignore` only prevents Git from tracking untracked files; it does not untrack files committed previously.
- If a file was already committed, adding its pattern to `.gitignore` does not remove its contents from Git history.
- Avoid overly broad wildcards that might drop template config files or valid resources.
- Local files may need restricted permissions on disk.

If a file has already been added to Git, remove it from the index and treat the secret as potentially compromised.

Example removing a file from the index while keeping the local copy:

```bash
git rm --cached config/application.properties
git commit -m "Stop tracking local application config"
```

This command does not remove the file from earlier commits. If the file contained real secrets, revoking or rotating the secrets is essential; merely deleting the file in a new commit does not invalidate old secrets.

## 6. Avoiding Packaging Machine-Specific Configuration

Machine-specific configuration commonly sneaks into artifacts in the following ways:

- Local files placed in `src/main/resources`.
- Build scripts copying an entire developer config directory.
- Resource filtering replacing placeholders with values from the local environment.
- Packaging tasks picking up the wrong output directory containing temporary files.
- Artifacts built from overly broad project directories, sweeping in local files.
- Configuration files generated inside main output prior to packaging.

Do not place machine-specific files inside source resource directories merely because it is convenient for the application to read them there. Reserve source resources for shared data intentionally included in artifacts.

Example separated structure:

```text
my-app/
├── src/main/resources/
│   └── application-default.properties
├── config/
│   ├── application.properties.example
│   └── local/
│       └── README.md
├── .env.example
├── .env
└── build.gradle
```

The real `.env` file is ignored; template configs are committed; default files are packaged if they contain no sensitive data.

## 7. Controlling Resource Processing in Gradle

The Gradle Java Plugin processes resources from `src/main/resources` by default into main output. The `processResources` task can be configured to filter or exclude files.

### 7.1. Packaging Only Permitted Resources

`exclude` can omit files that must not enter outputs:

```groovy
tasks.named('processResources') {
    exclude 'local/**'
    exclude '**/*.local.properties'
    exclude '**/*.secret'
}
```

This is an additional safeguard. Better yet, secrets and local files should never reside inside source resource directories in the first place.

### 7.2. Selecting Resource Files Explicitly

If a project has multiple resource types, `sourceSets` can be configured to specify exact source directories:

```groovy
sourceSets {
    main {
        resources {
            srcDirs = ['src/main/resources']
            exclude 'local/**'
            exclude '**/*.secret'
        }
    }
}
```

When adding another resource directory, evaluate its purpose before adding it to `main` resources. Adding an entire local configuration folder to `main` resources can cause private files to be packaged.

### 7.3. Be Careful with Resource Filtering

Gradle can replace placeholders in resource files:

```groovy
tasks.named('processResources') {
    filesMatching('application.properties') {
        expand(
            appName: project.name,
            appVersion: project.version
        )
    }
}
```

Pass only non-sensitive, stable values permitted inside the artifact to `expand`. Never pass passwords, tokens, or secrets from the environment into resource filtering.

If a build script replaces a placeholder such as `DATABASE_PASSWORD` with an environment value, the secret will be written in plaintext into output files and the JAR. This is one of the most common ways secrets get packaged accidentally.

### 7.4. Never Copy Entire Personal Machine Directories

Avoid configurations like:

```groovy
tasks.named('processResources') {
    from(file(System.getProperty('user.home') + '/my-app-config'))
}
```

This configuration ties the artifact to the builder's personal directory and may copy out-of-project data. If external files are truly needed, clearly identify which task takes them as input and whether they belong in the artifact. For runtime config, usually supply external files at runtime rather than copying them into the JAR.

## 8. Controlling Resource Processing in Maven

The Maven Resources Plugin copies resources from resource directories into outputs. When resource filtering is configured, placeholders in files can be replaced with values from the POM or filter properties.

### 8.1. Excluding Local Files from Resources

Example configuration in `pom.xml`:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
            <excludes>
                <exclude>local/**</exclude>
                <exclude>**/*.secret</exclude>
                <exclude>**/*.local.properties</exclude>
            </excludes>
        </resource>
    </resources>
</build>
```

This example excludes specific patterns from resource processing. However, avoid storing secrets in this directory to begin with.

If filtering is unnecessary, keep `filtering` false or avoid enabling filtering for all resources. Enable it only for files that genuinely need placeholder substitution.

### 8.2. Separating Filtered and Unfiltered Resources

Binary files or files with special characters should not be filtered. Two separate resource blocks can be declared:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
            <excludes>
                <exclude>application-template.properties</exclude>
            </excludes>
        </resource>

        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
            <includes>
                <include>application-template.properties</include>
            </includes>
        </resource>
    </resources>
</build>
```

This configuration shows how to filter only a specific template file. Placeholders should only be substituted with non-sensitive data such as application name or version.

### 8.3. Be Careful with Maven Filtering and Environment

Maven filtering can pull values from project properties, filter files, or system properties depending on configuration. If those sources contain secrets, processed resources may write secrets into `target/classes` and then into the JAR.

Do not use Maven filtering to embed credentials into artifacts. Instead, let the application read secrets from the environment or external config files at runtime.

## 9. Configuring Secrets in CI/CD

In CI/CD, builds often require credentials to access private repositories, sign artifacts, or deploy. These credentials must be managed by the CI system or a secret manager.

Principles:

- Store secrets in the CI's protected secret store.
- Pass secrets to processes that need them with minimal scope.
- Never print secrets to logs.
- Never write secrets to files inside output directories.
- Avoid passing secrets via command-line arguments where they can appear in process lists or logs.
- Limit token permissions and lifetimes.
- Use separate credentials per environment.
- Revoke or rotate credentials whenever exposure is suspected.

For example, a pipeline may inject a `DATABASE_PASSWORD` environment variable from a secret store. The build artifact does not need to contain this variable; the application receives it when launched in the target environment.

Distinguish secrets used for building from secrets used at runtime:

| Secret type | Example | Management approach |
|---|---|---|
| Build-time | Token to download dependencies from private repositories | CI secret store or local settings |
| Signing | Private key to sign artifacts | Signing system or dedicated secret store |
| Runtime | Database password, API token | Secret manager or runtime platform secret mechanism |
| Developer-local | Personal sandbox credentials | Secret store or ignored local file |

Do not embed runtime secrets into an artifact simply because CI has access to them during the build.

## 10. Inspecting JARs and Distributions Before Delivery

Do not inspect only the source tree and conclude the artifact is safe. Inspect the generated file itself.

### 10.1. Listing JAR Contents

Using the JDK:

```bash
jar --list --file build/libs/my-app.jar
```

Or:

```bash
jar tf build/libs/my-app.jar
```

Check for suspicious files such as:

- `application-prod.properties`.
- `application-local.properties`.
- `.env`.
- `credentials.json`.
- `id_rsa` or private keys.
- Config files containing personal machine paths.
- Log files or dumps created during development.

File names alone are not enough to verify safety; inspect the contents of packaged configuration files as well.

### 10.2. Extracting and Searching for Sensitive Content

You can unpack the JAR into a temporary directory to inspect:

```bash
mkdir artifact-check
cd artifact-check
jar xf ../build/libs/my-app.jar
```

Then search for sensitive key names or values that must not appear. Example keywords to review:

```text
password
secret
token
api-key
private-key
jdbc:
localhost
C:\Users\
/home/
```

These keywords only assist manual review and may yield false positives or miss items. Do not rely on them as sole proof that an artifact is safe.

### 10.3. Inspecting Distributions

If the build creates a ZIP or TAR, list the archive contents and inspect `config`, `bin`, `lib`, and hidden files if present.

```bash
jar --list --file build/distributions/my-app.zip
```

For ZIP/TAR, use appropriate OS tools to list files and extract into a temporary directory. Check configuration files, launch scripts, and contents copied from build directories.

### 10.4. Checking with Secret Scanning Tools

Secret scanning tools can detect several forms of tokens, private keys, and credentials in sources or artifacts. Scanning steps can be integrated into CI before publishing artifacts or creating releases.

Secret scanning is an additional verification layer. It does not replace designing the workflow so secrets never enter resource inputs or outputs in the first place.

## 11. What If a Secret Was Already Packaged or Committed?

If a real secret is discovered in a JAR, ZIP, Git commit, or log, assume the secret has potentially been exposed.

Remediation steps typically include:

1. Identify the secret type and which systems it grants access to.
2. Revoke or rotate the secret immediately following the owning system's procedure.
3. Check where the artifact was uploaded, shared, or deployed.
4. Remove the secret from source and build configuration to prevent recurrence.
5. Rebuild the artifact from scratch after fixing.
6. Re-inspect the JAR/distribution and logs.
7. If the secret entered Git history, scrub history according to the team's repository procedure and coordinate with anyone who cloned the repository.

Merely deleting the file in a new commit or adding it to `.gitignore` does not invalidate secrets in old history. Rotating the secret takes higher priority than scrubbing traces from the repository.

Do not paste exposed secrets into tickets, chats, or reports. When describing the incident, state only the secret type, location, and remediation status, never the actual value.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| JAR contains `application-prod.properties` | Production file resides in `src/main/resources` | Move real config outside artifact; keep only templates or non-sensitive defaults |
| JAR contains `.env` file | Resource processing or copy task pulls local files into output | Ignore local files and exclude them from resource inputs |
| Password appears in `application.properties` after build | Resource filtering substitutes placeholder with environment secret | Never filter secrets into resources; read secrets at runtime |
| Artifact contains `C:\Users\...` paths | Build script or resource hardcodes personal machine paths | Use runtime configuration or intentional relative paths |
| Builds on machine A work but machine B fails | Artifact depends on undelivered local files | Separate external config files and document runtime requirements |
| `.gitignore` exists yet secret remains in Git | File was tracked previously | Remove from index, handle history, and rotate secret |
| CI logs contain tokens | Script prints environment variables or commands containing credentials | Mask secrets, avoid echoing, and use safe injection mechanisms |
| ZIP distribution contains logs or temp files | Packaging task grabs overly broad output directory | Define explicit includes/excludes and inspect archives |
| Secret removed yet old artifact remains | Artifact stored in registry or already shared | Revoke secret and clean up/quarantine released artifacts |

## 13. Safe Workflow Before Creating Artifacts

A workflow applicable to Java projects:

1. Classify which files are shared resources, environment configs, local files, and secrets.
2. Commit only non-sensitive template configs.
3. Move real configuration files and secrets outside `src/main/resources`.
4. Add local files to `.gitignore`.
5. Check `sourceSets` or Maven resources to confirm which files are copied.
6. Never use resource filtering to embed secrets.
7. Use environment variables or a secret manager at runtime.
8. Build the artifact from clearly defined outputs.
9. List and extract the JAR/distribution to inspect it.
10. Run secret scanning and review config files.
11. Deliver the artifact only after confirming no secrets or machine-specific settings are present.
12. Document which environment variables and external config files operators must provide.

## 14. Key Takeaways

- Secrets are access-granting data; never place them in sources, resources, or artifacts.
- Environment-specific and machine-specific configurations must generally be provided outside the artifact.
- Files in `src/main/resources` are typically copied to output and can enter the JAR.
- Naming a file production or local does not stop it from being packaged if it sits inside resource inputs.
- `.gitignore` does not untrack files already tracked by Git and does not erase secrets from history.
- Gradle `processResources` and Maven Resources Plugin can filter or copy files; control includes/excludes carefully.
- Never pass passwords, tokens, or private keys into resource filtering.
- Use environment variables, external config files, or secret managers to supply values at runtime.
- Build-time, signing, and runtime secrets serve different purposes; manage them with least privilege.
- Verify the actual JAR or distribution by listing, extracting, and scanning its contents.
- If a secret has been exposed, revoke or rotate it; deleting the file from sources is not enough.

## 15. Self-Check

1. How do secrets differ from environment configuration?
2. Why can `application-prod.properties` inside `src/main/resources` still be packaged even if used only in production?
3. Which default configurations can be safely packaged?
4. Why should resource filtering not be used to substitute passwords or API tokens?
5. Does `.gitignore` automatically untrack an already-committed file?
6. How do you supply a database password to an application at runtime without embedding it in the JAR?
7. How can Gradle `processResources` and Maven Resources Plugin affect an artifact?
8. Why inspect JAR contents after building?
9. If a secret appeared in Git history or a shared artifact, what needs to be addressed first?
10. How do you distinguish build-time secrets from runtime secrets?

When you can separate secrets and machine settings from packaged resources, control resource processing, and inspect the artifact itself before delivery, you have mastered how to prevent leaking sensitive data in a Java build pipeline.
