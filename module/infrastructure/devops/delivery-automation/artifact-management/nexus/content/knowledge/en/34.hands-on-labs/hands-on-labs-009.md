# Testing Caching, Permissions, and Common Publishing Errors

This hands-on lab sets up an isolated Nexus Repository Manager (Nexus) environment to test three common operational scenarios: a proxy repository caching content from upstream, users granted only the permissions they require, and a pipeline handling artifact publishing errors. Learners will create test repositories, use Maven/npm/Docker clients to generate traffic, observe results in Nexus, and record evidence.

Operations are designed for a dedicated lab instance or sandbox repository. Never modify cache, permissions, deployment policies, or data on a Nexus instance serving production to complete this lab.

## 1. Expected Outcomes

After completing this lab, learners will be able to:

- Distinguish hosted, proxy, and group repositories through download and publishing behavior.
- Warm up a Maven proxy cache, inspect stored assets, and explain the effects of cache age, metadata age, and negative cache.
- Create consumer and publisher accounts with repository-scoped permissions; prove that read, upload, and delete operations are allowed or denied according to policy.
- Publish a Maven artifact to a hosted repository, inspect metadata, and re-download the artifact.
- Reproduce errors involving invalid credentials, missing permissions, mismatched version policies, wrong endpoints, and redeploying release versions.
- Identify equivalent verification steps for npm and Docker registries.
- Consolidate evidence to determine whether a publish succeeded or the pipeline must stop.

## 2. Lab Environment Setup

### 2.1. Required components and permissions

Prepare:

| Component | Requirement |
|---|---|
| Nexus Repository Manager | A dedicated Nexus 3 instance for the lab; admin account used only to create repositories, roles, and users |
| Maven client | Maven 3.x and a JDK compatible with the sample project |
| npm client | Node.js and npm; needed only for the npm extension |
| Docker client | Docker Engine or Docker Desktop; needed only for the Docker extension |
| Verification tools | `curl`, web browser, and a SHA-256 tool such as `sha256sum` or `Get-FileHash` |
| Connection info | HTTPS URL of Nexus, lab accounts, and trusted CA if the instance uses internal certificates |

Create a valid DNS name or HTTPS URL with a trusted certificate beforehand. If the lab uses an internal CA, install the CA into the client trust store. Do not disable TLS verification or use `curl -k` to bypass certificate errors.

### 2.2. Repository diagram

Create Maven repositories with the following names (other names may be used, but substitute them consistently across all examples):

~~~text
                         +------------------------+
                         |     Maven Central      |
                         |  https://repo.maven... |
                         +-----------+------------+
                                     |
                                     v
                         +------------------------+
                         | maven-central-proxy    |
                         | Type: proxy            |
                         +-----------+------------+
                                     |
                                     v
+--------------------+     +------------------------+
| maven-releases     |---->|                        |
| Type: hosted       |     | maven-public           |
| Version: Release   |     | Type: group            |
+--------------------+     | Members:               |
                           | maven-releases         |
+--------------------+     | maven-central-proxy    |
| maven-snapshots    |     +-----------+------------+
| Type: hosted       |                 |
| Version: Snapshot  |                 v
+--------------------+           Maven clients
~~~

Configure in **Administration → Repository → Repositories** (menu names may vary by version):

| Repository | Recipe/type | Key settings |
|---|---|---|
| `maven-central-proxy` | Maven 2 (proxy) | Remote storage: `https://repo.maven.apache.org/maven2/` |
| `maven-releases` | Maven 2 (hosted) | Version policy: Release; Deployment policy: Disable redeploy |
| `maven-snapshots` | Maven 2 (hosted) | Version policy: Snapshot; deployment policy suitable for snapshots |
| `maven-public` | Maven 2 (group) | Members: `maven-releases`, `maven-central-proxy` |

Place `maven-releases` before the proxy in the group member list so internal content takes precedence when coordinates overlap. Do not include `maven-snapshots` in this lab's public group; snapshot publishing clients must use the dedicated snapshot endpoint.

Export the lab URLs into environment variables. Bash example:

~~~bash
export NEXUS_URL="https://nexus.lab.example"
export MAVEN_GROUP_URL="$NEXUS_URL/repository/maven-public/"
export MAVEN_RELEASES_URL="$NEXUS_URL/repository/maven-releases/"
export MAVEN_SNAPSHOTS_URL="$NEXUS_URL/repository/maven-snapshots/"
~~~

