# Keeping Secrets Out of Buildfiles, Distribution Archives, and Logs in Apache Ant

Apache Ant is commonly used to compile, package, and release Java applications. In these steps, the build may need repository passwords, release service tokens, signing keys, or internal system access credentials. If those values are placed directly in `build.xml`, stored alongside release files, or printed to logs, a successful build can still leak critical information.

The core principle is **delivering secrets to the exact tool that needs them at the exact time, with the shortest possible scope**, while ensuring distributed contents and logs contain only data permitted to be disclosed. Ant helps automate this process, but **an Ant property is neither a secret vault nor an automatic log-masking mechanism**.

This lesson teaches how to structure a safe Ant build across three boundaries: **build configuration sources**, **distribution outputs**, and **logs/diagnostics**. The examples illustrate separating packaging from publishing, restricting the list of files included in a ZIP, and delegating credential usage to an external tool that reads secrets from an isolated environment.

## 1. Identifying What Must Be Kept Secret

A secret is a value that unauthorized parties should not know or copy. Common types in an Ant workflow:

| Data Type | Examples | Where It Should Be Managed |
|---|---|---|
| Passwords and release tokens | Artifact repository upload tokens, CI/CD tokens | Secret manager or CI secret storage mechanism |
| Signing keys | Private keys used to sign JARs or installers | Access-controlled keystore/credential store |
| Service account credentials | API keys, client secrets, access tokens | Secret manager or credential file outside the build area |
| Sensitive configuration data | Database passwords, connection URLs containing credentials | Separate runtime configuration supplied at deployment |
| Ephemeral credentials | OTPs, short-lived tokens, session credentials | Issued right before use and revoked or expired afterward |

Not all configuration is secret. Application name, release version, public network ports, and environment names such as `staging` or `production` can typically appear in manifests or distribution packages. What must be avoided are **authentication values** or internal details not approved for public release.

In particular, **a secret can be disclosed indirectly**: a token embedded in a repository URL, a password inside an HTTP error message, a private key copied into a staging directory, or Java source containing a sensitive constant compiled into a `.class` file. Not seeing a file named `secrets.properties` in a ZIP does not prove the ZIP is clean.

## 2. Secure Data Flow Diagram

A release structure should have two separate flows:

```text
   Selected public sources
              |
              v
       Ant target package
              |
              v
     dist/release.zip   ---------------------+
       (no secrets)                         |
                                           v
  Secret manager / CI secrets ------> Separate publish step
             |                             |
    Supply token only where needed         v
             +--------------------> Upload tool
                                     (reads token from
                                      environment or
                                      credential store)
                                           |
                                           v
                                    Artifact repository

  Buildfile, source control, dist, and logs
      contain no secret values.
```

In this design, `build.xml` knows **which task to run**, but does not know **what the token value is**. The release tool receives the token only when running in a privileged environment; there is no reason to put the token into a ZIP, manifest, Java class, or command-line argument.

Three boundaries to examine:

1. **Build sources:** XML files, properties, scripts, configuration variables, and Git history.
2. **Build outputs:** JAR/WAR/EAR/ZIP archives, `dist` directory, test reports, source maps, manifests, caches, and temporary files.
3. **Observation channels:** terminal, Ant logs, CI logs, exceptions/stack traces, reports, and child-process logs.

Secrets cross a new boundary only when truly necessary. The fewer steps handling secret values, the fewer places must be checked for leaks.

## 3. Why Should Secrets Not Be Placed in `build.xml`?

Ant allows declaring properties like this:

```xml
<!-- UNSAFE example: do not follow -->
<property name="deploy.password" value="my-production-password"/>
<property name="deploy.token" value="token-value-here"/>

<target name="publish">
    <exec executable="release-uploader">
        <arg value="--token"/>
        <arg value="${deploy.token}"/>
    </exec>
</target>
```

This style creates at least three places where secrets can leak: the value sits in a saved or committed file; the property can be observed by tasks and loggers; the `--token` argument can appear in process listings, error messages, or upload tool logs.

The same issue occurs when putting secrets into:

- `build.xml` and any XML files loaded via `<import>` or `<include>`.
- `build.properties`, `local.properties`, or `.properties` files pushed to Git.
- `.bat`, `.cmd`, or `.sh` scripts used to invoke Ant.
- Metadata generated from templates containing passwords, tokens, or private keys.
- Calls like `ant -Ddeploy.token=...` written directly in scripts or CI configs.

