# Preparing a Reproducible Example and Redacted Logs

When encountering an error while building, signing, or releasing a JVM library to Maven Central, a single message such as HTTP 401, Non-resolvable parent POM, or deployment FAILED is usually not enough to pinpoint the cause. Investigators need to know which command ran, in which directory, with which tool versions, which request failed, and the deployment state at that time.

A good incident report enables others to reproduce the issue with a small, verifiable example without exposing credentials. The goal is to **preserve necessary technical evidence, strip secrets before sharing, and avoid repeating side-effecting publish actions solely to capture more logs**.

## 1. What Must a Reproducible Example Answer?

A useful reproduction answers six questions:

1. **What happened?** Describe the actual behavior and expected result.
2. **Where did it occur?** Maven or Gradle, which module, which task/goal, which repository/endpoint.
3. **When did it occur?** Timestamp with timezone, CI run, deployment ID, or request ID.
4. **What conditions triggered the error?** Commit, GAV, tool versions, relevant configuration, and the step preceding the error.
5. **How can it be reproduced?** Minimal command, required inputs, and observed result.
6. **What evidence confirms it?** Stack trace, redacted HTTP status/body, dependency tree, Validation Results, or checksums.

There is no need to send the entire repository or the runner's entire home directory. A reproduction should contain the smallest subset sufficient to trigger the failure.

## 2. Classifying the Error Before Collecting Logs

Identify which category the error belongs to in order to pick the right evidence:

| Category | Examples | Priority evidence |
| --- | --- | --- |
| Build/model | Invalid POM, unresolvable parent, failing plugin goal | Build command, stack trace, reviewed effective POM, dependency tree |
| Dependency resolution | HTTP 404/401, checksum mismatch, version conflict | GAV, repository host, dependency tree, verification error, timestamp |
| Signing | Key not found, wrong passphrase, signature mismatch | GPG/plugin version, public key fingerprint, redacted error |
| Upload/authentication | HTTP 400/401/403/429, timeout | Method, endpoint stripped of secret tokens/queries, HTTP status, request ID, filtered response body |
| Portal validation | Deployment FAILED, missing metadata/classifier/signature | Deployment ID, GAV/PURL, errors, Validation Results, bundle file list |
| Publish/visibility | Prolonged PUBLISHING, PUBLISHED yet undownloadable | Deployment ID/state, timestamp, artifact URL, HTTP status, and Central Status |
| Consumer resolution | Consumer cannot resolve POM/JAR | Minimal consumer POM, GAV, repository, clean local cache, dependency tree |

Distinguish API request failures from deployment state. For example, the status endpoint may return HTTP 200 while `deploymentState` is `FAILED`. In that case the query request succeeded while the release itself failed.

## 3. Recording the Environment and Command That Caused the Error

Before re-running, record:

- Operating system, runner architecture, and environment type (local, container, or CI).
- JDK vendor/version and `JAVA_HOME` with personal paths redacted if needed.
- Maven Wrapper/Gradle Wrapper version and actual runtime versions.
- Relevant plugin versions: compiler, deploy/publish, signing, Nexus compatibility, or Portal plugin.
- Git commit SHA, tag, branch, and failing module.
- GAV/PURL and publishing type if a deployment exists.
- Repository host/endpoint, without username/password/token.
- Start/end timestamps with UTC offset.
- Exact command, working directory, and exit code.

Example command record:

~~~text
Working directory: project-root/
Command: ./mvnw -B -ntp -e -pl library-api -am verify
Exit code: 1
OS: Ubuntu Linux x86_64
JDK: Eclipse Temurin 17.0.x
Maven Wrapper: 3.9.x
Git commit: 4f9a6d2...
Failure phase: validate
Timestamp: 2026-11-30T08:42:17Z
~~~

Version numbers and commit values in the example are illustrative only. Record the exact actual values from the failed run, not expected values or values taken from another machine.

Do not run commands that dump the entire environment such as `env`, `printenv`, or `Get-ChildItem Env:` to collect evidence. Those commands can print publishing tokens, repository passwords, signing passphrases, or other secret variables.

## 4. Creating a Minimal Case Directory

A case can be structured as follows:

~~~text
case-central-publish-2026-11-30/
├── README.md
├── environment-redacted.txt
├── command.txt
├── failure.log.redacted
├── response-redacted.json
├── deployment/
│   ├── deployment-summary.json
│   └── validation-results.txt
├── project/
│   ├── pom-minimal.xml
│   ├── settings-excerpt-redacted.xml
│   ├── build.gradle.kts
│   └── gradle.properties.example
├── diagnostics/
│   ├── dependency-tree.txt
│   ├── effective-pom-redacted.xml
│   └── artifact-list.txt
└── checksums/
    └── files.sha256