PowerShell example:

~~~powershell
$NEXUS_URL = "https://nexus.lab.example"
$MAVEN_GROUP_URL = "$NEXUS_URL/repository/maven-public/"
$MAVEN_RELEASES_URL = "$NEXUS_URL/repository/maven-releases/"
$MAVEN_SNAPSHOTS_URL = "$NEXUS_URL/repository/maven-snapshots/"
~~~

Do not place passwords in project files, Git, or logged commands. Obtain credentials from a secret store or lab session environment variables.

## 3. Exercise 1 — Observing the Proxy Cache

### 3.1. Warm up the cache with a real artifact

Open Nexus in a browser and go to **Browse**. Before the first download, check `maven-central-proxy` to confirm the test coordinates are not yet in the cache.

Use a known public POM on Maven Central to issue a request through the group:

~~~bash
curl --fail --location \
  --output commons-lang3-3.14.0.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom

sha256sum commons-lang3-3.14.0.pom
~~~

If using PowerShell:

~~~powershell
$POM_URL = "$($MAVEN_GROUP_URL)org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
Invoke-WebRequest -Uri $POM_URL -OutFile .\commons-lang3-3.14.0.pom
Get-FileHash .\commons-lang3-3.14.0.pom -Algorithm SHA256
~~~

Reopen `maven-central-proxy` in Browse and locate the path `org/apache/commons/commons-lang3/3.14.0`. Confirm the component/asset has appeared. Record the asset name, size, and checksum if displayed by the UI/API.

Send the same request again:

~~~bash
curl --fail --location \
  --output commons-lang3-3.14.0-second.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom

sha256sum commons-lang3-3.14.0.pom commons-lang3-3.14.0-second.pom
cmp commons-lang3-3.14.0.pom commons-lang3-3.14.0-second.pom
~~~

Both files must have identical contents. This result confirms the client receives the exact same content through the group endpoint; browsing the proxy repository proves Nexus cached the asset from upstream.

### 3.2. Inspect cache configuration

Open the `maven-central-proxy` configuration and note the relevant fields:

- **Maximum component age**: how long Nexus waits before revalidating a cached component against upstream.
- **Maximum metadata age**: how long proxy repository metadata is cached.
- **Negative cache** and not-found TTL: affects subsequent requests for items previously reported as not found.

Field names and defaults depend on the Nexus version. Do not apply one fixed number to every system. In the lab, change one setting at a time, record the old value, observe behavior, and restore it after testing.

Distinguish three cases:

1. **Cached:** the artifact was previously downloaded successfully. Nexus can serve cached content when upstream is temporarily unreachable, depending on cache state and policy.
2. **Uncached:** Nexus must fetch the artifact from upstream. If upstream is unavailable, the client may receive a download error.
3. **Negative cache:** a not-found result may be remembered for the configured duration. If the artifact was just added upstream, the proxy may continue returning not found until the cache expires or is invalidated via a supported admin action.

Do not intentionally disrupt Maven Central to simulate an outage. If you need to test outage/negative cache behavior, use a lab-controlled test HTTP upstream and alter proxy settings only inside the sandbox.

### 3.3. Compare access via proxy vs. group

Download the same POM directly via the proxy and via the group:

~~~bash
curl --fail --location \
  --output via-proxy.pom \
  "$NEXUS_URL/repository/maven-central-proxy/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"

curl --fail --location \
  --output via-group.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom

sha256sum via-proxy.pom via-group.pom
~~~

If one path is inaccessible due to permission policy, note that result and use the group endpoint as the primary consumption endpoint. Application clients usually only need the group URL; operators still need to identify member repositories when tracing an artifact's source.

**Checkpoint questions:** Why does the second download still succeed when upstream is slow? What differs between a cached asset and coordinates never requested before? How can negative caching delay visibility of an asset newly published upstream?

## 4. Exercise 2 — Creating Users and Verifying Permissions

### 4.1. Create task-based roles

Go to **Administration → Security → Roles** and create two test roles. Repository privileges in Nexus 3 typically follow `nx-repository-view-{format}-{repository}-{action}`; select the exact privileges from your instance's UI.