**Ant properties have no special “secret” mechanism.** A `<property>` value is typically an ordinary string in memory, interpolatable with `${...}` and passed to other tasks. Naming it `secret.password` does not automatically hide the value from logs.

### 3.1. Why Is `-Dtoken=...` Not a Safe Way to Supply Secrets?

The following command looks convenient but should not be used for credentials:

```bash
ant -f build.xml -Ddeploy.token=YOUR_REAL_TOKEN publish
```

The token can be saved in shell history, job configurations, executed command logs, or observed via process information depending on the OS and access permissions. `-D` is suitable for **non-sensitive parameters** such as version, environment, or public paths.

Moving the token to `ANT_OPTS` or JVM `-D...` arguments does not make it secret either: the value can still appear in the environment, JVM arguments, or process diagnostics.

### 3.2. Are `-propertyfile` and `<property file="...">` Safe?

Properties files separate configuration from XML, but the file itself **is not encrypted**. If it contains secrets, it must stay outside committed/packaged areas, have restricted permissions, a clear lifecycle, and be provisioned by a secret management system when needed.

Example:

```xml
<!-- Exercise caution if the file contains credentials -->
<property file="private/local-credentials.properties"/>
```

Reading it this way imports the values into Ant's property system. Thereafter any task capable of referencing properties can receive the value. If a logger, task, or debug dump records properties, secrets may be written out as well. When only one release tool needs credentials, let **that tool itself** read from a credential store or restricted file rather than importing all secrets into Ant.

## 4. Secret Sources: Prefer Secret Managers and Short Scopes

A common deployment pattern stores credentials in an organization's secret manager or the CI platform's secret store. An authorized job supplies the secret to the **step that uses it**; prior build/compile/package steps do not need to know the value.

There are two common ways to pass them:

- **Environment variables supplied to the process:** suitable when the target tool supports reading credentials from variables such as `DEPLOY_TOKEN`.
- **Dedicated credential file outside the workspace:** suitable when the tool requires a config file, keystore, or private key. The file must be provisioned by a controlled environment with minimal read permissions.

Both require protecting the execution environment. Environment variables are not encrypted by default; users or processes with sufficient privileges on the same machine can view them. A credential file can also be read if permissions are misconfigured or if it is copied into an artifact. They are **ways to limit secret exposure in source and arguments**, not standalone security solutions for the build machine.

### 4.1. CI Example Supplying Secrets Only in the Publish Step

GitHub Actions syntax example (illustrating a CI environment; Ant does not depend on GitHub Actions):

```yaml
steps:
  - name: Package public files
    run: ant -f build.xml package

  - name: Publish
    env:
      DEPLOY_TOKEN: ${{ secrets.DEPLOY_TOKEN }}
    run: ant -f build.xml publish
```

Here, the `package` step does not receive `DEPLOY_TOKEN`. The `publish` step receives the token in the environment of the process and child processes, if the release tool needs it. Configure runner permissions, secret access, and job/branch authentication according to the CI system's policies.

**Do not assume CI secret masking can block every leak.** Logs can be transformed via encoding, split across lines, written to files, or moved into artifacts before the masking filter operates. Prevention relies primarily on not printing secrets.

### 4.2. Supplying Temporary Environment Variables on a Personal Machine

If the release tool accepts `DEPLOY_TOKEN`, Bash can read a token from the user without placing the value in a shell command line:

```bash
(
    read -r -s -p "Deploy token: " DEPLOY_TOKEN
    printf '\n'
    export DEPLOY_TOKEN
    ant -f build.xml publish
)
```

This is a **Bash** example. `-s` keeps typed characters hidden on the terminal; the subshell `(...)` ensures the environment variable is released from the calling shell when the block finishes. Avoid enabling `set -x` (shell tracing) while preparing/reading credentials; avoid saving tokens to history, logs, or temporary files.

If the organization has a tool to retrieve secrets from a vault, use that tool's authentication workflow and credential issuance mechanism. Do not build a custom password script when the platform already provides a secret manager.

### 4.3. When a Tool Accepts Only a Credential File

Place the file outside the source tree and distribution directory, such as a dedicated path provisioned by CI:

```text
workspace/
  project/
    build.xml
    public-release/
    build/
    dist/

/secure-runtime/credentials/deploy.json  <-- exists only during publish
```

The tool is allowed to read the file directly. Ant only needs to know which tool to run; it does not necessarily have to open or copy that file. On Linux/macOS, restrict read permissions to the job user; on Windows, manage ACLs accordingly.

Do not place credential files inside `src/main/resources`, `WEB-INF`, `META-INF`, Docker build context directories, or any directory that `<copy>`/`<zip>`/`<jar>` tasks might scan automatically.

## 5. Designing an Ant Buildfile That Packages Only Public Data

Let us build a small example readers can use as a template. The source tree contains only resources intended for publication:

```text
safe-ant-release/
├── build.xml
├── public-release/
│   ├── README.txt
│   ├── config/
│   │   └── app.properties       # contains only public values
│   └── assets/
│       └── description.txt
└── dist/                        # created by Ant at runtime
```

Example `public-release/config/app.properties`:

```properties
app.name=sample-service
app.environment=production
app.port=8080
```

This file contains **no** `db.password`, `api.key`, or access keys. Runtime connection passwords and tokens for the application will be supplied at deployment via the runtime system's own mechanism.

Contents of `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="safe-ant-release" default="package" basedir=".">
    <property name="public.dir" location="public-release"/>
    <property name="dist.dir" location="dist"/>

    <target name="package">
        <mkdir dir="${dist.dir}"/>

        <!-- Include only allowed paths in the ZIP -->
        <zip destfile="${dist.dir}/release.zip" whenempty="fail">
            <fileset dir="${public.dir}">
                <include name="README.txt"/>
                <include name="config/app.properties"/>
                <include name="assets/**"/>
            </fileset>
        </zip>
    </target>

    <target name="publish">
        <available file="${dist.dir}/release.zip"
                   property="release.exists"/>
        <fail unless="release.exists"
              message="release.zip is missing; run the package target first"/>

        <!-- Tool is assumed to read DEPLOY_TOKEN from the environment -->
        <exec executable="release-uploader" failonerror="true">
            <arg value="--artifact"/>
            <arg file="${dist.dir}/release.zip"/>
        </exec>
    </target>
</project>
```

Here, `release-uploader` is an **illustrative tool name**, not a built-in Ant command. When applying this in practice, substitute your installed release application and verify that it supports reading credentials from the environment/secret store rather than requiring `--token=...`.

Run in sequence:

```bash
ant -f build.xml package
ant -f build.xml publish
```

The second command works only if `release.zip` already exists, `release-uploader` is available, and the environment has supplied credentials to it. No token is declared in XML or passed in `<exec>` command arguments.

### 5.1. Why Use an Allowlist Instead of Scanning the Entire Project Directory?

Notable difference:

```xml
<!-- Easily pulls sensitive files into the package by mistake -->
<zip destfile="dist/release.zip" basedir="."/>
```

That configuration can pull `.git`, local files, internal scripts, logs, or the newly created ZIP file itself into the archive depending on build layout. Declaring only `excludes="**/*secret*"` is insufficient: you cannot anticipate every sensitive filename.

A safer configuration selects **specific allowed paths** with `<fileset>` as in the example. Treat the `public-release` directory as a place containing only publishable content, and review each pattern when adding files.

An allowlist can still accidentally include secrets inside an allowed file: if `config/app.properties` contains `db.password`, an allowed path still has invalid contents. Therefore, control **both filenames and file contents**.

### 5.2. Do Not Put Secrets in JAR, WAR, ZIP, or Manifests

Locations especially easy to overlook:

| Output | How Secrets Slip In |
|---|---|
| `.jar` / `.war` / `.ear` | Resources in `src/main/resources`, `WEB-INF`, config files, or Java classes containing constants. |
| `.zip` / `.tar` | Overly broad `<fileset>`, staging directories mixing credentials and artifacts. |
| `MANIFEST.MF` | `<manifest>` recording interpolated properties, URLs with credentials, or internal metadata. |
| Variable-substituted templates | `<copy filtering="true">`, `<filterset>`, or `<replace>` inserting passwords/tokens into release files. |
| Source maps and reports | Runtime data, internal URLs, config strings, or logs bundled inside. |
| Containers/images | Credentials sitting in the Docker build context, layers, or environment variables saved in image config. |

