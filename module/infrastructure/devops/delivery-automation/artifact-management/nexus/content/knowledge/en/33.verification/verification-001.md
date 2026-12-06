# Designing Upload and Download Test Suites for Each Used Format

A repository in Sonatype Nexus Repository is only considered ready when clients can perform the exact operations required by the build and release process: downloading artifacts, publishing new versions, reading back content, verifying integrity, and receiving appropriate responses when permissions are missing or policies are violated. A single successful login to the Nexus UI does not prove that Maven, npm, or Docker workflows are working.

The test suite must cover the exact formats in use, the right repository types, and the identities of each pipeline. This article guides you through designing repeatable CI checks using dedicated test artifacts, verifying upload/download results, and testing denied scenarios without modifying real release artifacts.

## 1. Define the test scope

Before writing tests, list the formats and endpoints currently used in the environment:

| Format | Typical publish target | Typical download source | Components to verify |
|---|---|---|---|
| Maven | Hosted repository for releases or snapshots | Group repository containing the required Maven hosted and proxy repositories | POM, JAR, metadata, dependencies, and deploy/read permissions |
| npm | Hosted npm repository | npm group or proxy according to organizational configuration | Package metadata, tarball, scope, token, and integrity |
| Docker | Docker hosted repository/registry connector | Configured Docker group or proxy endpoint | Login, manifest, tag/digest, layer blobs, and push/pull permissions |

Not every installation enables all three formats. Create tests only for the formats actually used by the module and environment. For each format, specify:

- Name and URL of the hosted repository used for uploads.
- Group or proxy URL used for downloads.
- URL/port of the Docker connector if applicable; the Docker registry endpoint may use a different port from the Nexus web UI.
- The CI identity used, required permissions, and where secrets are provisioned from.
- Rules for versioning, redeploy, retention/cleanup, and naming conventions for test artifacts.
- How to determine the expected checksum, digest, or integrity value.

Clearly distinguish the publish flow from the download flow. Hosted repositories typically receive uploads; group repositories typically provide a single aggregated read URL across their members. Do not grant deploy permissions on a group repository as a workaround for upload errors. Proxy repositories fetch content from upstream and are not normal publish targets for pipelines.

## 2. Shared test matrix

Each format should include the following test cases. They can be implemented as a shared pipeline with format-specific client steps.

| ID | Check | Expected result | Evidence to record |
|---|---|---|---|
| T01 | Connect and authenticate with a valid service account | Client accesses the right endpoint over TLS using provisioned credentials | Redacted URL, identity, timestamp, status |
| T02 | Upload a test artifact to the hosted repository | Upload succeeds and the server returns a success response appropriate for the client | Artifact coordinates/name, response, request ID |
| T03 | Download the uploaded artifact via the group URL used in builds | Client retrieves the exact content through the intended distribution path | Download URL, size, checksum/digest |
| T04 | Download an artifact from a proxy repository | Nexus serves a known artifact or fetches it from an allowed upstream | Repository, coordinates, request log, and client result |
| T05 | Read an artifact using a read-only account | Download succeeds; no upload permission is needed for consumers | Identity and read result |
| T06 | Upload using a read-only account | Denied according to authorization policy | Status/response and log identifying the principal |
| T07 | Access a nonexistent path or artifact | Client receives an appropriate not-found result, typically 404 | Test URL/path and response |
| T08 | Re-upload the same version when redeploy is disabled | Server rejects the request per deployment policy | Coordinates, configured policy, and returned message |
| T09 | Verify data after download | Hash/digest or integrity matches the value generated before upload | Algorithm, hash value, verified file |
| T10 | Verify permissions across hosted, proxy, and group | Each operation succeeds only on the granted repository and scope | Permission matrix and access logs |

Do not force every policy error to return the same HTTP status code. Determine expected behavior based on the Nexus configuration, version, realm, and client; store response bodies with sensitive information redacted. Some systems may conceal resource existence or return a different status code to avoid information disclosure.

## 3. Prepare test data and environment

### Use dedicated test repositories and namespaces

Create or select dedicated hosted repositories for verification, such as `maven-verification`, `npm-verification`, and `docker-verification`. The download repository should be a dedicated group, such as `maven-verification-group`, containing the test hosted repository and required proxies. Configure test repositories close to production in format, permissions, and deployment policy so results are meaningful.