~~~

Include only files relevant to the error. For example, if the failure does not involve Gradle, `build.gradle.kts` is unnecessary; a Portal validation error does not necessarily need an effective POM from a consumer project.

Do not include the following files in a shared case:

- Raw `settings.xml` or `gradle.properties` containing credentials.
- `.env`, environment variable files, or full CI secret dumps.
- PGP private keys, keystores, passphrases, access tokens, or publisher tokens.
- Entire `~/.m2`, `~/.gradle`, credential stores, or runner home directories.
- Build caches containing unreviewed configuration/credential files.
- Uninspected raw runner/debug logs.

Keep original logs in an internal access-controlled store per organizational policy if deep investigation is needed. Create a separate redacted copy for sharing; never edit original evidence and treat it as untouched.

## 5. Collecting Maven Logs at the Necessary Level

Start with batch logs and stack trace:

~~~bash
./mvnw -B -ntp -e verify
~~~

- `-B` runs non-interactively, suitable for CI.
- `-ntp` disables transfer progress output, making logs easier to read.
- `-e` prints exception stack traces.

If the error remains unclear, re-run the exact goal in an isolated environment at debug level:

~~~bash
./mvnw -B -ntp -e -X verify
~~~

`-X` produces large log volume and can expose environment info, repositories, or plugin configuration. Enable it only when genuinely needed, store in a restricted-access location, and review carefully before sharing.

For dependency errors, add:

~~~bash
./mvnw -B -ntp dependency:tree -Dverbose
~~~

For POM/model errors, you can generate an effective POM:

~~~bash
./mvnw -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

An effective POM may contain internal repository URLs, properties, or sensitive configuration details. Review and redact necessary fields before adding to the case. Do not attach raw `settings.xml` or `effective-settings`.

Do not re-run deploy/release goals on a production GAV solely to collect logs. If the error happened at the upload step, inspect the existing deployment first and use a separate test version for any side-effecting reproduction.

## 6. Collecting Gradle Logs at the Necessary Level

Start with stack traces:

~~~bash
./gradlew publishToMavenLocal --stacktrace
~~~

Replace the task with the actual failing task. For Central publish errors, do not re-run the production upload task merely to capture more logs.

If you need task ordering or dependency resolution details, use `--info`:

~~~bash
./gradlew publishToMavenLocal --stacktrace --info
~~~

Only enable `--debug` after assessing risk and when logs can be stored in a restricted location. Gradle warns that `DEBUG` can log environment variables, private repository credentials, build cache details, or publishing plugin credentials. `DEBUG` logs should not be uploaded to public issues or sent verbatim externally.

When dependency resolution fails, add:

~~~bash
./gradlew dependencyInsight \
  --dependency runtime-api \
  --configuration runtimeClasspath
~~~

For task configuration errors, capture the `Where`, `What went wrong`, `Try`, and `Exception is` sections from Gradle's report. Record the exact task name and project path; avoid sending only a single `BUILD FAILED` line.

A Build Scan may contain stack traces, console logs, task timelines, test results, and environment details. Before creating or sharing a scan, check your organization's data policies and access controls; never assume a scan URL is safe to share publicly.

## 7. Gathering Evidence from Central Publisher Portal

For release errors, record non-secret details:

- Deployment ID and deployment name.
- Namespace, GAV/PURL, and version.
- Publishing type: `USER_MANAGED` or `AUTOMATIC`.
- Deployment state and timestamp at query time.
- HTTP status of upload/status/publish requests.
- Request/correlation ID if provided in the response.
- Redacted response body, including `errors` if deployment is `FAILED`.
- Validation Results in Central Portal.
- Bundle name and SHA-256 of the uploaded bundle.
- Plugin/version and publishing config snippet stripped of credentials.

Status API:

~~~text
POST https://central.sonatype.com/api/v1/publisher/status?id=<deploymentId>
~~~

When sending responses to others, keep `deploymentId`, `deploymentState`, `purls`, and useful error details. Remove `Authorization` headers, tokens, personal data, or unrelated internal details.

If an upload request timed out before receiving a deployment ID, do not immediately re-upload the same bundle. Search the Portal by name, namespace, and timestamp for the deployment; once found, record the ID and continue monitoring. Blind re-uploads can create duplicate deployments.