Example likely to leak if a property holds a secret:

```xml
<!-- DO NOT follow: secret becomes part of the manifest -->
<jar destfile="dist/app.jar" basedir="build/classes">
    <manifest>
        <attribute name="Deploy-Token" value="${deploy.token}"/>
    </manifest>
</jar>
```

Manifests can be inspected with ordinary tools; signing or compressing a JAR does not make its contents secret. Likewise, base64 encoding and obfuscation do not substitute for keeping credentials out of distribution files.

For applications that need secret information at runtime, configure the **runtime** to fetch credentials from the deployment environment or secret store rather than compiling them into code or bundling them into archives.

## 6. Leak Risks During Token Filtering and Property Interpolation

Ant supports several ways to process text files:

- `<copy filtering="true">` and `<filterset>` to substitute tokens in files.
- `<replace>` to substitute strings.
- `<expandproperties>` and other filters/chains to interpolate values.
- `<echo file="...">` to write content to a file.
- `<propertyfile>` to create or modify properties files.

These tasks are useful for generating configuration, but if inputs contain secrets, the output can become a stored or released artifact.

Unsafe example:

```xml
<!-- DO NOT follow: releasing a file with interpolated tokens -->
<copy file="templates/app.properties"
      tofile="dist/config/app.properties"
      filtering="true">
    <filterset>
        <filter token="API_KEY" value="${api.key}"/>
    </filterset>
</copy>
```

If the template contains `@API_KEY@`, the output file can carry the secret value. Once the file appears in `dist`, another step might upload it to an artifact repository without understanding its contents.

A better pattern uses a public placeholder:

```properties
# File packaged into the release
external.api.key.source=runtime-secret-store
```

This is **directive configuration**, not the API key value. The application or deployment platform must have a corresponding runtime mechanism to read the real key.

If for system compatibility you must generate a file containing credentials, generate it only during the deployment phase in a controlled environment, store it outside the release workspace, set minimal access permissions, avoid caching it, and clean it up per operational policy. Avoid using Ant as a secret relay unnecessarily.

## 7. Preventing Secrets from Entering Ant Logs

A build may contain no passwords in XML yet still leak when debug mode is enabled or when tasks attempt to print values.

Common commands:

```bash
ant -f build.xml package
ant -f build.xml -verbose package
ant -f build.xml -debug package
ant -f build.xml -logfile build.log package
ant -diagnostics
```

`-verbose` and `-debug` are helpful for diagnosing targets, dependencies, and properties, but high verbosity can expose sensitive values or paths in logs depending on tasks/loggers. `ant -diagnostics` outputs substantial environment data; review it before sharing.

**`-logfile` does not redact secret data.** It only redirects logs to a file. `-quiet`/`-silent` is not a reliable security control either; a task, listener, or child application can still write secrets to files, stdout, or stderr.

### 7.1. Patterns to Avoid

```xml
<!-- DO NOT follow when the value is secret -->
<echo message="Deploy token: ${deploy.token}"/>
<echo file="dist/deploy-log.txt" message="${deploy.token}"/>
<echoproperties/>
<fail message="Authentication failed for ${deploy.token}"/>
```

`<echoproperties>` can dump Ant properties en masse, including values pulled from the environment or properties files. If `<property environment="env"/>` is used to import all environment variables into Ant, the scope of data that could be logged grows accordingly.

When reporting errors, log only status:

```xml
<fail message="Publish failed: check uploader exit code and permissions"/>
```

Do not put tokens or URLs carrying credentials into messages for “easier debugging”. If you need to verify whether a secret exists, check the condition **without printing the value**.

### 7.2. Watch Out for Child Processes and Listeners

A target can invoke another tool:

```xml
<exec executable="release-uploader" failonerror="true">
    <arg value="--artifact"/>
    <arg file="dist/release.zip"/>
</exec>
```

Even if Ant does not print the token itself, the `release-uploader` tool might print request headers, authentication URLs, or environment dumps on error. Therefore, inspect the logging behavior of **the invoked tool as well**.

Similarly, `-logger` and `-listener` allow changing how logs are written and adding event collectors. A listener writing every message to another file can create copies of sensitive data. Configuring a new logger does not guarantee redaction unless the implementation has a verified filtering mechanism.

