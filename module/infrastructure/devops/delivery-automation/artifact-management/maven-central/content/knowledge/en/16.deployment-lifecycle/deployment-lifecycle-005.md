# Test unpublished deployments using Portal-supported mechanisms

## 1. Why test a release before making it public?

A JVM library may build successfully with complete POM, JAR, sources, Javadoc, checksums, and signatures yet still fail to work properly in a consuming application. The POM might declare wrong dependencies, miss resources, use the wrong classifier, break API compatibility with real integration, or have module configuration preventing consumers from resolving the artifact. If published straight to Maven Central before finding the issue, the publisher cannot modify or delete the released version under Central's immutability policy.

Central Publisher Portal provides a **manual testing mechanism for validated deployments**. The publisher uploads the bundle, lets Portal check publishing requirements, and holds the deployment in the `VALIDATED` state. Maven or Gradle can then download dependencies directly from Portal's authenticated testing endpoint. The development team uses that dependency in a consumer application to compile, run unit tests, and run integration tests before deciding to publish.

In the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson explains how to use Portal-supported mechanisms to test an unpublished release. After this lesson, you can:

- Distinguish the `VALIDATED` state from `PUBLISHED`.
- Upload a bundle in `USER_MANAGED` mode to retain control over the publish decision.
- Retrieve `deploymentId`, track status, and read validation errors.
- Configure Maven and Gradle to use an authenticated deployment repository.
- Test a specific deployment using the endpoint tied to `deploymentId`.
- Verify dependency resolution, POM, transitive dependencies, and runtime behavior.
- Publish only after consumer tests pass requirements.

## 2. Central Publisher Portal's manual testing mechanism

After receiving a bundle, Portal runs validation against Maven Central requirements. If validation succeeds and the deployment is in `USER_MANAGED` mode, Portal holds the artifact in a validated state awaiting explicit publishing by the publisher. The Publisher API provides an endpoint to download files from this deployment so Maven or Gradle can treat it as an authenticated Maven repository.

Two download endpoints are supported:

| Endpoint | Scope |
| --- | --- |
| `/api/v1/publisher/deployment/DEPLOYMENT_ID/download/RELATIVE_PATH` | Fetch files from a specific deployment |
| `/api/v1/publisher/deployments/download/RELATIVE_PATH` | Fetch files from a validated deployment containing that path |

When testing a specific release, use the endpoint bound to `deploymentId`. This ensures you test the exact bundle just validated by Portal, avoiding mix-ups with another validated deployment sharing the same GAV or path. The generic endpoint is useful when intentionally fetching a file from any valid deployment containing it.

Coordinate example:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.4.0
```

Relative paths in Maven repository layout:

```text
com/example/platform/report-core/1.4.0/report-core-1.4.0.pom
com/example/platform/report-core/1.4.0/report-core-1.4.0.jar
```

With an illustrative deployment ID `11111111-2222-3333-4444-555555555555`, the specific JAR download URL is:

```text
https://central.sonatype.com/api/v1/publisher/deployment/11111111-2222-3333-4444-555555555555/download/com/example/platform/report-core/1.4.0/report-core-1.4.0.jar
```

The coordinates and deployment ID above are examples only. This deployment repository requires authentication with a Portal user token; it is not a public Maven Central URL for anonymous download by arbitrary consumers.

## 3. Deployment lifecycle and pause point for testing

The Publisher API returns `deploymentId` after accepting the bundle. Use this ID to monitor status:

| State | Meaning | Appropriate action |
| --- | --- | --- |
| `PENDING` | Bundle uploaded and waiting for validation service processing | Continue checking status |
| `VALIDATING` | Portal is running validation | Wait for results |
| `VALIDATED` | Bundle passed validation and awaits explicit publish by publisher | Use manual testing endpoint to run consumer tests |
| `PUBLISHING` | Deployment was requested for publish and is syncing to Central | Monitor until completion |
| `PUBLISHED` | Artifact released to Maven Central | Verify via public repository |
| `FAILED` | Upload/validation/publishing encountered an error; API may return extra details in `errors` | Read errors, fix bundle, and create a new deployment |

The manual testing workflow should pause at `VALIDATED`. With `AUTOMATIC`, Portal auto-publishes immediately after validation succeeds; that mode is unsuitable when consumer testing is needed before going public. `USER_MANAGED` is the default mode of the Publisher API and requires a manual publish action.

```mermaid
flowchart TD
    A["Build release bundle"] --> B["Upload USER_MANAGED"]
    B --> C["PENDING"]
    C --> D["VALIDATING"]
    D --> E{"Validation"}
    E -->|"FAILED"| F["Read errors, fix bundle"]
    F --> B
    E -->|"Success"| G["VALIDATED"]
    G --> H["Maven/Gradle downloads private deployment"]
    H --> I["Consumer tests"]
    I --> J{"Tests passed?"}
    J -->|"No"| K["Do not publish; fix and create new deployment"]
    J -->|"Yes"| L["Publisher explicitly Publishes"]
    L --> M["PUBLISHING"]
    M --> N["PUBLISHED"]