### Do Not Delete FAILED Deployments Needed for Investigation

If Central Support needs to investigate a `FAILED` deployment, keep the deployment and provide the deployment ID. Files attached to the deployment can be helpful for support. Do not drop it merely to tidy the UI before saving evidence or before confirming which deployment to drop.

## 8. Identifying Sensitive Data in Logs

Before sharing, scan and review at least these categories:

| Data type | Common forms | How to handle |
| --- | --- | --- |
| HTTP authorization | `Authorization: Basic ...`, `Authorization: Bearer ...` | Replace entire credential with `[REDACTED]` |
| Central Portal token | Token username/password or `Base64(username:password)` | Redact entire value; do not send encoded tokens |
| Repository credentials | username/password in settings, Gradle properties, or URLs | Redact username if internal identifier and always redact password |
| API key/access token | `apiKey`, `access_token`, `token`, `secret` | Redact value, keep field name if useful |
| Signing secret | PGP private key block, passphrase, keystore password | Remove completely; never send private key files |
| Environment | `CENTRAL_AUTH`, `OSSRH_PASSWORD`, `GPG_PASSPHRASE`, and similar values | Do not dump entire environment; redact specific values |
| URL with credentials | `https://user:password@host/path` | Keep needed scheme/host/path, strip `user:password` |
| Sensitive query parameter | `?token=...`, `?password=...`, `?key=...` | Redact parameter value |
| Internal data | hostname, proxy, IP, home directory path, internal email | Evaluate per policy; replace with consistent placeholders if needed |

Secrets can appear in many forms: plain text, Base64, URL-encoded, JSON/XML, command lines, stack traces, or environment variables. Redacting the raw token string may not catch its encoded form or copies elsewhere.

## 9. Examples Before and After Redaction

Unsafe log example:

~~~text
Authorization: Bearer eyJhbGciOi...
server password: actual-publisher-token
https://publisher:secret-value@repo.internal.example/maven/
GPG_PASSPHRASE=actual-passphrase
~~~

Redacted shareable version:

~~~text
Authorization: Bearer [REDACTED]
server password: [REDACTED]
https://[REDACTED]@repo.internal.example/maven/
GPG_PASSPHRASE=[REDACTED]
~~~

JSON response example:

~~~json
{
  "deploymentId": "28570f16-da32-4c14-bd2e-c1acc0782365",
  "deploymentState": "FAILED",
  "errors": [
    {
      "message": "Missing required metadata in artifact POM"
    }
  ],
  "authorization": "[REDACTED]"
}
~~~

The deployment ID and validation error are preserved because they help look up the incident. Authorization is redacted. If errors or payloads contain unnecessary emails, internal URLs, or customer data, strip or replace them with placeholders as well.

### Using Consistent Placeholders

When multiple lines reference the same value, use the same placeholder:

~~~text
Repository host: [REPO_HOST_1]
Server id: central
Request endpoint: https://[REPO_HOST_1]/api/v1/publisher/upload
Authorization: Bearer [CENTRAL_TOKEN_REDACTED]
~~~

This lets readers understand that those lines refer to the same repository or token without learning the real values.

## 10. Do Not Rely Solely on CI Masking

Some CI systems offer log secret masking. For example, GitHub Actions supports the `add-mask` command to mark a value for masking. However, masking is only an additional defense layer:

- Register the value to mask before it can ever appear in logs.
- Never echo a secret to “test” masking.
- Masking typically matches the exact registered string; encoded variants or truncated fragments may go unmasked.
- Do not assume downloadable logs, artifacts, test reports, or Build Scans are masked identically to the console.
- Inspect files uploaded as artifacts separately.

GitHub Actions example:

~~~yaml
- name: Register a generated secret for masking
  shell: bash
  env:
    TEMP_SECRET: SECRET_INJECTED_BY_CI
  run: |
    echo "::add-mask::$TEMP_SECRET"
    ./ci/run-private-step.sh
~~~

Do not print `TEMP_SECRET` to logs. If a secret already appeared in a public log, adding masking afterward does not erase old log copies.

## 11. Sample Script to Redact Logs for Sharing

You can use an automated filter as a first pass, yet you must inspect manually afterward. The Python example below illustrates only a few common patterns; it does not replace a secret scanner or human review:

~~~python
import re
from pathlib import Path

source = Path("failure.log").read_text(encoding="utf-8", errors="replace")