Tasks that capture program output, such as `<exec output="...">`, `<exec outputproperty="...">`, or redirectors, can record stdout/stderr contents or turn output into properties. Do not use them to collect logs containing credentials into distribution files or diagnostic records.

### 7.3. Shell Tracing and CI Logs

Some leaks happen before Ant even starts:

```bash
# Risky if the script enables tracing and builds a command with a secret
set -x
ant -Ddeploy.token="$DEPLOY_TOKEN" publish
```

When shell tracing is on, the command line after variable expansion can be written to logs. Regardless of whether tracing is enabled, passing a secret via `-D...` still places it in the Ant process arguments.

In CI, avoid printing all environment variables with diagnostic commands like `env`, `printenv`, or dumping full configurations once secrets have been injected. CI log storage must have appropriate access policies and retention periods, but log access control does not compensate for putting tokens into logs.

## 8. Inspecting Distribution Packages Before Release

A packaging step completing successfully only proves Ant produced an artifact. It does not prove the artifact carries no credentials.

You can list files inside a ZIP/JAR using the Java JDK command:

```bash
jar tf dist/release.zip
```

With the example in section 5, the expected listing contains only allowed paths such as `README.txt`, `config/app.properties`, and `assets/description.txt` (possibly alongside directory entries). If `.env`, `credentials.json`, private keys, or logs appear, halt the release and review the `fileset`s/tasks producing the artifact.

You must also inspect the **contents** of packaged files, because a secret can hide under a completely ordinary filename. An organization-approved secret scanner can be applied during artifact inspection, running on extracted ZIP/JAR contents inside a protected temporary area. Configure scan results to report only **pass/fail, location, and issue type**, avoiding printing real secret values in verification logs.

### 8.1. Allowlists vs. Denylists

The two measures serve different roles:

- **Allowlist:** include only permitted files or file groups in the archive; this is the foundational choice.
- **Denylist/gate:** additionally block known bad patterns such as `.env`, `*secret*`, or `credentials*`; useful as an extra defense layer, though not exhaustive.

Example Ant condition blocking suspiciously named files in a **defined staging directory**:

```xml
<fail message="Sensitive file found in staging directory">
    <condition>
        <resourcecount when="greater" count="0">
            <fileset dir="build/staging">
                <include name="**/*.env"/>
                <include name="**/*secret*"/>
                <include name="**/*credential*"/>
            </fileset>
        </resourcecount>
    </condition>
</fail>
```

This pattern fits when your target actually creates `build/staging` and you want an extra gate; the directory must exist at execution time. A differently named file can still hold secrets, so the example **does not replace** input restriction and content scanning.

### 8.2. Checking Secondary Artifacts

Beyond the final ZIP/JAR, inspect:

- Temporary build directories and staging directories.
- Test result XML/HTML, coverage reports, and test logs.
- CI caches, artifacts uploaded automatically even when a job fails.
- Docker build contexts and created layers/images if Ant invokes container tools.
- Generated source files, manifests, bundled resources, and metadata files.
- Log files generated by `-logfile`, `<record>`, or release tools.

If a workflow reuses the same directory for build, staging, and dist, stale files from earlier runs can slip into outputs. Clear directory separation and allowlist file selection help reduce this risk.

## 9. Separating Build, Package, and Publish Targets

A secure build typically has this structure:

```text
compile  -->  package  -->  verify artifact
                             |
                             v
                      publish (with credentials)
```

In the section 5 example, `package` and `publish` are two independent targets. The publish step checks that the artifact exists before calling the upload tool. In CI, you can run `package` without secrets, inspect the ZIP, and then supply secrets to a separate `publish` step.

Benefits:

1. **Short secret lifetime:** compile/test/package steps usually do not need access to release credentials.
2. **Reduced exposure scope:** packaging scripts and tasks never see secrets they do not need.
3. **Easier verification:** artifacts can be verified before upload.
4. **Easier authorization:** only approved jobs or steps have release privileges.

However, separating targets is meaningful only if the CI mechanism genuinely scopes secrets per step and workspaces/runners are protected. If a token is placed in the entire job's environment from the start, the goal of reducing access scope is defeated.