Do not upload test artifacts into real release namespaces. Use a dedicated test groupId/package scope/image name and a unique version per run, such as appending a build number or commit ID. This avoids collisions between concurrent jobs and avoids depending on redeploy.

Prepare two identities:

- **Publisher:** has upload permission on the test hosted repository and read permission needed for verification.
- **Consumer:** has read-only permission on the group/proxy; has no upload or delete permissions.

If negative permission tests are needed, use a third identity without publish permissions or a clearly configured test token. Avoid intentionally using an administrator account to run the entire suite, as that masks missing privileges on real service accounts.

### Manage secrets and test data

Credentials must be retrieved from the CI secret store. Do not place tokens, passwords, or `Authorization` headers directly in scripts, logs, URLs, or parameters saved in pipeline artifacts. Restrict read permissions on temporary configuration files and remove files containing secrets after the job finishes.

Each run should record:

- Commit/build ID and execution timestamp.
- Nexus endpoint, repository name, and format.
- Maven/npm/Docker client version.
- Service account identity, without logging secrets.
- Test coordinates or image tag/digest.
- Upload result, download result, status, checksum, and request/correlation ID if available.

Set a TTL or cleanup policy for test data. Cleanup should target only the namespace and versions created by the job, with verification before deletion. Do not use delete operations in basic tests if delete permission is not required for the service account.

## 4. Maven verification

### Test upload to the hosted repository

Create a small test artifact with unique coordinates, for example:

```text
groupId:    com.example.nexuscheck
artifactId: upload-smoke
version:    1.0.0-ci.12345
packaging:  jar
```

You can use the Maven Deploy Plugin to publish a JAR and POM to the hosted repository:

```bash
mvn deploy:deploy-file -DgroupId=com.example.nexuscheck -DartifactId=upload-smoke -Dversion=1.0.0-ci.12345 -Dpackaging=jar -Dfile=target/upload-smoke.jar -DgeneratePom=true -DrepositoryId=nexus-verification -Durl=https://nexus.example.com/repository/maven-verification/
```

In `settings.xml`, declare `<server><id>nexus-verification</id></server>` with credentials sourced from CI secrets. Ensure the Maven Deploy Plugin version is managed and downloadable through the configured plugin repository. Replace the example coordinates, file, and URL with your environment's test values.

The upload result must include a success response from the client and the artifact appearing in the hosted repository. Verify both the POM and the JAR, not just the primary file. When publishing a release, use a new version for each run; when testing a snapshot, also verify snapshot metadata and update behavior matching the snapshot policy.

### Test download through the group repository

Perform the download using a fresh Maven local repository to prevent stale artifacts in `~/.m2` from causing a false pass:

```bash
mvn -Dmaven.repo.local=/tmp/m2-nexus-verification org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get -Dartifact=com.example.nexuscheck:upload-smoke:1.0.0-ci.12345 -Dtransitive=false
```

Ensure Maven settings mirror download repositories to the verification group endpoint. Check Nexus request logs to confirm the artifact was served through the group, and inspect the JAR/POM files in the temporary local repository. If a test only downloads directly from the hosted URL, it has not verified the path used by real consumers.

To verify content, compute SHA-256 on the original file before upload and on the downloaded file afterward:

```bash
sha256sum target/upload-smoke.jar
sha256sum /tmp/m2-nexus-verification/com/example/nexuscheck/upload-smoke/1.0.0-ci.12345/upload-smoke-1.0.0-ci.12345.jar
```

Both values must match. On Windows, you can use `Get-FileHash -Algorithm SHA256`. Note that the files being compared must be the exact artifact uploaded, not a file rebuilt a second time.

### Test proxy and permissions

Select a Maven dependency already allowed from upstream, avoiding unstable or frequently changing dependencies as fixtures. Download it through the group and verify proxy logs show Nexus contacting upstream when needed. Next, test with a read-only consumer. Use the publisher to confirm uploads to the test hosted repository succeed; use the consumer to confirm uploads are denied.

## 5. npm verification

### Configure registry and scope

Identify the npm hosted endpoint for publishing and the group/proxy endpoint for installing packages. For scoped packages, verify the scope configuration points to the right Nexus URL. Since `.npmrc` may contain tokens, create it in a temporary workspace and retrieve tokens from the secret store.

Example publish configuration for a job:

```ini
registry=https://nexus.example.com/repository/npm-verification/
//nexus.example.com/repository/npm-verification/:_authToken=${NEXUS_NPM_TOKEN}
always-auth=true
```

The authentication path in `.npmrc` must match the host and path of the registry endpoint. For downloads through a group, use the group URL as `registry` for the consumer and configure the corresponding read token if the repository requires authentication. Do not use a publish token in pipelines that only install dependencies.

### Test package upload

Prepare a test package with a unique name and version, such as `@nexus-check/smoke-12345@1.0.0`. Verify `name`, `version`, and contents in `package.json`, then publish to the hosted npm repository:

```bash
npm publish --registry=https://nexus.example.com/repository/npm-verification/
```

The client must report a successful publish. Confirm package metadata appears in the hosted repository via the UI or an appropriate metadata read command. Do not reuse an old version if the deployment policy prohibits replacement.

### Test download and integrity

Create a fresh test directory without `node_modules` and use a temporary npm cache:

```bash
npm view @nexus-check/smoke-12345@1.0.0 --registry=https://nexus.example.com/repository/npm-verification-group/

npm pack @nexus-check/smoke-12345@1.0.0 --registry=https://nexus.example.com/repository/npm-verification-group/ --cache=/tmp/npm-nexus-verification-cache
```

Check the generated tarball and verify Nexus logs record the request to the group repository. `npm pack` verifies fetching a specific tarball; to verify the full dependency install flow, create a test project declaring this dependency and run `npm install` or `npm ci` against the group registry with a fresh cache. Compare `integrity` in the lockfile or metadata against the received tarball.

If `npm view` succeeds but `npm pack` fails, metadata may exist while the tarball cannot be downloaded or the tarball URL in metadata does not match the current endpoint. Check the returned URL, read permissions, and proxy logs; do not conclude a package is ready based solely on metadata.

## 6. Docker registry verification

Docker uses a registry connector that may run on a separate port. Identify the exact hostname/port for the Docker client; do not assume the Nexus web UI URL is the registry endpoint.

### Test login and push

Build a small test image using a unique tag:

```bash
docker build -t nexus.example.com:18443/verification/smoke:ci-12345 .
docker login nexus.example.com:18443
docker push nexus.example.com:18443/verification/smoke:ci-12345
```

In CI, pass passwords via stdin or a credential helper rather than placing them directly in commands or logs. For example:

```bash
printf '%s' "$NEXUS_DOCKER_PASSWORD" | docker login nexus.example.com:18443 --username "$NEXUS_DOCKER_USER" --password-stdin
```

Ensure the publisher has push permission on the Docker hosted repository and that the repository allows the tag per policy. Verify push success via the client response and Nexus logs. Do not use real release tags for smoke tests.

### Test pull and digest

After pushing, pull the image through the Docker group/proxy endpoint that workloads will use:

```bash
docker pull nexus.example.com:18444/verification/smoke:ci-12345
docker image inspect nexus.example.com:18444/verification/smoke:ci-12345
```

Compare the digest returned by the registry with the digest of the pushed image. You can use `docker buildx imagetools inspect` to inspect the manifest and digest from the registry if the client/plugin supports it. For multi-architecture images, verify the manifest list and every required deployment platform; pulling successfully on one architecture does not prove every platform has its required layers.

To verify content independently of mutable tags, record the digest and pull by digest when the endpoint supports it. Record the digest from registry/client output and ensure runtime nodes can reach the same endpoint.

## 7. Negative testing and access control

Negative tests confirm that Nexus properly rejects disallowed operations. Run them in test repositories using dedicated accounts:

| Scenario | How to test | What to confirm |
|---|---|---|
| Invalid or expired credentials | Call the endpoint with an invalid test token | Client is not authenticated; record status/challenge and log identifying the principal |
| Read-only consumer | Attempt to upload a new artifact as the consumer | Upload is denied while valid downloads still succeed |
| Repository with redeploy disabled | Re-upload the same published coordinates/version | Nexus rejects per deployment policy and the original artifact remains intact |
| Nonexistent artifact | Download a random coordinate/path in the test namespace | Receives an appropriate not-found response; not confused with auth or connection errors |
| Wrong repository/format | Use an incorrect endpoint in a controlled test | Request is rejected or not found; logs show the actual endpoint hit |