```

`VALIDATED` only confirms the bundle passes Portal checks. It does not replace compatibility testing, runtime testing, security review, or project API review.

## 4. Creating a Portal user token and preparing authentication

### 4.1. Creating the token

In Central Publisher Portal, open the account page and generate a **User Token**. The token has a dedicated username/password pair for API usage. Never use your Portal login password in place of a User Token.

The Publisher API requires the header:

```text
Authorization: Bearer BASE64(USER_TOKEN_USERNAME:USER_TOKEN_PASSWORD)
```

The value after `Bearer` is the Base64 encoding of the two User Token values joined by a colon. Base64 is merely encoding, not encryption; still guard the token as a secret.

On Linux/macOS, if both token values are provided via environment variables:

```bash
printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n'
```

Put the result into CI's secret store or a local environment variable. Never commit tokens into `pom.xml`, `settings.xml`, `build.gradle`, committed `gradle.properties`, or release documentation. Never print tokens to logs and never enable HTTP debug logging when testing.

### 4.2. Permissions and scope of use

The User Token is used to call the Publisher API and access validated deployment files. Grant the token only to maintainers or jobs that need to test releases; revoke and regenerate the token if exposure is suspected. The same token can be used for upload/status APIs and the dependency download endpoint, though it should remain in the secret store and be passed only to jobs that need it.

## 5. Uploading a bundle in USER_MANAGED mode

Suppose the bundle has been built, signed, and verified following Maven Repository Layout. Send a multipart POST to the upload endpoint:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --form "bundle=@central-bundle.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload?name=report-core-1.4.0-manual-test&publishingType=USER_MANAGED"
```

In the example:

- `CENTRAL_TOKEN` is the Base64 User Token, excluding the `Bearer` prefix.
- `bundle` is the required multipart field name containing the archive.
- `name` is a label helping identify the deployment in Portal.
- `publishingType=USER_MANAGED` holds the deployment awaiting manual publish after validation succeeds.

A successful response returns a `deploymentId` UUID, e.g.:

```text
11111111-2222-3333-4444-555555555555
```

Store this ID in the release log or CI output for tracking and configuring the test repository. Never include the token in artifacts/logs. If the response does not return a deployment ID, check the HTTP status code, archive size, file format, and upload error message.

## 6. Monitoring validation until VALIDATED