| Role | Privileges to grant | Purpose |
|---|---|---|
| `LAB_MAVEN_CONSUMER` | `nx-repository-view-maven2-maven-public-browse`, `nx-repository-view-maven2-maven-public-read` | Search and download artifacts through the group |
| `LAB_MAVEN_PUBLISHER` | `nx-repository-view-maven2-maven-public-browse`, `nx-repository-view-maven2-maven-public-read`, `nx-repository-view-maven2-maven-releases-browse`, `nx-repository-view-maven2-maven-releases-read`, `nx-repository-view-maven2-maven-releases-add` | Read through the group and publish new artifacts to hosted release |

Publishers do not need `delete` permission to release new artifacts. Add `edit` only if a specific workflow must update mutable resources and has been reviewed. Never grant global administrative privileges to these accounts.

Create two separate users, e.g., `lab-consumer` and `lab-publisher`, and assign the respective roles. Admin accounts are used only for initial setup and troubleshooting. If the instance enables anonymous access, record that state before testing; do not change global anonymous settings on a shared system.

### 4.2. Test the consumer

Sign in or configure the client as `lab-consumer`, then download the POM through `maven-public`. Example:

~~~bash
curl --fail --location \
  --user "$LAB_CONSUMER_USER:$LAB_CONSUMER_PASSWORD" \
  --output consumer-test.pom \
  "$MAVEN_GROUP_URL"org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

Expected result: the consumer downloads the artifact through the group.

Next, make a copy `settings-consumer.xml` of the Maven settings file from section 5.2 and set the consumer username for server IDs `nexus-public`, `nexus-releases`, and `nexus-snapshots`. Run `mvn --settings settings-consumer.xml --batch-mode clean deploy` on the sample project. Expected result: publishing to `maven-releases` is denied because the consumer only has read permissions on the group. Do not treat a download failure as proof of upload restrictions; you must test the actual write operation to confirm.

### 4.3. Test the publisher

Use `lab-publisher` to download an existing artifact through the group and publish a new version to `maven-releases`. Expected results:

- Can read permitted content.
- Can upload a new component to hosted release.
- Cannot delete assets.
- Lacks administration rights on repositories or other users.

Attempt direct access to `maven-snapshots` and other repositories not granted to the role. Results must match the instance's denial policy.

HTTP status codes may be 401 when unauthenticated or credentials are invalid, and 403 when authenticated but lacking permission. Some endpoints or configurations may mask resources and return 404. Combine client output, active account, role privileges, and Nexus logs rather than drawing conclusions from a single HTTP code.

### 4.4. Expected results matrix

| Account | Download via `maven-public` | Publish to `maven-releases` | Delete asset |
|---|---:|---:|---:|
| Consumer | Allowed | Denied | Denied |
| Publisher | Allowed | Allowed | Denied |
| Unauthenticated | Per anonymous policy; lab default should deny | Denied | Denied |
| Administrator | Allowed | Allowed | May be allowed per admin rights |

Record the user, role, repository, operation, expected outcome, and actual outcome. If the publisher can delete assets or the consumer can publish, stop the lab and fix the roles before continuing.

## 5. Exercise 3 — Publishing with Maven and Reproducing Errors

### 5.1. Create a test project

Create a minimal Maven project with the structure:

~~~text
cache-permission-demo/
├── pom.xml
├── settings-lab.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── acme/
                    └── lab/
                        └── Demo.java
~~~