Do not run invalid-credential tests with an administrative account used for other tasks; do not attempt redeploy against real release artifacts; do not use delete operations to prove permissions without approval. If a reverse proxy or SSO sits in front of Nexus, responses may be generated by that upstream layer. Cross-check logs to identify which component rejected the request.

A thorough permission check also verifies boundaries: consumers can read from the group, publishers can write to hosted, consumers cannot write to hosted, and non-administrative users cannot alter repository settings. Testing only positive operations with an admin account does not prove the permission model works properly.

## 8. Integrate the test suite into CI/CD

Order steps so failures are detected at the nearest layer:

1. **Preflight:** check DNS/TLS to Nexus, confirm endpoints, and fetch credentials from the secret store.
2. **Upload smoke artifact:** publisher creates an artifact/package/image with a unique name or version and publishes it to the test hosted repository.
3. **Download via consumer path:** use the consumer identity and the group/proxy endpoint matching build/runtime configuration.
4. **Integrity:** compare SHA-256, npm integrity, or Docker digest against the pre-upload value.
5. **Permission checks:** run negative checks in a dedicated permission verification job; not every application build needs to test invalid credentials.
6. **Evidence:** store status, coordinates, redacted URLs, checksum/digest, request ID, and timestamps.
7. **Cleanup:** remove only job-created test data according to namespace/version and configured retention.

Example pass condition for a format:

```text
PASS if:
  upload_to_hosted == success
  download_from_group == success
  downloaded_integrity == uploaded_integrity
  consumer_upload == denied
  nexus_request_log_contains_expected_requests == true
```

Do not mark a run as passed solely because the upload command returned exit code 0. Downloads and content verification must complete. For periodic verification pipelines, run the full suite after Nexus upgrades, permission changes, reverse proxy/TLS changes, repository group edits, or client updates. Lightweight smoke tests can run more frequently, while negative and cleanup tests should run on a separate schedule to avoid unnecessary load or side effects.

## 9. Common troubleshooting in the test suite

| Symptom | Likely cause | How to investigate |
|---|---|---|
| Upload fails but download succeeds | Consumer endpoint is valid; publisher lacks permissions or uses the wrong hosted URL | Check credentials, roles/privileges, server ID, deployment policy, and repository format |
| Upload succeeds but download via group fails | Hosted repo is missing from the group, wrong member order/path, or consumer lacks permissions | Check group membership, client URL, and read privileges |
| npm metadata exists but tarball fails to download | Tarball missing, wrong tarball URL, or proxy/upstream failure | Check dist/tarball metadata, request logs, and hosted/proxy contents |
| Docker push succeeds but pull from group fails | Group/connector uses a different endpoint, missing pull permissions, or manifest/layers unavailable | Check connector, repository group, digest, and manifest/blob logs |
| Downloaded hash mismatch | Artifact altered, wrong version/path downloaded, or corrupted data | Halt release, preserve evidence, check coordinates/digest and logs; do not auto-accept the file |
| Test passes on developer machine but fails in CI | Different settings, `.npmrc`, Docker credential helper, cache, or environment variables | Compare user, effective configuration, network route, and runner client version |

When a checksum or digest mismatch occurs, treat it as a critical integrity failure. Do not proceed with publishing artifacts that depend on corrupted data; retain hashes, request IDs, and logs for investigation. If the cause was downloading the wrong version, fix the coordinates or endpoint and re-run from scratch with a fresh test artifact.

## 10. Completion criteria and reporting

The test suite is considered operational when each used format has:

- Documented hosted upload endpoints and group/proxy download endpoints.
- Separate publisher and consumer identities with least privilege.
- Upload, download, integrity, and policy rejection tests.
- Uniquely identified test artifacts with controlled retention and cleanup.
- Sufficient logging to trace requests without exposing secrets.
- CI reporting that clearly distinguishes authentication, authorization, repository/path, policy, upstream, and server errors.

Each run report should include format, repository, client version, build ID, coordinates/tag/digest, per-test results, expected/actual hashes, request ID, and links to sanitized logs. Track upload/download duration trends and error rates to catch degradation before release pipelines are impacted.

With Sonatype Nexus Repository, end-to-end verification must exercise the exact hosted, proxy, or group repositories used by real pipelines. A single successful upload only proves the publisher can write data; only when the consumer retrieves the exact content and permission/integrity checks pass is there full operational evidence for the artifact distribution flow.