patterns = [
    (r"(?im)(Authorization\s*:\s*(?:Basic|Bearer)\s+)[^\s]+",
     r"\1[REDACTED]"),
    (r"(?im)^(\s*(?:password|passwd|passphrase|token|api[_-]?key|secret)\s*[:=]\s*).+$",
     r"\1[REDACTED]"),
    (r"(?is)<(password|passphrase)>\s*.*?\s*</\1>",
     r"<\1>[REDACTED]</\1>"),
    (r"(?i)(https?://)[^/\s:@]+:[^/@\s]+@",
     r"\1[REDACTED]@"),
    (r"(?ims)(-----BEGIN PGP PRIVATE KEY BLOCK-----).*?(-----END PGP PRIVATE KEY BLOCK-----)",
     r"\1\n[REDACTED PRIVATE KEY]\n\2"),
    (r"(?i)([?&](?:token|password|secret|api[_-]?key)=)[^&\s]+",
     r"\1[REDACTED]"),
]

for pattern, replacement in patterns:
    source = re.sub(pattern, replacement, source)

Path("failure.log.redacted").write_text(source, encoding="utf-8")
~~~

This is an illustrative filter and is not guaranteed to catch every secret type. It can miss custom field names, nested JSON, line-wrapped tokens, Base64 strings, plugin-encrypted credentials, or data inside binary attachments. Do not treat the output as shareable until reviewed by eye and scanned with an organization-approved secret scanner.

Do not run the script on a log containing secrets and then send both the original log and the filtered log in the same ticket. Keep the original in a restricted internal store; put only the reviewed copy in the reproduction packet.

## 12. Reproducing the Error in a Clean Environment

The goal is to eliminate hidden factors such as caches, stale settings files, Maven local repositories, or Gradle daemons.

### Maven

Create a fresh local repository:

~~~bash
rm -rf /tmp/m2-repro
./mvnw -f repro/pom.xml \
  -Dmaven.repo.local=/tmp/m2-repro \
  -B -ntp -e verify
~~~

This test is useful for dependency, parent POM, and consumer resolution failures. If the failure occurs only in CI, reproduce using the same JDK, Maven Wrapper, sanitized settings, and CI repository mirrors.

Do not attach real `settings.xml`. If you need to prove server ID configuration, create a settings excerpt stripped of credentials while retaining necessary non-sensitive IDs/URLs.

### Gradle

For cache/dependency resolution failures, use a temporary Gradle user home:

~~~bash
GRADLE_USER_HOME=/tmp/gradle-repro-home \
  ./gradlew --no-daemon --stacktrace --info build
~~~

On Windows PowerShell:

~~~powershell
$env:GRADLE_USER_HOME = Join-Path $env:TEMP "gradle-repro-home"
.\gradlew.bat --no-daemon --stacktrace --info build
~~~

If the error occurs only when using the daemon or existing cache, compare the clean run against the normal run. Document the differences rather than wiping a production runner's cache before saving evidence.

## 13. Minimizing the Reproducible Example

After collecting initial evidence, pare the project down to the minimum:

1. Keep the failing module and modules required to build it.
2. Remove unrelated sources, large test fixtures, and unnecessary generated outputs.
3. Keep the POM or build script capable of reproducing the error.
4. Keep the exact relevant plugins/versions.
5. Replace internal dependencies with public artifacts or placeholders if the error does not depend on them.
6. Keep minimal parent/BOMs if that relationship itself causes the failure.
7. Write a README with the command to run and expected/actual results.
8. Re-run the minimized example to confirm the error still reproduces.

Do not strip out configuration that makes the error disappear and then submit the altered example as a reproduction. Document every change made while minimizing.

### Reproduction README Template

~~~markdown
# Reproduction: [short issue title]

## Expected
Describe the expected result.

## Actual
Describe the observed result and include the sanitized error excerpt.

## Environment
- OS:
- JDK:
- Maven/Gradle:
- Plugin:
- CI run:
- Commit:

## Coordinates
- GAV/PURL:
- Namespace:
- Deployment ID (if applicable):

## Steps
1. Clone or unpack this reproduction.
2. Run the exact command below.
3. Observe the failure.

## Command
Paste the exact command without credentials.

## Attachments
- Sanitized log
- Sanitized response/validation errors
- Dependency tree or effective POM if relevant
- Checksums of included files

## Redaction
List the categories of information removed from shared files.
~~~

## 14. Assembling an Evidence Packet for Release Errors

For Portal release errors, the reproduction packet should include:

- Deployment ID, deployment name, namespace, and GAV/PURL.
- Publishing type and final deployment state.
- Timestamps of upload, status polls, and publish requests.
- HTTP status and request ID/correlation ID if present.
- Redacted response errors.
- Copied or captured Validation Results after reviewing for sensitive information.
- Bundle file list, checksums, and archive name.
- Plugin/version and publishing configuration snippet stripped of credentials.
- CI run URL or appropriately permissioned logs.

Do not send PGP private keys or publishing tokens. Sonatype Support explicitly states they do not ask for usernames/passwords, publisher tokens, or PGP private keys; if those credentials are sent, they are treated as compromised.

If a `FAILED` deployment needs support, do not drop it just to clean up the list. Keep the deployment ID and attached evidence so Support can investigate.

## 15. Choosing Sharing Channels and Access Controls

Before sending a case to colleagues or vendors:

- Use an access-controlled internal ticketing system/repository.
- Verify recipients and ticket visibility scope.
- Set retention/deletion deadlines for attachments per organizational policy.
- Share only minimal source code; review licenses and customer data.
- Name files to show they are redacted, e.g., `failure.log.redacted`.
- Record who created the redacted version and when.
- Keep the original copy in a restricted-access investigation store.
- Do not paste logs into public issues without prior review.

If you must share a Build Scan or CI run URL, check the link's access permissions. A URL with no token in its string can still expose source, tasks, environment, or logs.

## 16. If You Discover a Secret Was Exposed

Redacting logs after publication does not revoke an exposed credential. If a token, password, private key, or passphrase appeared in a shared log:

1. Identify the exact credential type and affected systems.
2. Revoke/rotate the token or password through the respective management system.
3. If a PGP private key was exposed, execute key revocation and issue a new key per your organization's signing policy.
4. Audit access history, publishes, and unusual activity since the time of exposure.
5. Delete or restrict logs/tickets/artifacts containing secrets if possible.
6. Record the incident and update logging/masking procedures.

Do not merely delete the log line and keep using the old credential. Treat the credential as compromised until rotated/revoked.

## 17. Quick Diagnostic Table

| Symptom | Evidence to capture | Next check |
| --- | --- | --- |
| Maven reports Non-resolvable parent POM | Child POM, parent GAV, stack trace, POM URL | Check whether parent is published and resolves from a clean local repo |
| Maven returns HTTP 401 | Repository host, server ID, status code, redacted log | Check token, settings server ID, and permissions |
| Maven returns HTTP 403 | GAV, namespace, endpoint, filtered response body | Check namespace permissions and whether GAV already exists/is immutable |
| Gradle checksum mismatch | Artifact coordinates, repository, expected/actual digest | Preserve evidence, check download source and verification metadata |
| GPG verify fails | Artifact path, public fingerprint, verify message | Verify whether artifact changed after signing and public key is right |
| Portal deployment FAILED | Deployment ID, errors, Validation Results, bundle file list | Classify metadata, classifier, checksum, signature, or layout |
| Prolonged PUBLISHING | Deployment ID, timestamp, status polls, Central Status | Continue bounded polling; do not duplicate-upload |
| PUBLISHED yet artifact not visible | Deployment ID, GAV, timestamp, URL, and HTTP status | Check URL directly; if still missing or inconsistent after 4 hours, contact Support |
| SNAPSHOT lacks Validation Results | Namespace, endpoint, GAV-SNAPSHOT, repository metadata | Confirm this is a snapshot repository flow; inspect artifact and consumer |
| Error occurs only on CI | Toolchain, runner, env names (without values), command, sanitized log | Compare JDK, wrapper, profiles, proxy, and repository config |

## 18. Checklist Before Sending a Reproduction

- [ ] Description of expected and actual behavior included.
- [ ] Exact command, working directory, and exit code included.
- [ ] Timestamp with timezone, commit/tag, and CI run included.
- [ ] OS, JDK, Maven/Gradle, and plugin versions included.
- [ ] GAV/PURL, namespace, and deployment ID included if relevant.
- [ ] Stack trace or logs at the necessary level included.
- [ ] Redacted HTTP status/response errors included if an API error occurred.
- [ ] Reviewed dependency tree/effective POM included if a model/dependency error occurred.
- [ ] Bundle file list/checksums included if an artifact publishing error occurred.
- [ ] Checked for Authorization, tokens, passwords, passphrases, private keys, and URL credentials.
- [ ] Removed raw `settings.xml`/`gradle.properties`/environment dumps.
- [ ] Checked debug logs, test reports, Build Scans, and attachments.
- [ ] Reproduction minimized and re-run to confirm.
- [ ] Original stored separately with restricted access.
- [ ] Sharing channel has appropriate recipients and visibility.
- [ ] If any credential was exposed, rotated/revoked and incident recorded.