Use the deployment ID to query status:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$DEPLOYMENT_ID"
```

The response has a structure similar to:

```json
{
  "deploymentId": "11111111-2222-3333-4444-555555555555",
  "deploymentName": "report-core-1.4.0-manual-test",
  "deploymentState": "VALIDATED",
  "purls": [
    "pkg:maven/com.example.platform/report-core@1.4.0"
  ]
}
```

This is illustrative data. Read `deploymentState` from the actual response rather than guessing based on upload elapsed time. Poll periodically with reasonable wait intervals; do not spam requests while Portal is processing.

If the state is `FAILED`, read the `errors` field and the Validation Results section in Portal. Fix errors in source/build/bundle, create a new deployment, and monitor the new deployment ID. Do not proceed with consumer tests if Portal has not confirmed `VALIDATED`.

## 7. Testing a specific deployment using Maven

Maven uses repositories configured in `settings.xml` to download POMs and artifacts from the deployment endpoint. The example below configures a server with an Authorization header and a profile repository.

### 7.1. Configuring settings.xml

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.0.0 https://maven.apache.org/xsd/settings-1.0.0.xsd">
    <servers>
        <server>
            <id>central.manual.testing</id>
            <configuration>
                <httpHeaders>
                    <property>
                        <name>Authorization</name>
                        <value>Bearer REPLACE_WITH_BASE64_USER_TOKEN</value>
                    </property>
                </httpHeaders>
            </configuration>
        </server>
    </servers>

    <profiles>
        <profile>
            <id>central.manual.testing</id>
            <repositories>
                <repository>
                    <id>central.manual.testing</id>
                    <name>Central validated deployment</name>
                    <url>https://central.sonatype.com/api/v1/publisher/deployment/DEPLOYMENT_ID/download/</url>
                </repository>
            </repositories>
        </profile>
    </profiles>
</settings>
```

Replace `REPLACE_WITH_BASE64_USER_TOKEN` with the Base64 User Token value and `DEPLOYMENT_ID` with the real UUID. `server.id` must match `repository.id` so Maven applies the right HTTP header when accessing the repository. Keep the configuration in a protected local/CI settings file; never commit real tokens.

The endpoint above is bound to one deployment ID. If you want to use the generic endpoint for any validated deployment containing the file, the URL is:

```text
https://central.sonatype.com/api/v1/publisher/deployments/download/
```

For a release under test, the ID-scoped endpoint makes results reproducible and clearly identifies the source bundle.

### 7.2. Declaring the dependency in a consumer application

Create a separate Maven test project and declare the exact GAV of the unpublished release:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.platform</groupId>
        <artifactId>report-core</artifactId>
        <version>1.4.0</version>
    </dependency>
</dependencies>
```

Run the build with the test repository profile:

```bash
TEST_M2_REPO="$(mktemp -d)"
mvn -s settings-central-test.xml \
  -Pcentral.manual.testing \
  -U \
  -Dmaven.repo.local="$TEST_M2_REPO" \
  clean verify
```

`-s` specifies the settings file containing the test server/profile; `-P` activates the profile; `-U` forces Maven to recheck dependency metadata; `maven.repo.local` uses a separate local cache to reduce the risk of accidentally using stale cached artifacts on the machine. Ensure `settings-central-test.xml` is at the exact passed path.

If the dependency resolves successfully, Maven downloaded the POM and artifacts from the configured repository. Continue running actual tests in the consumer application; `dependency:tree` or successful resolution alone does not prove the API and runtime work properly.

## 8. Testing a specific deployment using Gradle

Gradle declares a Maven repository with HTTP header authentication. In the consumer application's `build.gradle.kts`:

```kotlin
val centralDeploymentId = providers.gradleProperty("centralDeploymentId").get()

repositories {
    maven {
        name = "centralManualTesting"
        url = uri(
            "https://central.sonatype.com/api/v1/publisher/deployment/" +
                centralDeploymentId + "/download/"
        )
        credentials(HttpHeaderCredentials::class)
        authentication {
            create<HttpHeaderAuthentication>("header")
        }
        content {
            includeGroup("com.example.platform")
        }
    }
    mavenCentral()
}

dependencies {
    implementation("com.example.platform:report-core:1.4.0")
}
```

The repository name `centralManualTesting` determines the Gradle property names used to supply HTTP header credentials:

```text
centralDeploymentId=DEPLOYMENT_ID
centralManualTestingAuthHeaderName=Authorization
centralManualTestingAuthHeaderValue=Bearer BASE64_USER_TOKEN
```

Place these values in Gradle User Home or supply them via CI's secret store/environment variables. Gradle maps project properties from variables prefixed with `ORG_GRADLE_PROJECT_`, e.g.:

```text
ORG_GRADLE_PROJECT_centralDeploymentId
ORG_GRADLE_PROJECT_centralManualTestingAuthHeaderName
ORG_GRADLE_PROJECT_centralManualTestingAuthHeaderValue
```

Never commit real values into `gradle.properties`. Use the right deployment ID and Portal token; keep tokens out of source code and build logs.

Run the consumer test:

```bash
./gradlew --refresh-dependencies clean test
```

`--refresh-dependencies` tells Gradle to refresh dependency resolution. You can use `dependencyInsight` or the `dependencies` task to inspect the selected module/version:

```bash
./gradlew dependencyInsight \
  --dependency report-core \
  --configuration runtimeClasspath