Contents of `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.lab</groupId>
  <artifactId>cache-permission-demo</artifactId>
  <version>1.0.0</version>
  <packaging>jar</packaging>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.lab.example/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.lab.example/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-deploy-plugin</artifactId>
        <version>3.1.3</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Replace `nexus.lab.example` with your lab hostname. Contents of `Demo.java`:

~~~java
package com.acme.lab;

public class Demo {
    public static String message() {
        return "Nexus cache and permissions lab";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 5.2. Configure Maven credentials

Create `settings-lab.xml` locally; do not commit this file. Example structure:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>LAB_PUBLISHER_USERNAME</username>
      <password>INJECT_FROM_SECRET_STORE</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>LAB_PUBLISHER_USERNAME</username>
      <password>INJECT_FROM_SECRET_STORE</password>
    </server>
    <server>
      <id>nexus-public</id>
      <username>LAB_PUBLISHER_USERNAME</username>
      <password>INJECT_FROM_SECRET_STORE</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.lab.example/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Values in the example are placeholders. Generate a temporary file using CI secret injection or populate credentials in a controlled lab environment; restrict file read permissions and delete the file after the lab. The `id` in `servers` must match the `id` Maven uses for the mirror or `distributionManagement`. The publishing file puts the publisher in both `nexus-public` and `nexus-releases`; when testing the consumer, create `settings-consumer.xml` with the same server IDs but swap in consumer credentials. Never store passwords in `pom.xml`.

### 5.3. Publish the release version

Authenticate as the publisher, then run from the project directory:

~~~bash
mvn --settings settings-lab.xml --batch-mode clean deploy
~~~

Expected results:

- Maven builds the JAR and POM.
- Nexus receives the component `com.acme.lab:cache-permission-demo:1.0.0`.
- Repository `maven-releases` displays the corresponding assets.
- The publisher does not need delete permissions to complete the upload.

In Nexus Browse, open `maven-releases` and check the path:

~~~text
com/acme/lab/cache-permission-demo/1.0.0/
~~~

Re-download the JAR from the repository and compute SHA-256:

~~~bash
curl --fail --location \
  --user "$LAB_CONSUMER_USER:$LAB_CONSUMER_PASSWORD" \
  --output downloaded-cache-permission-demo-1.0.0.jar \
  "$MAVEN_GROUP_URL"com/acme/lab/cache-permission-demo/1.0.0/cache-permission-demo-1.0.0.jar

sha256sum target/cache-permission-demo-1.0.0.jar \
  downloaded-cache-permission-demo-1.0.0.jar
~~~

Both checksums must match. If not, stop and verify the URL, coordinates, build file, and repository before proceeding.

### 5.4. Reproduce four publishing errors

Execute each scenario one at a time in the sandbox. After each attempt, record the Maven log, Nexus result, and root cause.

| Error to reproduce | Safe reproduction method | Signals to observe |
|---|---|---|
| Invalid credentials | Use a test settings file with a wrong password or nonexistent user | Authentication fails; check server `id`, username, and issued secret |
| Missing write permission | Run `mvn deploy` to `maven-releases` using `lab-consumer` | Upload denied; consumer can still read via group |
| Mismatched version policy | Change version to `1.0.1-SNAPSHOT` while keeping release URL, or use release version with snapshot endpoint | Nexus rejects because version violates repository policy |
| Release redeploy | Republish the same coordinates `1.0.0` while `maven-releases` has Disable redeploy | Nexus rejects overwriting an existing version; release a new version per process |

Do not alter a production repository's deployment policy to run tests. For the redeploy error, do not re-enable overwrite to make the command pass; instead increment the version, e.g. `1.0.1`, and publish as a new release after updating the POM.

Other errors to recognize:

- URL with wrong repository name or missing `/repository/`: endpoint returns not found or method error.
- Maven `server id` does not match `distributionManagement id`: client fails to send proper credentials even when username/password appear correct.
- Project fails to produce JAR/POM: error occurred during build before Nexus received an upload.
- Upload succeeds but client cannot download: check read permissions, group membership, repository URL, and metadata.

## 6. Extension Exercises — npm and Docker

You may perform one or both sections below if your lab has the corresponding repositories configured.

### 6.1. npm hosted and proxy

Create `npmjs-proxy` pointing to `https://registry.npmjs.org/`, `npm-hosted` for internal packages, and `npm-group` containing both repositories. Use the group endpoint to install public packages; use hosted to publish internal packages.

Test caching by querying a public package/version through the group, e.g.:

~~~bash
npm view lodash@4.17.21 version \
  --registry="https://nexus.lab.example/repository/npm-group/"
~~~

Open Browse on `npmjs-proxy` to confirm metadata/tarballs were cached in the representation used by your Nexus version.

Create an internal scoped package, such as `@lab/cache-permission-demo`, at version `1.0.0`. Configure the scope to point to `npm-hosted` in `.npmrc`:

~~~ini
@lab:registry=https://nexus.lab.example/repository/npm-hosted/
~~~

Authenticate with the npm registry using the method supported by your lab's Nexus version and npm client. Do not place real tokens or passwords into a committed `.npmrc` file. Inspect package contents before publishing:

~~~bash
npm pack --dry-run
npm publish --registry="https://nexus.lab.example/repository/npm-hosted/"
~~~

After publishing, verify metadata and version:

~~~bash
npm view @lab/cache-permission-demo@1.0.0 \
  name version dist.tarball dist.integrity \
  --registry="https://nexus.lab.example/repository/npm-hosted/"
~~~

Attempt to publish the same version again when policy disallows redeploy. Record the error, check the role's `add`/`edit` privileges, and use a new version for the next release.

### 6.2. Docker hosted registry

