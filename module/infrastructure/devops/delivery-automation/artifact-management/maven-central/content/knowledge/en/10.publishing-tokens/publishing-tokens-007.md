# Preventing Tokens from Appearing in Logs, Diagnostic Commands, and Artifact Packages

A Maven Central publishing token allows an automated workflow to upload deployment bundles to the Central Publisher Portal. If a token appears in CI logs, shell history, command-line arguments, or packaged files, anyone permitted to read that data can use the token to perform publishing actions within the granted account scope. Masking the token in the log UI is insufficient to protect it if the raw value is still written to files, caches, process arguments, or artifacts.

In the **Publishing Tokens** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson focuses on protecting tokens throughout the entire build and release lifecycle: token creation, supplying to Maven/Gradle, running CI, diagnosing errors, creating bundles, and handling suspected leaks. The goal is for pipelines to publish JVM libraries without putting credentials into output data or places readable by people without release duties.

## 1. What Is a Publishing Token and What Needs Protection?

The Central Publisher Portal requires a **user token** to publish artifacts. When creating a token, the publisher sets a display name and expiration; the Portal displays the credentials inside the token creation dialog. After closing the dialog, the same credential set cannot be viewed again; if lost, a replacement token must be generated. The token set includes username and password details used for Portal authentication. Both values must be treated as secrets. See [Sonatype's guide to generating a Portal token](https://central.sonatype.org/publish/generate-portal-token/).

Do not confuse publishing tokens with the following components:

| Component | Purpose | Allowed to Be Published in POM/JAR? |
| --- | --- | --- |
| Central Portal user token | Authenticating the publisher when uploading bundles | No |
| PGP private key/passphrase | Signing artifacts and metadata | No |
| PGP public key/fingerprint | Allowing others to verify signatures | Can be published per verification workflow |
| GAV and namespace | Identifying the artifact and publisher scope | Yes |
| DNS verification key | Proving domain control during namespace verification | Do not put in build/publish credentials; used only for verification requests |
| Deployment ID | Identifying a single upload in the Portal | Typically not a credential; still manage as operational info |

A token is an **action-granting secret**. If a token leaks, someone else can attempt to authenticate and upload to namespaces that account/token is permitted to use. A Verified namespace, PGP signature, or checksum does not render a leaked token harmless.

## 2. Places Where Tokens Can Leak

A token can pass through many layers from secret retrieval until the job finishes. You must control the entire path, not just one config file.

| Surface | Common Leak Vector | Example |
| --- | --- | --- |
| Shell history | Typing values directly into commands | `mvn -Dtoken=... deploy` |
| Process arguments | Passing secrets via `-D`, `-P`, `--password`, `-u`, or command-line headers | `curl -H "Authorization: Bearer ..."` |
| Logs/console | Printing environment variables, settings files, or request headers | `echo $CENTRAL_TOKEN`, `env`, `mvn -X` |
| Debug/build scan logs | Tools or plugins logging config details, requests, and environment | Gradle `--debug` |
| Config files | Committing `settings.xml`, `gradle.properties`, or `.env` with real values | Files inside the repository |
| Caches/daemons | Tasks capturing tokens into Configuration Cache or shared daemons | Task property holding token value |
| Artifacts/bundles | Accidentally packaging settings, logs, `.env`, caches, or temp scripts | JAR, ZIP, distribution |
| CI artifacts | Uploading the entire workspace, `target`, `build`, home directory, or diagnostic archives | Workflow artifacts |
| Observability systems | Sending headers, environment, or exception context to centralized logs | Build scans, APM, telemetry |

Distinguish **display masking** from **removing sensitive data**. CI may replace a secret string with `***` in logs, yet the value may still exist in process lists, artifact files, caches, third-party plugin logs, or transformed data. CI platforms typically recognize only the exact registered secret string; encoded, split, or prefixed/suffixed strings may not be automatically masked.

## 3. Creating Tokens and Managing Lifecycle

### 3.1. Creating a Token in Central Portal

Current procedure:

1. Sign in to the Central Publisher Portal.
2. Open the user token management page at `https://central.sonatype.com/usertoken`.
3. Select **Generate User Token**.
4. Set a display name to identify usage purpose, for example `release-ci-production`.
5. Choose an expiration aligned with organizational policy.
6. Save the credential pair directly into an approved secrets manager.
7. Close the dialog once safe storage is confirmed.

Do not take screenshots of tokens, paste into issues, chat, plain email, README files, or write into unprotected notes. If you closed the dialog before saving, create a replacement token following the Portal workflow; do not search logs for old tokens or try to recover from command history.

### 3.2. Least Privilege and Expiration

- Create dedicated tokens per managed release environment; avoid sharing one personal token across multiple projects and people.
- Name tokens tied to workflow/environment for easy identification during audits.
- Choose the shortest lifetime that your release schedule and renewal workflow can accommodate.
- Grant secrets only to release jobs running from protected tags/branches and controlled CI environments.
- Restrict who can view, rotate, or use secrets in CI.
- Schedule checks for expiring tokens; test renewal in a controlled environment before the current token expires.

Token expiration limits the window of misuse if lost. It does not replace revoking the token during an incident or removing secrets from copied locations.

## 4. Supplying Tokens to Maven Without Writing Them in the POM

Central Publishing Maven Plugin uses a `publishingServerId` to fetch credentials from `settings.xml`. The server ID in settings must match the ID configured in the plugin. Sonatype instructs placing the token username/password in the `servers` section of Maven settings, never in the POM. See [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### 4.1. Plugin Configuration in the POM

Example plugin section (version is illustrative per current Sonatype docs; pin and upgrade under control):

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.sonatype.central</groupId>
            <artifactId>central-publishing-maven-plugin</artifactId>
            <version>0.12.0</version>
            <extensions>true</extensions>
            <configuration>
                <publishingServerId>central</publishingServerId>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

The POM contains only the ID `central`, not the token username/password. The POM is distributed alongside artifacts; any secret written here can enter the source repository, published POM, caches, and bundles.

### 4.2. Configuring User-Level `settings.xml`

Create or configure the Maven settings file at the user-level location, typically `~/.m2/settings.xml`. You can reference environment variables using Maven-supported syntax:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
~~~

The strings `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD` are environment variable names, not sample tokens. The CI secret store supplies values to the Maven process when running the release job. The settings file contains only environment variable references; never insert real values into XML.

Example publish command without passing secrets on the command line:

~~~bash
mvn -B -ntp deploy
~~~

Maven looks up the server with ID `central` from user settings and uses the credentials when the plugin needs to upload. The command does not need `-Dusername=...`, `-Dpassword=...`, or `-Dtoken=...`.

**Note on location:** do not put user settings in a directory that gets packaged or uploaded as a CI artifact. On runners, use an isolated home directory, restrict file read permissions, and clean up temporary files after the job. If a pipeline generates settings dynamically, write XML containing only `${env...}` placeholders; never expand secrets into file contents via `echo`/`Write-Output`.

### 4.3. Why Not Rely Solely on Maven Password Encryption?

Maven has a password encryption mechanism in settings. However, Apache documentation states explicitly that Maven 3.x's encryption mechanism is at the **obfuscation** level and does not resist someone deliberately accessing the encrypted data and master file. It does not replace a secret manager or proper file permissions. If using Maven 3, treat settings and settings-security files as sensitive data; prefer CI secret stores. See [Apache Maven — Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html).

Maven settings also support environment variable interpolation. There is no need to pass a real password to `mvn --encrypt-password <secret>`; doing so can leave the value in shell history or process arguments. If local encryption is strictly required, read the guide for your exact Maven version and enter it via the supported interactive method, never passing secrets directly as arguments.

## 5. Supplying Tokens to Gradle Properly

Current Sonatype documentation states **there is no official Gradle plugin** for Central Publisher Portal; there are community plugins such as JReleaser and other options. Therefore, exact credential configuration depends on the publisher plugin chosen by the project. Do not copy property names or DSL from one plugin to another. See [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/).

Regardless of the plugin used, the following principles apply:

- Retrieve values from the CI secret store or an appropriate credential store.
- Use `providers.environmentVariable()` or credential APIs supported by the plugin/Gradle to read values lazily.
- Never hardcode tokens in `build.gradle(.kts)`, `settings.gradle(.kts)`, or version catalogs.
- Never pass tokens via `-P`, `-D`, or task arguments.
- Never print environment variables, tokens, Authorization headers, or objects holding credentials.
- Do not read secrets during the configuration phase and store raw strings in task fields when Provider/lazy properties can be used.

Example of reading environment variables in Kotlin DSL:

~~~kotlin
val centralTokenUsername =
    providers.environmentVariable("CENTRAL_TOKEN_USERNAME")

val centralTokenPassword =
    providers.environmentVariable("CENTRAL_TOKEN_PASSWORD")
~~~

These are only two Providers, not a complete configuration for a specific publisher plugin. Map them to the exact credential properties per your chosen plugin's documentation. Do not call `get()` eagerly during configuration and assign secret strings directly into task state.

A standard Maven repository example in Gradle may use `PasswordCredentials` or `HttpHeaderCredentials` depending on the protocol. That configuration **does not turn `maven-publish` into a Central Portal publisher**; it only illustrates how Gradle supplies credentials to a protected repository. Use the specific Central Portal plugin instructions for publishing operations.

### 5.1. Protecting Gradle User Home and Configuration Cache

Gradle may store `gradle.properties` in the project or Gradle User Home. Token contents in these files are plain text to processes/users with read permissions. Never commit project-level `gradle.properties` containing secrets. If using local files, restrict read permissions; on POSIX, for example `chmod 600` for files and `chmod 700` for the appropriate home directory.

Gradle Configuration Cache encrypts data on disk, yet if build code reads a secret value eagerly and retains it in task state, the plaintext value can still be stored inside the encrypted cache. Gradle recommends using Provider/lazy wiring and restricting read access to the cache and encryption key. The Gradle Daemon is a long-lived JVM process that can hold data in memory after a build; CI runners should use a separate Gradle User Home per job or avoid reusing daemons across trust boundaries. See [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html) and [Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html).

## 6. Providing Secrets in CI Scoped to the Exact Job

Secrets should be provided only to the step that actually needs to publish. Do not place tokens at the workflow level or across the entire job if checkout, test, lint, and packaging steps do not need access to them.

The GitHub Actions example below illustrates the structure for a Maven job. Secrets named `CENTRAL_TOKEN_USERNAME` and `CENTRAL_TOKEN_PASSWORD` must be created in the `maven-central-release` GitHub Environment. The settings file contains only environment variable references, never secret values:

~~~yaml
name: Publish to Maven Central

on:
  push:
    tags:
      - "v*"

jobs:
  publish:
    runs-on: ubuntu-latest
    environment: maven-central-release
    permissions:
      contents: read

    steps:
      - uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Configure Maven settings
        shell: bash
        run: |
          install -d -m 700 "$HOME/.m2"
          cat > "$HOME/.m2/settings.xml" <<'EOF'
          <settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
            <servers>
              <server>
                <id>central</id>
                <username>${env.CENTRAL_TOKEN_USERNAME}</username>
                <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
              </server>
            </servers>
          </settings>
          EOF
          chmod 600 "$HOME/.m2/settings.xml"

      - name: Publish
        shell: bash
        env:
          CENTRAL_TOKEN_USERNAME: ${{ secrets.CENTRAL_TOKEN_USERNAME }}
          CENTRAL_TOKEN_PASSWORD: ${{ secrets.CENTRAL_TOKEN_PASSWORD }}
        run: mvn -B -ntp deploy

      - name: Remove temporary Maven settings
        if: always()
        shell: bash
        run: rm -f "$HOME/.m2/settings.xml"
~~~

This is an illustrative example; before using, pin actions by organization-approved SHA and enforce appropriate tag/environment protection rules. You can combine creating settings and publishing into a single step with tighter secret scope if CI policy supports it. Crucially, do not print the settings file, do not use `set -x`, and do not upload the home directory or `.m2` as artifacts.

CI principles:

- Only release jobs from protected tags/branches receive publish secrets.
- Pull requests from forks and untrusted workflows must not receive publishing tokens.
- Use environment protection/reviewers if the CI platform supports them.
- Provide tokens at the publish step, not to jobs running tests on external code.
- Never cache directories containing settings, `gradle.properties`, secret files, or publisher configs with credentials.
- Never upload debug logs, workspace snapshots, or home directories when the job ends.

GitHub Actions has redaction for registered secrets, yet documentation also recommends avoiding passing secrets via command-line and warns redaction does not cover every data form. If you need to mask another sensitive value not declared as a GitHub Secret, `::add-mask::` must be called before the value appears in logs. Never treat masking as an excuse to print secrets. See [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).

## 7. Diagnostic Commands That Must Not Expose Tokens

When publishing fails, a common reflex is to turn on verbose logs, print the environment, or display settings. That is when tokens leak most easily.

### 7.1. Actions to Avoid

| Action | Risk |
| --- | --- |
| `mvn -Dcentral.password=... deploy` | Secret appears in history, process arguments, and possibly logs |
| `./gradlew -PcentralToken=... publish` | Secret is in command-line arguments |
| `curl -H "Authorization: Bearer ..." --verbose ...` | Authorization header may be printed to console/logs |
| `echo "$CENTRAL_TOKEN"` or `printenv` | Prints secret directly or dumps entire environment |
| `cat ~/.m2/settings.xml` / `Get-Content settings.xml` | Displays credentials or sensitive configuration |
| `set -x`, PowerShell transcript, or command tracing | Can record commands with expanded variables |
| `./gradlew --debug` | Gradle warns DEBUG may expose environment variables and repository credentials |
| `mvn -X` while secrets are present | Increases amount of config/transport details requiring review before sharing |
| Uploading entire log/build directory for support | May include settings, caches, request headers, or temp files |

Gradle states explicitly that DEBUG logs can contain environment variables, private repository credentials, and publishing credentials; CI redaction is not absolute. Therefore, do not enable `--debug` on public jobs or jobs with publish permissions just to try your luck. See [Gradle — Logging Sensitive Information](https://docs.gradle.org/current/userguide/logging.html).

### 7.2. Safer Ways to Diagnose

1. Start with default logs or `INFO` level if needed; do not enable DEBUG before assessing risk.
2. Inspect HTTP error codes, deployment IDs, server IDs, and task names without printing credential values.
3. Verify environment variables exist using boolean/length checks if policy allows; never print values or partial tokens to "see if it looks right".
4. Verify `publishingServerId` matches `<server><id>` in Maven settings.
5. Verify the secret is supplied to the exact job/environment, is unexpired, and is non-empty; check in the secret store UI rather than printing to console.
6. If sending logs to someone else, create a redacted copy removing Authorization headers, token username/password, URLs with credentials, environment dumps, and config files.
7. Use the deployment ID or error messages returned by the Portal to check status, without needing to share tokens.

Do not run checks like `echo $TOKEN | wc -c` on public logs if unnecessary; even length can be details that should not be publicized. A presence check like `test -n "$CENTRAL_TOKEN_PASSWORD"` returns only a boolean outcome and is safer, though shell tracing must still be avoided.

## 8. Preventing Tokens from Entering Artifact Packages and Distribution Files

A Maven Central bundle typically contains the POM, JAR, sources/Javadoc, and signatures/checksums. Publishing tokens are not part of the bundle. They only need to exist in the upload process's environment.

Configuration mistakes that can put secrets into artifacts:

- Putting `settings.xml`, `.env`, `gradle.properties`, or config files with tokens inside `src/main/resources`.
- Using `maven-resources-plugin`, assembly, shade, or Copy tasks that sweep the entire workspace instead of selecting exact files.
- Creating `release.properties`, `debug.txt`, `env.txt`, or request dumps in `target/` or `build/`, then packaging that directory.
- Including `~/.m2`, `~/.gradle`, caches, logs, or home directories in CI artifacts.
- Packaging settings or tokens inside a Docker image layer, build context, or distribution ZIP.
- Writing credentials into the generated POM, Gradle Module Metadata, manifest, build-info, or publication metadata.

### 8.1. Keeping Secrets Outside the Staging Area

Keep credentials in a secret store, job environment, or user-level settings outside the project. The Maven Central plugin has a staging/output directory for building the bundle; that config should contain only expected artifacts. Never place settings files or `.env` inside the staging directory.

With Gradle, include only distributable files in `jar`, `sourcesJar`, `javadocJar`, `distribution`, or publications. Never use `from(projectDir)` or copy the entire project directory uncontrollably.

### 8.2. Inspecting Contents Before Uploading

Before uploading, inspect the file list inside the bundle:

~~~bash
jar tf target/vector-core-1.2.0.jar
unzip -l target/central-bundle.zip
~~~

These commands list contents for review. Look for filenames that should never appear, such as:

~~~text
settings.xml
gradle.properties
.env
*.log
*.dump
*.tmp
credentials*
secrets*
~~~

Filenames are only an initial indicator; a secret can be written into an ordinary-looking file like `application.properties`, `pom.xml`, or `META-INF/MANIFEST.MF`. Run an organization-approved secret-scanning tool over sources, staging directories, and bundles before uploading. Configure the scanner to report filenames/locations with masked values, never printing full tokens. Never pass real token values as arguments to `grep` or scan commands if doing so puts them in process lists or logs.

After creating the bundle, upload only when:

- No unexpected settings/credential files are present.
- No tokens, Authorization headers, or environment data appear in POM, manifest, resources, or metadata.
- Logs are not packaged into artifacts.
- File list matches expected release components.
- The secret scanner detects no sensitive values.

## 9. Special Notes When Calling the Publisher API Directly

The Central Publisher API authenticates using a user token. API documentation describes joining username and password and Base64-encoding them to form the value used in the Authorization header. **Base64 is only encoding, not security encryption**; anyone obtaining the encoded string can decode the original credential pair. See [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

Therefore:

- Never put real `Bearer ...` strings in shell commands or script files.
- Never use `curl --verbose` when requests contain an Authorization header.
- Never log HTTP request headers or configure HTTP clients in wire/debug logging mode.
- Never store Base64 strings in POMs, `gradle.properties`, artifact files, or workflow outputs.
- Read tokens from the secret store/environment into the HTTP client in-process, configure loggers to strip Authorization headers, and log only status/deployment IDs.
- If using a wrapper script, review it to ensure the script never echoes commands or prints headers on failure.

API documentation may use `curl` examples to explain the protocol; when applying to CI, replace them with secure secret injection and disable header logging. Never copy literal illustrative commands containing tokens into terminal history.

## 10. Handling a Leaked Token

When a token is suspected of appearing in logs, command history, artifacts, or caches, treat it as a credential incident. Deleting log lines or exposed files does not invalidate the old token.

Response procedure:

1. **Stop using the suspected exposed token.** Pause publish jobs if needed to prevent continued usage.
2. **Revoke/disable the token using Central Portal management features** or contact Central Support if direct revocation is unavailable. Do not wait to confirm whether someone has used it yet.
3. **Create a replacement token** with required display name, expiration, and permissions; store directly in the secret manager.
4. **Update the CI secret store** and confirm publish jobs use the new token. Never paste the new token into issues or logs to test.
5. **Audit traces:** workflow logs, available audit trails, deployment history, artifact storage, build scans, caches, shell history, and related backups.
6. **Handle exposed copies:** restrict access/delete logs or artifacts per retention policy, notify system owners, and record impact scope.
7. **Re-verify the pipeline:** run secret-free checks, review artifacts and logs after token replacement.
8. **Document the incident:** discovery timestamp, leak location, affected token by identifier name (never record value), revocation action, and verification results.

If a token was included in an artifact already uploaded to Central, handle both the credential and the artifact per Central support/policy processes; do not assume a published release can be edited or overwritten. An exposed token must be replaced even if the artifact is later removed from other storage.

## 11. Checklist for Protecting Tokens in Pipelines

**Before issuing a token**

- [ ] Token created from Central Portal with appropriate name and expiration.
- [ ] Token stored directly in a secret manager.
- [ ] Token not saved in tickets, chat, plain email, or repository files.
- [ ] Secret read permissions granted only to required people and workflows.

**Before running publish**

- [ ] Job runs only from protected release tags/branches.
- [ ] Secret granted only to the publish step.
- [ ] Maven uses user-level `settings.xml` and `publishingServerId` matches the server ID.
- [ ] Gradle uses the chosen publisher plugin's credential API and Provider/lazy access.
- [ ] Token not passed via `-D`, `-P`, `--password`, or HTTP headers on the command line.
- [ ] `set -x`, `mvn -X`, Gradle `--debug`, or HTTP wire logging not enabled with secrets present.
- [ ] No steps print environment variables, settings, or credentials.

**Before uploading the bundle**

- [ ] Token kept outside staging and artifact directories.
- [ ] POM, JAR, sources/Javadoc, manifest, and metadata contain no tokens.
- [ ] `.env`, `settings.xml`, `gradle.properties`, logs, caches, or dumps are not packaged.
- [ ] Secret scanner checked sources and bundle; report displays no secret values.
- [ ] Only reviewed artifacts/logs saved to CI artifacts.

**After release**

- [ ] Logs and artifacts retained per retention policy.
- [ ] Tokens not saved in shared caches or outputs.
- [ ] Token has an expiration/replacement plan.
- [ ] Revocation and secret update workflow is well understood by the release team.

## 12. Hands-On Exercise and Self-Check Questions

**Exercise.** A team has a Maven project using `central-publishing-maven-plugin`. Their current pipeline invokes:

~~~bash
mvn deploy -Dcentral.username=USERNAME -Dcentral.password=PASSWORD -X
~~~

The `PASSWORD` value is replaced with the real token in CI. The job then uploads the entire `target/` directory as an artifact for archiving.

Fix the design:

1. Move credentials into user-level `settings.xml` with `<server><id>central</id>...`.
2. Use environment variable names in settings instead of inserting tokens into XML.
3. Store both variables in the CI secret store and grant them only to the publish step.
4. Remove `-D` flags containing credentials and remove `-X`.
5. Limit artifact uploads to reviewed reports only, never uploading the entire staging/log/settings directory.
6. List bundle contents and run a secret scan before uploading.
7. Describe how to revoke and replace the token if an old log already contained the real value.

**Question 1.** Why should Central tokens not be passed via `-Dtoken=...` or `-Ptoken=...`?

**Answer:** Values can appear in shell history, process arguments, logs, and diagnostic data. Use a secret store/environment and the appropriate Maven/Gradle credential API.

**Question 2.** CI automatically masks secrets. Can you enable Gradle `--debug` and print the environment to diagnose?

**Answer:** No. Gradle warns DEBUG can expose environment variables and repository credentials; masking does not guarantee hiding every data form or secret variant.

**Question 3.** The token is stored in `~/.m2/settings.xml`, so can it end up in a JAR?

**Answer:** Not automatically, because user settings sit outside the project. However, if a pipeline copies the home directory, stages the wrong file, or uses a settings path inside the project and packages the whole workspace, the token can leak into artifacts. Keep settings outside staging and inspect the bundle.

**Question 4.** Does Base64-encoding the username/password pair into a Bearer token make it safe to log?

**Answer:** No. Base64 only changes representation, not encryption; anyone with that string can decode credentials. Never log the Authorization header.

**Question 5.** The POM has no token, yet `central-bundle.zip` contains a `settings.xml` file. Can the release be considered safe?

**Answer:** No. The bundle is published data that can be shared and archived; inspect settings files and any sensitive content before uploading. If it contains credentials, halt upload and handle the token as exposed.

**Question 6.** Once a token has appeared in public logs, is deleting the logs enough?

**Answer:** No. The token may have been copied or cached. You must revoke/disable the token, generate a replacement token, update the secret store, audit copies and deployment history, and re-verify the pipeline.

---

## Official References

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Publishing by Using a Gradle Plugin](https://central.sonatype.org/publish/publish-portal-gradle/)
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)
- [Apache Maven — Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html)
- [Gradle — Logging and Output](https://docs.gradle.org/current/userguide/logging.html)
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html)
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html)
- [GitHub Actions — Using secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)

**Application principle:** Tokens should exist only in the secret store and the publish process that needs them. Never place values on the command line, in logs, build scans, committed config files, or release bundles. Scope secrets narrowly to the publish job, inspect artifacts before uploading, and replace tokens immediately upon suspected exposure.