```

If testing multiple versions or completely avoiding caches from prior runs, use a dedicated CI runner/Gradle User Home for the release verification job.

## 9. Directly inspecting files from a deployment

Before configuring full Maven/Gradle builds, you can download the POM or JAR directly to confirm the endpoint, token, and relative path:

```bash
curl --fail --location \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  --output report-core-1.4.0.pom \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID/download/com/example/platform/report-core/1.4.0/report-core-1.4.0.pom"
```

Then read the POM and verify:

- GAV in the POM matches the dependency declared by the consumer.
- Version and classifiers match the release under test.
- Metadata, dependencies, scopes, and packaging match expectations.
- Artifacts download cleanly and open with appropriate tools.
- Sources/Javadoc or required classifier files are present if required by the release.

The endpoint takes `relativePath` in Maven Repository Layout. If the path omits groupId, artifactId, or version directories, Portal cannot locate the right file.

## 10. Designing meaningful consumer tests

The goal is testing the artifact from a consuming application's perspective, not merely testing the upload process.

| Test group | What to verify |
| --- | --- |
| Dependency resolution | Maven/Gradle downloads POM and JAR from the exact deployment |
| POM metadata | GAV, packaging, dependencies, scopes, exclusions, and optional flags are accurate |
| Compile/API compatibility | Consumer compiles when calling expected public APIs |
| Runtime | Class loading, resources, reflection, and service loading work |
| Transitive dependencies | Transitive dependencies resolve to expected versions without conflicts |
| Java compatibility | Bytecode/API is compatible with target JDK versions |
| Packaging | Sources/Javadoc, classifiers, and resources are packaged properly |
| Integration | Library interacts properly with frameworks, plugins, or systems consumers actually use |
| Multi-module/BOM | BOM can be imported and version alignment works if the release includes a BOM |

Use a small consumer fixture independent of the publishing project. The fixture must declare the dependency like a real user, call public APIs, load resources, and run at least one runtime test. For libraries providing plugins or extensions, test how a consumer discovers and activates that extension.

### Avoiding false positives from caches

A successful build might have pulled the artifact from Maven local, Gradle cache, or the public repository if the version already existed. To be certain you tested the exact deployment:

- Use a unique release candidate version not yet published to Central.
- Configure the test repository tied to the specific deployment ID.
- Use a dedicated Maven local repository and `-U`.
- Use Gradle `--refresh-dependencies`; when needed, run against a clean Gradle User Home.
- Verify POM/JAR were downloaded from the manual testing endpoint, rather than relying solely on a `BUILD SUCCESSFUL` task status.

Never use `mavenLocal()` as a test source for this step; the goal is verifying the exact bundle validated by Portal.

## 11. After testing: publish, fix, or drop the deployment

When consumer tests pass and an authorized person approves the release, a `USER_MANAGED` deployment in the `VALIDATED` state can be published via the Portal UI or Publisher API:

```bash
curl --request POST \
  --header "Authorization: Bearer $CENTRAL_TOKEN" \
  "https://central.sonatype.com/api/v1/publisher/deployment/$DEPLOYMENT_ID"