If the JAR needs signing before publishing, add a separate signing step that receives the private key from a protected system. The private key must not be packaged alongside the signed JAR; signing should produce only the signature and necessary public metadata.

## 10. Do Not Rely on `.gitignore` as the Sole Protection

Some projects add entries like:

```gitignore
.env
*.secret
local-credentials.properties
dist/
build/
```

These patterns reduce the risk of **accidentally** adding new files to Git. However, `.gitignore` does not prevent:

- Already-tracked Git files from continuing to appear in commits.
- Files from being copied or zipped into a ZIP by Ant tasks.
- Tokens from being printed on terminals/logs or appearing in CI invocations.
- Artifacts/caches from being uploaded outside Git.
- Previously committed secrets from remaining in repository history.

If you need to store a sample config file, create a **secret-free** template such as `credentials.example.properties` describing only field names or placeholders. The real file must be provisioned in a secure environment and kept outside distributed files.

Keeping secrets out of Git must be done by design from the start, rather than merely adding `.gitignore` after sensitive data has already been committed.

## 11. Distinguishing Secret Values from Loggable Metadata

Not all information related to a release step must be hidden. Logs still need enough data for diagnostics.

| Should Log | Should Not Log |
|---|---|
| Running target, tool name, exit code | Passwords, API tokens, private keys |
| Application version, public commit ID per policy | URLs with embedded credentials or query tokens |
| Permitted artifact repository name | `Authorization` headers or auth cookies |
| Packaged file count, artifact size | Full environment variables or all Ant properties |
| Messages like `credentials unavailable` or `authentication failed` | Credential values used or strings encoded from credentials |
| Job ID and appropriate execution timestamp | Credential file contents and unnecessary personal paths |

Instead of:

```text
Upload failed with token eyJ... to https://user:password@example.invalid
```

log:

```text
Publish failed: uploader exited with code 1.
Target: publish
Artifact: dist/release.zip
Credential source: CI environment
Check repository permissions and uploader diagnostics.
```

Logging the provisioning source by **category** (“CI environment”, “credential file”, “vault”) is usually enough for operators to understand the data flow. There is no need to log actual secret names, sensitive internal paths, or variable values.

## 12. Responding When Secret Exposure Is Suspected

If a token is discovered in `build.xml`, logs, a ZIP, or Git history, do not just delete the line in the current file and continue using the old token.

Appropriate remediation workflow:

1. **Stop using and revoke or rotate the credential** via the official issuing system. If the token reached a public repository, treat it as compromised.
2. **Determine scope:** which commits, artifacts, job logs, and caches contained the secret, and who could access them.
3. **Clean up distributed copies:** remove artifacts/logs/caches per organizational procedure and review repository history when needed. Overwriting a local file does not delete already-downloaded copies.
4. **Identify the leak path:** property in buildfile, `-D`, echo/debug, filtering, overly broad fileset, or an external tool printing credentials.
5. **Change the build flow:** move secrets to an authorized step, restrict packaging with an allowlist, and add artifact/log checks.
6. **Record the incident without including the secret value:** report affected system name, impact, timestamp, actions taken, and new token status.

If a secret was ever committed, removing the line in a new commit **does not erase Git history**. Rewriting history is a coordinated change affecting colleagues and CI systems; execute it according to organizational procedures. Prioritize immediate credential revocation because it is impossible to guarantee all historical copies have vanished.

## 13. Common Mistakes in Ant

| Symptom | Why It Is Dangerous | Remediation |
|---|---|---|
| Putting `password=value` in `build.xml` | Secret becomes source code and can enter Git history | Use a secret manager; do not put values in Ant XML |
| Passing `-Dtoken=...` | Value can appear in process arguments, shell history, and logs | Have target tool read credentials from environment/credential store |
| Using `<property environment="env"/>` then `<echoproperties>` | Many environment variables may be printed | Do not dump properties; process only minimal required data |
| Running `-debug` on a credentialed job and publishing logs | Debug/tasks may record sensitive details | Do not print secrets at source; restrict logs and access |
| Packaging with `<fileset dir=".">` or zipping the whole project | Local files, secrets, and logs can enter the archive | Use a public directory and file allowlist |
| `<copy filtering="true">` substituting secrets into config | Credentials end up inside distribution outputs | Generate only public config; supply secrets at runtime |
| Using `-logfile` and assuming it is safe | Log file still holds everything written verbatim | Design logs without secrets and control access to log files |
| Putting secrets into the entire pipeline's environment | Every step on the same runner can read credentials | Scope by step, role, and needed duration |
| Relying only on `.gitignore` | Does not protect tracked files, artifacts, or logs | Audit Git, staging, dist, cache, and logs |
| Checking only filenames in JAR/ZIP | Tokens can sit inside harmlessly named files | Scan artifact contents with a trusted tool |

