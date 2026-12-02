# Troubleshooting Exercise: Analyzing Scenarios of Invalid Tokens, Duplicate Versions, or Missing Artifacts

## 1. Practice Objectives

In this lab, you play the role of a maintainer responsible for a JVM library published through Maven Central. CI encountered three different incidents:

1. Wrong Portal token or Maven/CI failed to load it properly.
2. The pipeline attempted to re-publish an already existing GAV/version.
3. The deployment bundle was missing a required artifact or sidecar.

Your task is to read the logs, identify the failing step, collect evidence, choose a fix, and propose post-fix verification steps. Each scenario provides simulated data so you can practice without needing to upload or publish a real release.

After completion, you will be able to:

- Distinguish token authentication errors from namespace permission errors and artifact republish errors.
- Properly verify the Portal user token, Maven settings.xml, and publishingServerId.
- Identify an already existing version and handle it per Maven Central's immutability principle.
- Cross-check the deployment bundle against the required publication file list.
- Generate sources/Javadoc, GPG signatures, and checksums for a JAR library.
- Run a local bundle inspection process before deciding to upload.

~~~mermaid
flowchart TD
    A["Read logs and identify checkpoint"] --> B{"Error symptoms?"}
    B -->|401 / Unauthorized| C["Check User Token and Maven settings"]
    B -->|403 / Artifact updating| D["Check already published GAV/version"]
    B -->|Validation missing file| E["Cross-check bundle and sidecars"]
    C --> F["Fix credentials or account permissions"]
    D --> G["Choose a new version, do not overwrite release"]
    E --> H["Create missing artifacts/signatures/checksums"]
    F --> I["Re-verify evidence"]
    G --> I
    H --> I
    I --> J["Proceed with release only after review"]
~~~

## 2. Shared Context and Data

You are releasing the example library:

| Property | Value |
| --- | --- |
| groupId | `com.acme.training` |
| artifactId | `slugify-core` |
| initial version | `1.2.0` |
| packaging | `jar` |
| Java package | `io.acme.slug` |
| JDK | 17 |
| Maven | 3.9.x |
| Central Publishing Maven Plugin | 0.12.0 |
| Publishing type | USER_MANAGED |

GAV coordinate:

~~~text
com.acme.training:slugify-core:1.2.0
~~~

The domain and namespace in this lesson are simulated data. Do not use them to register a namespace or publish real artifacts.

A standard JAR release requires a POM, main JAR, sources JAR, and Javadoc JAR. Each content file needs .md5 and .sha1 checksums, plus a GPG/PGP .asc signature. .sha256 and .sha512 checksums are supported but not required. Signatures and checksums are separate sidecar files; .asc files do not need checksums, and checksum files do not need signatures.

Central Publishing Maven Plugin generates checksums for files in the bundle per configuration, defaulting to all. The plugin does not automatically create sources/Javadoc JARs, does not automatically GPG-sign, and does not replace mandatory POM metadata. Those parts must be prepared by the project build beforehand. For pom packaging such as a BOM or parent POM, sources/Javadoc JARs are not required.

Official documentation:

- Sonatype — [Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- Sonatype — [Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/)
- Sonatype — [Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

## 3. Safety Rules for the Lab

This lab uses simulated logs and data. Do not upload bundles to the Portal while practicing.

- Do not place real tokens, passwords, PGP private keys, or passphrases into exercise files, Git, command history, or logs.
- Do not use a real Portal account to repeatedly test invalid credentials.
- Do not enable shell tracing or Maven debug -X while handling credentials.
- Do not attempt to overwrite an already published GAV/version.
- Use skipUpload=true to build a local bundle and inspect contents without sending the bundle to Central.
- If practicing with a real account in a work environment, use only tokens issued to publishers and follow your organization's approval process.

## 4. Scenario 1 — Wrong Token or Maven Fails to Load Credentials

### 4.1. Context

CI runs the publish command:

~~~bash
mvn --batch-mode --no-transfer-progress clean deploy
~~~

The job fails before creating a deployment ID. Simulated log:

~~~text
[INFO] --- central-publishing-maven-plugin:0.12.0:publish
[INFO] Using Central baseUrl: https://central.sonatype.com
[INFO] Using credentials from server id central in settings.xml
[INFO] Uploading central-bundle.zip
[ERROR] HTTP 401 Unauthorized
[ERROR] Authentication failed for Central Publisher Portal
[ERROR] BUILD FAILURE
~~~

In another run, the log shows:

~~~text
[INFO] Using credentials from server id central in settings.xml
[ERROR] Could not authenticate request
[ERROR] No valid user token was accepted
~~~

These are illustrative logs for authentication failures. In a real environment, the wording and HTTP status may vary by client/API path.

### 4.2. Tasks

1. Identify whether the error occurred at build, bundle creation, upload, or validation.
2. List at least four causes that could make a token invalid.
3. Check the relationship between publishingServerId in the POM and id in settings.xml.
4. Distinguish credentials used by the Maven plugin from headers used when calling the Publisher API.
5. Propose how to rotate the token safely without putting secrets into the repository.
6. Write a pre-rerun verification checklist.

### 4.3. Configuration Data to Inspect

Plugin in POM:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
  </configuration>
</plugin>
~~~

Maven settings.xml:

~~~xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
~~~

The strings PORTAL_TOKEN_USERNAME and PORTAL_TOKEN_PASSWORD are placeholders. In a real environment, replace them with the username/password generated from a **Portal User Token**. Do not use the Central Portal login password.

### 4.4. Investigation Procedure

**Step 1 — Check server ID**

The publishingServerId value must match the id in the servers section of the Maven settings file actually used by the job.

| POM | settings.xml | What to Understand |
| --- | --- | --- |
| central | central | Matches |
| central | central-release | Mismatch; Maven may fail to find credentials for the server ID |
| central-release | central-release | Matches if the POM actually uses central-release |

If CI passes a custom settings file via -s, inspect that exact file instead of reading only ~/.m2/settings.xml on a developer machine.

**Step 2 — Check credential source**

The Portal requires using a User Token to publish. Check tokens generated from the User Tokens page of the Central Publisher Portal:

1. Sign in to the right publisher account.
2. Open the User Tokens page.
3. Verify the token is still within its configured validity period.
4. If the old token was lost, expired, or revoked, generate a new token.
5. Update both the CI secrets and necessary local configurations simultaneously.

A token is displayed only when created; after closing the dialog, the Portal does not let you view old credentials again. If you did not save the token, generate a replacement token instead of guessing the value.

**Step 3 — Distinguish usage in Maven and API**

With the Maven plugin, configure the two token values separately in settings.xml:

- username: token username.
- password: token password.

With the Publisher API, Sonatype documentation uses the header:

~~~text
Authorization: Bearer <base64(username:password)>
~~~

Example command generating the header value from two environment variables:

~~~bash
AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\n')"
~~~

Do not print AUTH_B64 or the two credential variables to logs. Do not mistake Base64 for security encryption; it is merely the encoding format required by the API.

**Step 4 — Check permissions and namespace if credentials are already valid**

If the token is valid yet the Portal denies permissions, check:

- Is the signed-in account the account granted the namespace?
- Is the groupId's namespace Verified?
- Does the user have publisher permission on the namespace/organization?
- Is CI using a token belonging to a different account?

Do not alter the GAV to work around an authentication failure when the real cause is the account or publisher permissions.

**Step 5 — Controlled rerun**

After updating the token and server ID:

- Re-run an approved verification/publish job.
- Monitor logs without enabling debug flags that could expose sensitive data.
- If the previous upload had an indeterminate outcome, check Portal Deployments before re-uploading.
- Record the secret name/version of the rotated token, never the token value.

### 4.5. Scenario 1 Conclusion

**Expected outcomes**

Common causes include:

- Using the Portal login password instead of a User Token.
- Token expired, revoked, or copied incorrectly.
- POM uses a different publishingServerId than the server id in Maven settings.
- CI loaded the wrong settings file or the secret was not passed to the job.
- Token belongs to an account lacking publisher permissions on the namespace.

After fixing, the job must use the exact User Token and exact server ID. If credentials are valid yet namespace permissions are insufficient, resolve account/organization permissions; do not keep rotating tokens randomly.

## 5. Scenario 2 — Re-Publishing an Already Existing Version

### 5.1. Context

Release com.acme.training:slugify-core:1.2.0 was published successfully. A maintainer modified the JAR but forgot to bump the version. CI ran again with the old GAV.

Simulated log following the republish error described by Sonatype:

~~~text
[ERROR] 403 - Forbidden
[ERROR] Artifact updating:
RepositoryWritePolicy does not allow updating artifact
/com/acme/training/slugify-core/1.2.0/
slugify-core-1.2.0.jar
[ERROR] BUILD FAILURE
~~~

Another Portal deployment may report a validation error or a message stating the component already exists. Not every HTTP 403 error has the same cause; read the response body, deployment state, and check whether the GAV/version has already been published.

### 5.2. Tasks

1. Identify the GAV/version being re-published.
2. Find evidence that the version already exists.
3. Explain why the JAR/POM of a public version cannot be overwritten.
4. Choose a new version appropriate for the type of change.
5. Check whether modules/BOMs also need version updates.
6. Write a procedure preventing CI from releasing a duplicate version in the next release.

### 5.3. Data to Cross-Check

Old release manifest:

~~~yaml
groupId: com.acme.training
artifactId: slugify-core
version: 1.2.0
releaseTag: v1.2.0
status: PUBLISHED
~~~

POM in the new run:

~~~xml
<groupId>com.acme.training</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.0</version>
~~~

Source code change: fixed a Unicode handling bug, keeping the public API unchanged.

### 5.4. Investigation Procedure

**Step 1 — Confirm actual coordinates**

Check the POM and effective POM:

~~~bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

With multi-module builds, check the version of each module. A module may inherit its version from a parent or property; do not read only the root POM.

**Step 2 — Confirm the version is already public**

Use the Central Portal and the repository path by GAV. For the example coordinate:

~~~text
https://repo.maven.apache.org/maven2/com/acme/training/slugify-core/1.2.0/slugify-core-1.2.0.pom
~~~

You can check via browser or an HTTP HEAD command:

~~~bash
curl --head --fail \
  https://repo.maven.apache.org/maven2/com/acme/training/slugify-core/1.2.0/slugify-core-1.2.0.pom
~~~

Paths and responses in the lab are illustrative. The search index may lag; if not found in Search yet, check the direct repository path and deployment history before concluding the version does not exist.

**Step 3 — Distinguish duplicate version from token errors**

| Symptom | Investigation Direction |
| --- | --- |
| HTTP 401 or Unauthorized message | Check User Token and credential loading |
| HTTP 403 with artifact updating/republish message | Check whether GAV/version already exists |
| HTTP 403 without duplicate message | Check namespace, account permissions, and response body |
| Deployment FAILED with errors | Open Validation Results and read per-component errors |
| Deployment PUBLISHED | Release is already public; do not re-upload the same GAV/version |

Sonatype has an FAQ explaining the 403 Forbidden error when attempting to update an existing artifact. This error should not be treated by repeatedly rotating tokens when the response points to republishing.

**Step 4 — Choose the fixed version**

Because the change only fixes a bug and preserves API compatibility, the next version under Semantic Versioning is:

~~~text
com.acme.training:slugify-core:1.2.1
~~~

New POM:

~~~xml
<groupId>com.acme.training</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.1</version>
~~~

If the change adds backward-compatible functionality, consider a minor version. If breaking the API, a major version is required per the project's versioning policy.

**Step 5 — Check multi-module and BOM**

If a release has:

~~~text
platform-bom: 4.2.0
platform-core: 4.2.0
platform-json: 4.2.0
~~~

and a fix needs to update core, the new BOM can manage:

~~~text
platform-bom: 4.2.1
platform-core: 4.2.1
platform-json: 4.2.0
~~~

Versions are illustrative. Bumping every module is not mandatory if a module did not change and release policy permits reusing already published components. However, the new BOM must reference exact versions that actually exist.

If a Maven reactor contains multiple previously published modules and only one module has a new version, Central Publishing Maven Plugin has the `ignorePublishedComponents` option to omit already published components from the bundle. This is an option for intentional multi-module releases; it does not allow overwriting old versions. Always inspect the bundle contents after enabling the option.

Example:

~~~xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <ignorePublishedComponents>true</ignorePublishedComponents>
</configuration>
~~~

### 5.5. Scenario 2 Conclusion

**Expected outcomes**

- Confirmed 1.2.0 was already published.
- Did not try to edit or delete a public component.
- Bumped version to 1.2.1 for a backward-compatible patch.
- Regenerated artifacts, POM, sources/Javadoc, signatures, and checksums.
- Updated BOM/consumers if applicable.
- Recorded release notes and announced the replacement version.

If a deployment has not yet published and is in a Portal state allowing Drop, you can Drop that deployment and then build a fixed bundle. Do not confuse Dropping an unpublished deployment with deleting a PUBLISHED component.

## 6. Scenario 3 — Bundle Missing Artifact or Sidecar

### 6.1. Context

A pipeline built the JAR and POM, then created a bundle. When inspecting staging contents, you get the list:

~~~text
slugify-core-1.2.1.pom
slugify-core-1.2.1.pom.asc
slugify-core-1.2.1.pom.md5
slugify-core-1.2.1.pom.sha1

slugify-core-1.2.1.jar
slugify-core-1.2.1.jar.asc
slugify-core-1.2.1.jar.md5
slugify-core-1.2.1.jar.sha1

slugify-core-1.2.1-sources.jar
slugify-core-1.2.1-sources.jar.md5
slugify-core-1.2.1-sources.jar.sha1
~~~

The Portal reports the deployment FAILED. Simulated log:

~~~text
[ERROR] Validation failed for component:
com.acme.training:slugify-core:1.2.1
[ERROR] Missing required artifact:
slugify-core-1.2.1-javadoc.jar
[ERROR] Missing signature for:
slugify-core-1.2.1-sources.jar
[ERROR] Required file validation failed
[ERROR] Deployment state: FAILED
~~~

### 6.2. Tasks

1. Compare the file list with the required artifact matrix.
2. List every missing file.
3. Distinguish a missing Javadoc artifact error from a missing signature/checksum error.
4. Identify which plugins create sources/Javadoc, which signs with GPG, and which generates checksums.
5. Rebuild the local bundle without uploading.
6. Prove the new bundle has all files and matching signatures/checksums.

### 6.3. Required File Matrix for a JAR Publication

For slugify-core-1.2.1, main content files:

~~~text
slugify-core-1.2.1.pom
slugify-core-1.2.1.jar
slugify-core-1.2.1-sources.jar
slugify-core-1.2.1-javadoc.jar
~~~

Each content file needs sidecars:

| Content File | Required Checksums | Required Signature |
| --- | --- | --- |
| POM | .pom.md5, .pom.sha1 | .pom.asc |
| Main JAR | .jar.md5, .jar.sha1 | .jar.asc |
| Sources JAR | -sources.jar.md5, -sources.jar.sha1 | -sources.jar.asc |
| Javadoc JAR | -javadoc.jar.md5, -javadoc.jar.sha1 | -javadoc.jar.asc |

Full filenames for sources and Javadoc must preserve classifiers, for example slugify-core-1.2.1-sources.jar.asc and slugify-core-1.2.1-javadoc.jar.asc.

In the scenario log, two distinct items are missing:

- slugify-core-1.2.1-javadoc.jar — the Javadoc JAR file was not generated or not included in the bundle.
- slugify-core-1.2.1-sources.jar.asc — the signature of the sources JAR; the sources file itself is present.
- The remaining content files in the simulated list have complete .asc, .md5, .sha1.

Do not generate checksums for .asc files and do not generate signatures for checksum files.

### 6.4. Inspecting Build Plugins

Central Publishing Maven Plugin does not automatically create all prerequisites. Example sources and Javadoc configuration:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.4.0</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <phase>package</phase>
          <goals>
            <goal>jar-no-fork</goal>
          </goals>
        </execution>
      </executions>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.12.0</version>
      <executions>
        <execution>
          <id>attach-javadocs</id>
          <phase>package</phase>
          <goals>
            <goal>jar</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Example GPG Plugin to sign attached artifacts:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.8</version>
  <executions>
    <execution>
      <id>sign-artifacts</id>
      <phase>verify</phase>
      <goals>
        <goal>sign</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

Plugin versions are examples; pin versions tested with your project's JDK/Maven. Signing configuration must execute on attached artifacts, including POM, main JAR, sources, and Javadoc. Do not put executions only in pluginManagement and assume they run automatically.

Central Publishing Maven Plugin can generate checksums for files in the bundle. Example configuration:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <checksums>all</checksums>
    <skipUpload>true</skipUpload>
  </configuration>
</plugin>
~~~

skipUpload=true builds the local bundle while stopping before upload. It is suitable for lab exercises checking files and sidecars. skipPublishing=true means something different: excluding the module's artifacts from the bundle.

### 6.5. Building and Inspecting the Local Bundle

Run:

~~~bash
mvn --batch-mode --no-transfer-progress \
  clean deploy
~~~

With skipUpload=true configured, the bundle is created at:

~~~text
target/central-publishing/central-bundle.zip
~~~

List files in the ZIP:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

On Windows PowerShell, you can extract to a temporary directory:

~~~powershell
Expand-Archive -LiteralPath target/central-publishing/central-bundle.zip -DestinationPath target/central-bundle-inspect -Force

Get-ChildItem target/central-bundle-inspect -Recurse -File |
  Select-Object -ExpandProperty Name
~~~

Compare each file in the bundle against the manifest. Do not inspect only the module's target directory because files may not have been staged into the bundle.

### 6.6. Verifying Signatures and Checksums

Example verifying the signature of the sources JAR:

~~~bash
gpg --verify \
  slugify-core-1.2.1-sources.jar.asc \
  slugify-core-1.2.1-sources.jar
~~~

Example verifying SHA-1 on Linux:

~~~bash
EXPECTED="$(tr -d '[:space:]' < slugify-core-1.2.1-sources.jar.sha1)"
ACTUAL="$(sha1sum slugify-core-1.2.1-sources.jar | awk '{print $1}')"

test "$EXPECTED" = "$ACTUAL"
~~~

If checksums or signatures do not match, determine whether the file was modified after signing/checksum generation. Once file contents are finalized, regenerate signatures and checksums and repackage.

### 6.7. Exception for pom Packaging

If the component is a BOM or parent POM with pom packaging, generating sources/Javadoc JARs is not required. However, the POM is still a published content file so it requires corresponding checksums and signature.

Do not apply the JAR checklist to every publication type. Before concluding an artifact is missing, confirm the packaging in the POM and actual component type.

### 6.8. Scenario 3 Conclusion

**Expected outcomes**

- Identified that Javadoc JAR was missing and sources JAR existed without .asc.
- Added Maven Javadoc Plugin configuration to generate the Javadoc JAR.
- Added/verified GPG configuration to sign the sources JAR and Javadoc JAR.
- Verified all content files have .md5/.sha1 checksums and .asc signatures.
- Used Central Publishing Maven Plugin to build the bundle with skipUpload=true.
- Extracted and verified the new bundle.
- Passed the bundle to review/upload only after the manifest passed.

## 7. Synthesis Exercise — Diagnosing from Evidence

You receive the three logs below. Classify each and write the first action for each log.

### Log A

~~~text
Using credentials from server id central in settings.xml
HTTP 401 Unauthorized
No valid user token was accepted
~~~

### Log B

~~~text
403 Forbidden
Artifact updating:
does not allow updating artifact
/com/acme/training/slugify-core/1.2.0/
slugify-core-1.2.0.jar
~~~

### Log C

~~~text
Deployment state: FAILED
Missing signature for slugify-core-1.2.1-sources.jar
~~~

Worksheet:

| Log | Error Category | Evidence to Collect | Corrective Action | Allowed to Re-Upload Immediately? |
| --- | --- | --- | --- | --- |
| A |  |  |  |  |
| B |  |  |  |  |
| C |  |  |  |  |

Hints:

- Log A: check User Token, server ID, settings file, and account permissions.
- Log B: check already public GAV/version, do not alter artifacts under the same version.
- Log C: check sources JAR and signature sidecar, then build a new bundle.

## 8. Acceptance Procedure Before Ending the Lab

An incident is considered resolved only when verification evidence exists, not merely when configuration has been edited.

| Category | Acceptance Evidence |
| --- | --- |
| Token | POM server ID matches settings ID; uses User Token; secrets do not appear in logs/repository |
| Duplicate version | Old GAV/version confirmed; new version chosen; POM/effective POM reflects new version |
| Missing artifact | Bundle has all content files; each content file has .asc, .md5, .sha1; signatures/checksums verify successfully |
| Bundle | ZIP extracts cleanly, root path follows Maven Repository Layout, and manifest matches |
| Safety | No upload/publish operations in the lab; no editing or deleting public releases |

## 9. End-of-Lab Quiz

Answer in one or two sentences per question:

1. Which type of credential does Maven Central require for publishing?
2. Why must publishingServerId match id in Maven settings.xml?
3. When does the Publisher API require the Authorization: Bearer header?
4. Why is Base64 of a token not a secret encryption mechanism?
5. How does HTTP 403 with an artifact updating message differ from a 401 token error?
6. If a GAV/version is already PUBLISHED, can you replace the JAR and re-upload?
7. For a backward-compatible bug fix from 1.2.0, what is the typical new version under SemVer?
8. Central Publishing Maven Plugin generates checksums, but which files does it not automatically create?
9. For a JAR publication, which files need an .asc signature?
10. Are sources/Javadoc required for a publication with pom packaging?
11. How does skipUpload=true differ from skipPublishing=true?
12. Why inspect the ZIP after building instead of inspecting only the target directory?
13. When a deployment is FAILED, what information must be saved before Dropping or creating a new deployment?
14. If only one module is new in a multi-module project, how does ignorePublishedComponents help?
15. Why should you not enable mvn -X in a job processing real tokens?

## 10. Reference Answers

### Scenario 1 — Token

- Use a Portal User Token instead of the Portal login password.
- Verify token username/password are still valid.
- Verify publishingServerId matches server id in the settings file loaded by CI.
- If calling the API directly, the header uses Bearer with Base64 of the username:password string.
- Do not log tokens or Base64; if a token is lost/expired, generate a new token and update the secret store.

### Scenario 2 — Duplicate Version

- Check GAV in effective POM and confirm the version is already public.
- Do not edit, delete, or overwrite a PUBLISHED release.
- For a backward-compatible bug fix from 1.2.0, release 1.2.1.
- Update BOM/modules/consumers if needed.
- ignorePublishedComponents only helps omit already published components from a multi-module bundle; it does not allow updating old versions.

### Scenario 3 — Missing Artifact

- Javadoc JAR was missing; sources JAR existed but lacked the .asc signature.
- Maven Javadoc Plugin creates the Javadoc JAR; GPG Plugin signs attached content files; Central Publishing Maven Plugin creates checksums.
- Build a new bundle, inspect the file list, and verify signatures/checksums.
- Use skipUpload=true to practice local bundle creation without sending to Central.
- If packaging is pom, sources/Javadoc JARs are not required.

## 11. Grading Rubric

| Criterion | Points |
| --- | ---: |
| Accurately distinguishes tokens, server ID, and publisher permissions | 20 |
| Identifies duplicate GAV/version and applies a new version | 20 |
| Accurately classifies content files, checksums, and signatures | 25 |
| Proposes the right plugins and local bundle build steps | 15 |
| Provides acceptance evidence and leaks no secrets | 10 |
| Distinguishes an unpublished deployment from a PUBLISHED component | 10 |
| **Total** | **100** |

Suggested achievement levels:

- 90–100: Can independently troubleshoot all three error categories in a release pipeline.
- 75–89: Understands the process but needs to re-check the checklist before releasing.
- Below 75: Repeat the low-scoring scenario and add verification evidence.

## 12. References

- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): creating a User Token, expiration, and storing credentials.
- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): Bearer token format, uploading bundles, deployment IDs, and status.
- Sonatype — [Publishing with Maven](https://central.sonatype.org/publish/publish-portal-maven/): Maven settings, server ID, Central Publishing Maven Plugin, and ignorePublishedComponents.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources/Javadoc, checksums, GPG/PGP signatures, and POM metadata.
- Sonatype — [403 Forbidden or does not allow updating artifact error](https://central.sonatype.org/faq/403-error/): recognizing errors from republishing existing artifacts.
- Sonatype — [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/): immutability policy and how to release a new version when errors occur.
- Apache Maven — [Maven Settings Reference](https://maven.apache.org/settings.html): settings.xml structure, server ID, and credential configuration.