```

The API returns success when the publish request is accepted; continue calling the status endpoint to track `PUBLISHING` until `PUBLISHED`. Only when the state is `PUBLISHED` can you conclude the artifact has been synchronized to Maven Central.

If consumer tests fail:

1. Do not call the publish endpoint and do not click Publish in Portal.
2. Record the consumer errors, deployment ID, and related files/metadata.
3. Fix the source, POM, or build workflow.
4. Create a new bundle, upload as a new deployment, and repeat validation/manual testing.

If a deployment is `VALIDATED` yet no longer intended for release, the API allows deleting the deployment with DELETE. Deployments in the `FAILED` state can also be dropped; however, if Sonatype support is needed, keep the FAILED deployment because files can be useful for investigation.

After `PUBLISHED`, components on Central cannot be edited or deleted like regular files. If an error is discovered post-release, follow the new-version policy and notify consumers.

## 12. Common errors during manual testing

| Symptom | Possible cause | Mitigation |
| --- | --- | --- |
| Upload returns authentication error | Wrong token, used Portal password instead of User Token, or wrong header format | Generate User Token, Base64-encode token username:password pair, and send `Bearer` |
| No deployment ID returned | Bundle rejected or malformed multipart request | Check `bundle` field, archive, HTTP code, and response body |
| Status remains `VALIDATING` | Portal has not finished checks yet | Wait and re-query status; do not test before `VALIDATED` |
| Deployment `FAILED` | Bundle violated requirements or processing error | Read `errors` and Validation Results, fix bundle, create new deployment |
| Maven returns 401/403 | Server ID does not match repository ID or token not sent | Check `settings.xml`, Authorization header, and token permissions |
| Maven returns 404 | Wrong deployment ID, not yet `VALIDATED`, or wrong relative path | Check status and Maven layout in URL |
| Gradle returns 401/403 | Header credentials/authentication not configured or properties not loaded | Check repository name and `centralManualTestingAuthHeader...` properties |
| Gradle/Maven downloads cached version | Local cache or version collision with old artifact | Use unpublished version, separate Maven local repo, and `--refresh-dependencies` |
| POM resolves yet JAR fails to download | Bundle missing artifact or wrong path/classifier | Check deployment contents and uploaded file list |
| Test pulls wrong deployment | Used generic endpoint across multiple validated deployments | Use endpoint with specific deployment ID |
| Consumer tests pass yet Portal still unpublished | `VALIDATED` does not equal `PUBLISHED` | After approval, explicitly publish and confirm deployment status |

## 13. Self-check exercises

1. Why upload with `publishingType=USER_MANAGED` when the goal is testing before going public?
2. Which state indicates the bundle passed validation and can be downloaded via the manual testing endpoint?
3. How do Portal's two download endpoints differ? Why use the deployment-ID-scoped endpoint when testing a specific release?
4. Which sections must Maven configure in `settings.xml` to access the deployment repository?
5. Which credential and authentication types does Gradle use to send the `Authorization` header?
6. Why might a consumer test pass even without downloading the artifact from the newly uploaded deployment?
7. If a deployment is `VALIDATED` yet integration tests fail, which action must be avoided?
8. When can you conclude an artifact has been publicly released on Maven Central?

**Suggested answers:** (1) Because `USER_MANAGED` waits for a user to publish after validation; `AUTOMATIC` auto-publishes upon passing validation. (2) `VALIDATED`. (3) The first endpoint specifies an exact deployment; the second pulls from any validated deployment containing that file. Use a specific ID for reproducible testing. (4) A server with the `Authorization` HTTP header and a repository inside a profile; their IDs must match. (5) `HttpHeaderCredentials` with `HttpHeaderAuthentication`. (6) Because local cache, `mavenLocal()`, or Central may already hold the same GAV/version. (7) Do not call publish; fix the build and create a new deployment. (8) When the deployment state is `PUBLISHED`.

## 14. Official references

- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): uploading bundles, `publishingType`, status, publish/drop, and manual testing endpoints for Maven/Gradle.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Validation Results, manual publishing, and webhooks.
- [Sonatype Central — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/): creating a User Token for the Publisher API.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): `HttpHeaderCredentials`, `HttpHeaderAuthentication`, and supplying credentials via Gradle properties.
- [Maven — Settings Reference](https://maven.apache.org/settings.html): configuring servers, profiles, and repositories in `settings.xml`.

The manual testing workflow requires holding the deployment at `VALIDATED`, configuring Maven or Gradle to access the authenticated endpoint, and testing the dependency in an independent consumer. Only after tests pass and the release is approved should the deployment move to `PUBLISHING`; only the `PUBLISHED` state confirms the artifact is on Maven Central.