### About Logger or CI “Secret Masking” Features

Some CI platforms support masking, yet masking should not be treated as the sole security boundary. It may fail to recognize encoded variants, secrets split into segments, or data written to files rather than stdout. With Ant, there is no universal guarantee that every `BuildLogger`, `BuildListener`, and custom task knows how to mask credentials.

Control data right where tasks accept inputs and produce outputs, and use CI masking as an additional defensive layer.

## 14. Practice Scenario: Publishing a ZIP Without Putting Tokens in the Build

Suppose a project needs to publish `release.zip` to a repository requiring authentication.

**Unsafe scenario:**

```xml
<project name="unsafe">
    <property name="token" value="ABC-SECRET"/>
    <target name="publish">
        <zip destfile="dist/release.zip" basedir="."/>
        <exec executable="release-uploader">
            <arg value="--token"/>
            <arg value="${token}"/>
            <arg value="dist/release.zip"/>
        </exec>
    </target>
</project>
```

Problems: the token sits in XML, is passed as an argument, and the ZIP can pick up the XML file or other sensitive files.

**Recommended design:** use `build.xml` from section 5 and CI organization as in section 4.1.

- `ant package` takes only `public-release/README.txt`, `public-release/config/app.properties`, and `public-release/assets/**`.
- Inspect `dist/release.zip` contents and confirm there are no credentials, logs, or internal files.
- Only at the `ant publish` step does CI supply `DEPLOY_TOKEN` to `release-uploader`.
- The upload tool reads credentials from the environment and writes no tokens to stdout, stderr, or other logs.
- Publish failure is represented by a non-zero exit code; Ant's `failonerror="true"` turns that failure into a build error without printing the token.

In this scenario, someone permitted to inspect source and ZIP artifacts without holding publish credentials can verify release contents without seeing the token.

### Self-Check Exercise

Create the `safe-ant-release` tree as in section 5, place `build.xml` and the three public files with dummy content, then run:

```bash
ant -f build.xml package
jar tf dist/release.zip
```

Observe the allowed file list. Then try placing a `private.env` file next to `build.xml` **without putting real secret values in the file**; re-run `package` and observe that the allowlist excludes it from the ZIP.

For the `publish` step, run it only when you have a real release tool supporting environment variables and permission to use the target artifact repository. The name `release-uploader` in the example is solely illustrative.

## 15. References

- [Apache Ant Manual — Properties](https://ant.apache.org/manual/properties.html): property behavior and value interpolation.
- [Apache Ant Manual — Property Task](https://ant.apache.org/manual/Tasks/property.html): loading properties from files or the environment.
- [Apache Ant Manual — Exec Task](https://ant.apache.org/manual/Tasks/exec.html): running external tools, passing arguments and environment.
- [Apache Ant Manual — Copy Task](https://ant.apache.org/manual/Tasks/copy.html): copying, filtering, and conditions affecting output content.
- [Apache Ant Manual — Zip Task](https://ant.apache.org/manual/Tasks/zip.html): selecting files included in artifacts.
- [Apache Ant Manual — EchoProperties Task](https://ant.apache.org/manual/Tasks/echoproperties.html): why caution is needed when exporting all properties.
- [Apache Ant Manual — Running Ant](https://ant.apache.org/manual/running.html): `-D`, `-verbose`, `-debug`, `-logfile`, and `-diagnostics`.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): principles for secret management, access control, rotation, and lifecycle.
- [GitHub Actions — Using secrets in GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions): example of supplying secrets via CI step environments.

A secure Ant workflow does not need to teach the buildfile how to “keep password values secret.” **The buildfile only describes the work; the authorized environment supplies secrets to the exact step that genuinely needs them.** Combining that with packaging allowlists and a rule against printing credentials in logs prevents the three most common leak paths: build sources, distribution files, and logs.