## 19. Practice Exercises

### Exercise 1: Sending settings.xml to Prove a 401 Error

A Maven pipeline returns HTTP 401. The engineer intends to send the entire `~/.m2/settings.xml` to the support team.

**Question:** What evidence should be prepared instead?

**Answer:** Send the server ID, repository host, Maven command, HTTP status, stack trace, and a settings excerpt with username/password removed. Do not send raw `settings.xml` or publishing tokens. Check whether the server ID in settings matches the repository ID.

### Exercise 2: Enabling Gradle DEBUG on Public CI

A Gradle build failed and the team added `--debug` to a public workflow to capture logs.

**Question:** What is the risk?

**Answer:** `DEBUG` can log environment variables, private repository credentials, build cache details, or plugin publishing credentials. Start with `--stacktrace`/`--info`; if `DEBUG` is necessary, run in a restricted environment, inspect, and redact logs before sharing.

### Exercise 3: Deployment FAILED Yet HTTP 200

The Status API returns HTTP 200 and JSON with `deploymentState` `FAILED`.

**Question:** How should the incident report state this?

**Answer:** State that the status request succeeded at the HTTP level, yet the deployment failed at the business/processing level. Attach the deployment ID, state, errors, and redacted Validation Results.

### Exercise 4: Token Appeared in a Sent Log

A developer discovers a Central Portal token inside a log file already attached to an external ticket.

**Question:** Is deleting the attachment sufficient?

**Answer:** No. Treat the token as compromised, revoke/rotate it in Central Portal, restrict or remove the shared log if possible, audit for unusual activity, and record an incident.

### Exercise 5: Parent Error Occurs Only on CI

Local builds succeed while CI reports Non-resolvable parent POM.

**Question:** Which evidence helps locate the difference?

**Answer:** Record Maven/JDK/Wrapper versions, active profiles, repository/mirror host, parent GAV, executed command, and reviewed effective POM. Test a consumer outside the checkout with a fresh local repository to rule out parent resolution from the reactor or `~/.m2`.

### Exercise 6: Upload Timed Out Before Receiving a Deployment ID

CI timed out while sending a bundle and received no response.

**Question:** Should you immediately re-run the upload in a reproduction?

**Answer:** No. Look up the Portal by namespace, bundle name, and timestamp to find any created deployment. Save the deployment ID if found; only use a fresh test version after confirming the previous attempt did not create a deployment.

### Exercise 7: Sharing a Public Build Scan

A Build Scan contains the full stack trace and build environment. The team wants to paste the scan URL into a public issue.

**Question:** What must be checked first?

**Answer:** Check the scan's visibility/access, console logs, environment, tasks, and source data. Review organizational policy and share through an access-controlled channel; do not assume a scan URL is safe merely because there is no token in the URL.

A good reproduction does not need huge numbers of files. It needs **an exact command, a comparable environment, evidence tied to the GAV/deployment, and reviewed logs**. Keeping originals under control, sharing redacted copies, and rotating exposed credentials immediately enable the team to investigate Maven Central errors while protecting the release supply chain.

## Official References

- [Sonatype: Support](https://central.sonatype.org/pages/support/) — how to request publisher/consumer support and rules against sending credentials, publishing tokens, or PGP private keys.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, status, deployment ID, errors, publish, and drop.
- [Apache Maven: Command Line](https://maven.apache.org/ref/current/maven-embedder/cli.html) — batch, error, and debug options.
- [Apache Maven: Settings Reference](https://maven.apache.org/settings.html) — server credentials, mirrors, profiles, and settings.
- [Apache Maven: Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html) — protecting passwords in Maven settings and limitations of Maven 3 encryption.
- [Gradle: Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html) — stacktrace, info/debug, and Build Scans.
- [Gradle: Logging and Output](https://docs.gradle.org/current/userguide/logging.html) — log levels and warnings on sensitive data at DEBUG.
- [GitHub Actions: Workflow Commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands) — `add-mask` and masking limitations.

Command examples and case structures are reference templates. Adapt them to your Maven/Gradle versions, CI provider, and organization's log retention policies; always review redacted versions before sharing.