Create a Docker hosted repository in the Nexus sandbox. Configure an HTTPS endpoint via a connector port or reverse proxy according to your lab architecture; document the exact hostname and port Docker clients must use. Do not assume all Nexus instances use the same port or URL path.

Log in to the registry endpoint:

~~~bash
docker login nexus.lab.example:18443
~~~

Tag and push a test image (replace endpoint with your actual connector):

~~~bash
docker pull busybox:1.36
docker tag busybox:1.36 nexus.lab.example:18443/lab/cache-permission-demo:1.0.0
docker push nexus.lab.example:18443/lab/cache-permission-demo:1.0.0
~~~

Confirm the image appears in Browse and record the manifest digest. Verify the role has push permissions on the hosted repository without delete permissions. Try pushing with the consumer account to confirm denial.

Common errors include wrong endpoint/port, untrusted TLS certificate, invalid credentials, missing push rights, invalid tags, or repository not configured for the mode required by the Docker client. The message `server gave HTTP response to HTTPS client` usually indicates client and endpoint disagree on TLS; fix the endpoint/certificate configuration in the sandbox rather than disabling TLS verification.

## 7. Symptom-Based Troubleshooting

| Symptom | Cause category | What to check |
|---|---|---|
| Proxy returns 502/503 or timeout | Upstream unavailable, DNS, network proxy, or TLS | Check Remote Storage URL, DNS, outbound network, and Nexus request logs |
| Artifact exists upstream but proxy returns not found | Negative cache or metadata cache not yet expired | Check negative cache, metadata age, and version-specific invalidate/refresh state |
| First download slow, subsequent ones faster | First request had to fetch from upstream; later ones may use cache | Compare timings, check asset in proxy repository, and repeat the exact URL |
| GET denied | Anonymous/authentication or missing browse/read | Verify user, roles, privileges on exact repository and group |
| Upload returns 401/403 | Invalid credentials or missing privilege | Match Maven server ID, active user, and `add/edit` privileges |
| Release upload rejected despite valid credentials | Wrong version policy or redeploy locked | Check for `-SNAPSHOT` suffix, target repository, and deployment policy |
| Maven build succeeds but publish fails | Wrong `distributionManagement`, endpoint, or write permissions | Check deploy plugin logs and upload URL |
| Docker push fails while pull succeeds | Role has only read permissions or wrong connector | Check `add/edit` privileges, push endpoint, and TLS config |
| npm install works but npm publish fails | Client targeting group/proxy for publish or user lacks hosted rights | Use hosted endpoint for publish; check scoped registry and roles |

When diagnosing, gather at minimum: timestamp, client and version, repository URL, coordinates/path, account/role (no secrets), operation, error code, client message, and corresponding Nexus logs. Distinguish pre-connection errors, authentication errors, authorization errors, policy errors, and upstream errors.

## 8. Evidence and Completion Criteria

Create a lab report with the following columns:

| Item | Evidence to record | Acceptance criteria |
|---|---|---|
| Proxy cache | URL, first/second download timestamps, asset in Browse, checksum | Artifact downloads and is cached in proxy |
| Group repository | Group URL and client output | Client reads through group endpoint per policy |
| Consumer role | Role/privileges and test GET/PUT results | Can read; publish and delete are denied |
| Publisher role | Role/privileges and test publish/delete results | Can publish new assets; cannot delete assets |
| Maven release | `mvn deploy` log, coordinates, assets, re-downloaded SHA-256 | Metadata accurate and checksums match |
| Publish failure | Logs for each invalid credential/permission/policy/redeploy case | Accurately identifies root cause and remediation |
| npm/Docker (if done) | Client commands, endpoints, version/tag, metadata/digest | Read/publish match assigned permissions and repositories |

The lab passes when the learner can explain artifact sourcing through proxy/group, prove the permission matrix, successfully publish and re-download a Maven release, and classify the reproduced errors. The npm and Docker sections should be marked clearly as completed or not applicable.

## 9. Sandbox Cleanup

After saving evidence:

1. Delete temporary credential files and log out Docker/npm clients if personal accounts were used.
2. Revoke or disable lab users when no longer needed.
3. Delete test repositories and lab data per sandbox governance procedures; confirm no other users rely on them.
4. If blob store space must be reclaimed, follow the cleanup/compaction procedures supported by your Nexus version and lab maintenance window. Deleting a component from the UI does not immediately reclaim blob store space.
5. Do not delete shared caches or artifacts outside lab scope.
