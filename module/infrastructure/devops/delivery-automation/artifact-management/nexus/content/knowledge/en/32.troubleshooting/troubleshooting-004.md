# Handling Denied Release Overwrites or Version Policy Mismatches

In a build and release pipeline, Sonatype Nexus Repository receives artifacts from CI/CD, stores released versions, and distributes them to development teams. In the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` module, operators need to understand why a deploy was rejected before altering repository settings. Two common causes are that an artifact was sent to a repository with an incompatible **Version Policy**, or the repository already holds that version and **Deployment Policy** blocks redeployment.

These two policies solve different problems. Version Policy determines which version types a Maven repository accepts; Deployment Policy controls writing existing components in a hosted repository. Changing the wrong policy can mask configuration mistakes and undermine the reliability of released artifacts.

## 1. Distinguish Version Policy and Deployment Policy

### Maven Version Policy

Version Policy is a property of Maven 2 format repositories. Nexus supports three options:

| Value | Accepted Versions | Purpose |
|---|---|---|
| `Release` | Versions not ending with `-SNAPSHOT`, e.g., `2.4.0` | Stores stable releases. |
| `Snapshot` | Versions ending with `-SNAPSHOT`, e.g., `2.5.0-SNAPSHOT` | Stores in-development builds that can be updated across snapshot deploys. |
| `Mixed` | Both release and snapshot | Used when there is a clear operational reason to store both types in one repository. |

Nexus checks the version type on incoming requests. If `2.5.0-SNAPSHOT` is sent to a repository with `Release` policy, the request may be rejected with HTTP 400 and a message like `Repository version policy: RELEASE does not allow metadata in path ...`. Conversely, a release version sent to a snapshot-only repository is also rejected.

In Maven, the `-SNAPSHOT` suffix signals Maven and the repository manager to treat the version as a development build. A version like `2.5.0-rc.1` is not automatically a Maven snapshot; a version is only treated under snapshot policy when it ends with `-SNAPSHOT`. When deploying `2.5.0-SNAPSHOT`, Maven generates unique snapshot asset filenames containing timestamps and build numbers while updating metadata so clients can still request `2.5.0-SNAPSHOT`. For example, a specific artifact might look like `2.5.0-20261130.110500-3`. Subsequent builds generate new timestamps without overwriting the exact prior snapshot file.

### Hosted Repository Deployment Policy

Deployment Policy controls whether clients can write or overwrite components in a hosted repository. Nexus provides three options:

| Value | Behavior |
|---|---|
| `Disable redeploy` | Default. A component may be deployed only once; subsequent deploys of the same component are rejected. |
| `Allow redeploy` | Allows redeploying and overwriting existing components. |
| `Read-only` | Prohibits deploying new components or redeploying existing ones. |

This policy applies to hosted repositories. In Maven, the same `groupId:artifactId:version` coordinates identify a component. For instance, `com.acme:payment-client:2.4.0` must continue to represent the exact same content once released. `Disable redeploy` protects that immutability, preventing two different builds from publishing under the same version and causing CI machines or developers to receive inconsistent cached contents.

**Do not confuse them:** if a snapshot version is accidentally sent to a release repository, fix the routing or version; enabling `Allow redeploy` does not resolve a Version Policy mismatch. If a release already exists and the repository blocks updating it, resolve the duplicate component issue; switching Version Policy to `Mixed` will not enable overwrites either.

## 2. Designing Maven Repositories for Releases and Snapshots

A common design separates two hosted repositories:

```text
maven-releases (hosted)
  Version Policy: Release
  Deployment Policy: Disable redeploy

maven-snapshots (hosted)
  Version Policy: Snapshot
  Deployment Policy: per environment policy

maven-public (group)
  Members: maven-releases, maven-snapshots, maven-central
  Used to resolve dependencies
```

A group repository typically provides one unified URL for clients to download dependencies. Maven should deploy directly to the hosted repository matching the version type. Do not point `distributionManagement` to the dependency-reading group if the goal is publishing Maven artifacts.

In `pom.xml`, declare separate release and snapshot endpoints:

```xml
<project>
  <version>2.5.0-SNAPSHOT</version>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.com/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.com/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Maven selects `<snapshotRepository>` when the project version ends with `-SNAPSHOT`; release versions use `<repository>`. The `id` value must match the `id` in the `servers` section of `settings.xml`:

```xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>CI_SECRET_NEXUS_RELEASE_USER</username>
      <password>CI_SECRET_NEXUS_RELEASE_TOKEN</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>CI_SECRET_NEXUS_SNAPSHOT_USER</username>
      <password>CI_SECRET_NEXUS_SNAPSHOT_TOKEN</password>
    </server>
  </servers>
</settings>
```

The `CI_SECRET_...` strings are placeholders: CI should generate or supply a temporary `settings.xml` from the secret store before running Maven. Never commit real passwords/tokens to source control or print them in pipeline logs.

If an organization intentionally uses a `Mixed` Maven repository, document the rationale, owner, and deploy endpoint clearly. Sonatype recommends using separate groups for `Release` and `Snapshot` policies and avoiding a `Mixed` repository containing both types whenever separation is feasible. Separation keeps endpoints, deploy permissions, and release workflows unambiguous.

## 3. Diagnosing Version Policy Mismatch Errors

A typical error message looks like:

```text
HTTP 400
Repository version policy: RELEASE does not allow metadata in path:
com/acme/payment-client/2.5.0-SNAPSHOT/maven-metadata.xml
```

This message states that the request carries snapshot content while the target repository only accepts releases. In the reverse case, the error indicates that the `SNAPSHOT` repository policy does not accept release versions.

Check in this order:

1. **Determine the version Maven actually deploys.** Read `project.version` in the effective POM, including when the version comes from a parent POM, profile, or property like `${revision}`. Do not check only one child `pom.xml`.
2. **Determine the final endpoint.** Check the URL in `distributionManagement` after Maven merges configuration. Confirm it is the intended hosted repository, with the right repository name and environment (dev, staging, or production).
3. **Compare Version Policy.** Open the hosted repository in Nexus and inspect the Maven 2 section. Compare the policy with the version suffix being deployed.
4. **Check multi-module project settings.** A child module may inherit `distributionManagement` or version from a parent while the pipeline overrides it with a profile or `-D` flag. Inspect the exact module that failed.
5. **Fix routing.** If the version ends with `-SNAPSHOT`, send it to the snapshot repository. If it is a release, use the release repository and a valid release version. Only use `Mixed` when co-location is deliberate and approved.

You can run these commands in the build workspace to inspect the merged Maven version and settings:

```bash
# Print the effective project version
mvn help:evaluate -Dexpression=project.version -q -DforceStdout

# Write the effective POM to inspect distributionManagement and inherited config
mvn help:effective-pom -Doutput=target/effective-pom.xml

# Run deploy after confirming version and endpoint
mvn deploy
```

For pipelines that pass versions via parameters like `-Drevision=2.5.0-SNAPSHOT`, run the inspection step with the exact flags of the release job. Review the effective POM before deploying; never share configuration files that expose sensitive data.

## 4. Diagnosing Denied Redeploy Errors

A request may fail with an error like:

```text
HTTP 400
Repository does not allow updating assets
```

In newer versions, the response body may explicitly state that redeployment is not allowed in the repository. The usual cause is that the component or asset already exists in the hosted repository and Deployment Policy is set to `Disable redeploy`.

For example, a pipeline deployed `com.acme:payment-client:2.4.0`, and then a retry job ran the same version with a JAR rebuilt from a different commit. Nexus rejects the second write. This protects release consistency and is not necessarily a storage failure.

### Inspect Repository and Component

1. Open **Settings → Repository → Repositories** and select the exact hosted repository from the error response.
2. Check whether **Deployment Policy** is `Disable redeploy`, `Allow redeploy`, or `Read-only`.
3. Search for the component by Maven coordinates `groupId`, `artifactId`, `version`; inspect attached assets such as POM, JAR, classifiers, checksums, and metadata.
4. Compare the checksum of the asset in Nexus with the file the pipeline intends to deploy. Do not assume the prior deploy completed fully merely because one filename is present.
5. Cross-check deploy timestamps, build IDs, commits, and logs from the previous job. A deploy may have written several assets before failing on a later asset; a retry then collides with the already-created assets.

### Choose the Right Remediation

| Scenario | How to Handle |
|---|---|
| Release was published completely with correct contents | Keep the existing artifact. If the job only retried due to a lost response, verify all assets and checksums and update the job status per your CI process. |
| Release already exists, but code or content needs a fix | Bump the version and publish a new version, e.g., from `2.4.0` to `2.4.1`. |
| A previous deploy failed mid-way, leaving partial assets | Inspect exactly which assets were created. An administrator performs controlled component cleanup, then redeploys; never delete files directly from the blob store or filesystem. |
| Repository is `Read-only` during a freeze or migration | Confirm the change window and owner. Re-enable writes only after the freeze is lifted per process. |
| Test environment needs continuous artifact replacement | Consider `Allow redeploy` on a separate test-only hosted repository, restrict users, and never reuse it for production releases. |

For production releases, the safe practice is keeping published versions intact and releasing a new version when changes are needed. Never enable `Allow redeploy` on a release repository just to get a pipeline green again. If the organization is forced to replace a published release due to a critical incident, obtain approval, record old and new checksums, assess client cache impact, and notify artifact consumers.

## 5. Checking Errors Often Confused with Policy

Not every deploy failure stems from Version Policy or Deployment Policy. Read both the HTTP status and response body:

| Symptom | Cause to Check | Remediation |
|---|---|---|
| `Repository version policy: RELEASE ... SNAPSHOT` | Snapshot version is being sent to a release repository. | Check `project.version`, `snapshotRepository`, and actual endpoint. |
| `Repository version policy: SNAPSHOT ... version` | Release version is being sent to a snapshot repository. | Check `project.version`, `<repository>`, and actual endpoint. |
| `Repository does not allow updating assets` or redeploy prohibited | Component or asset already exists and repository disallows overwrites. | Find the component, check checksums and Deployment Policy. Release a new version if content changed. |
| Repository is `Read-only` | Repository writes are locked. | Confirm whether this is a maintenance freeze or protective policy before changing. |
| HTTP `401 Unauthorized` | Missing or invalid credentials. | Check whether `<server>` `id` in `settings.xml` matches `<repository>`/`<snapshotRepository>` `id` in effective POM; verify CI secrets. |
| HTTP `403 Forbidden` | Account authenticated, but may lack deploy permission or be blocked by access policy. | Check roles/privileges on the exact hosted repository and service account permissions. |
| HTTP `404 Not Found` | Wrong URL, repository name, path, or route; repository may not be published/online. | Verify endpoint in effective POM, repository state, and reverse proxy if present. |
| Maven layout error or POM/path mismatch | `groupId`, `artifactId`, `version` in POM do not match the Maven path or asset structure. | Check coordinates, classifier, packaging, and layout configuration. This is a layout error, not a reason to enable redeploy. |

If the log only shows `400 Bad Request`, inspect the response body and Nexus request log to see which rule rejected it. Avoid guessing from the HTTP code alone since both version mismatch and redeploy denial can return HTTP 400.

## 6. npm and Docker Cases

Version Policy values `Release`, `Snapshot`, and `Mixed` are Maven repository concepts. For npm and Docker, check format-specific versions or tags alongside the hosted repository's Deployment Policy.

**npm:** the package version lives in `package.json`, e.g., `"name": "@acme/payment-client"` and `"version": "2.4.0"`. When a version is already published and the hosted repository blocks redeploy, verify the package name, version, and target repository. If content changed, publish a new SemVer version. Group URLs can resolve packages; verify the publish endpoint and Writable Repository if clients publish through a group.

**Docker:** tags like `2.4.0` or `latest` attach to an image manifest. Docker hosted repositories support the standard Deployment Policy options. When policy is `Disable redeploy`, Nexus provides an additional option **Allow redeploy only on 'latest' tag** to allow updating the `latest` tag while protecting other tags. Because `latest` can point to different content after each push, production pipelines should record digests and deploy by digest when exact image reproducibility is required.

## 7. CI/CD Prevention and Operational Workflow

Structure your release pipeline with these steps:

1. **Generate unique versions for releases.** Use release tags or organizational versioning rules; one release version represents one tested artifact set.
2. **Separate snapshot and release flows.** Development builds use the `-SNAPSHOT` suffix and snapshot endpoint. Release jobs use stable versions and the release endpoint.
3. **Check effective POM before deploying.** Log the version, repository ID, and target URL in non-sensitive job output; never log credentials.
4. **Use purpose-scoped accounts.** Deploy accounts only get write access to the corresponding hosted repository. Dependency-resolution accounts only need read access to required groups or proxies.
5. **Detect existing versions.** Pipelines can pre-check before publishing to provide clear error messages. Pre-checks only improve UX; Nexus Deployment Policy remains the final guardrail because two concurrent jobs could both pass pre-check and then deploy simultaneously.
6. **Handle retries statefully.** If a job loses connection after sending an artifact, inspect the component and checksums before retrying. Do not automatically switch to `Allow redeploy` or delete artifacts to retry.
7. **Verify post-deploy.** Search for the component by coordinates, confirm all expected POM/JAR and classifiers exist, compare checksums, and test resolving from the consumer group.
8. **Preserve release evidence.** Record version, commit, build ID, target repository, checksums, timestamp, and executing user/role for traceability if content disputes arise.

The decision flow below helps classify errors before modifying settings:

```mermaid
flowchart TD
    A[Deploy rejected] --> B{Read response body}
    B -->|Version policy mismatch| C[Compare project.version and Maven Version Policy]
    C --> D[Fix version or release/snapshot endpoint]
    B -->|Redeploy prohibited| E[Find component and check checksums]
    E --> F{Is existing content accurate and complete?}
    F -->|Yes| G[Keep version; handle retry statefully]
    F -->|No| H[Release new version or controlled cleanup]
    B -->|401 / 403| I[Check credentials and privileges]
    B -->|404 or other error| J[Check URL, repository status, and layout]
```

## 8. Checklist for Handling a Failed Deploy

- [ ] Saved HTTP status, response body, timestamp, and build ID of the failed deploy.
- [ ] Identified actual `groupId`, `artifactId`, version, packaging, and classifier.
- [ ] Inspected effective POM with the exact parameters and profiles of the CI job.
- [ ] Target URL is an appropriate hosted repository; group URLs are only used for supported publish configurations.
- [ ] Maven Version Policy matches `Release` or `Snapshot` version type.
- [ ] Deployment Policy is intentional; production releases do not enable redeploy just to bypass errors.
- [ ] Looked up the existing component and compared asset list, checksums, and build ID if available.
- [ ] Verified credentials, server ID, and privileges if the response indicates authentication or authorization errors.
- [ ] Re-verified with a controlled deploy/resolve and recorded the outcome.

A rejected release overwrite is usually a sign that Nexus is protecting artifact immutability. By properly distinguishing Version Policy from Deployment Policy and confirming coordinates and endpoints, operators can fix the release flow while preserving a consistent artifact history for downstream pipelines and teams.

## References

- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Version Policy, hosted Maven repositories, groups, and `distributionManagement` config.
- [Sonatype: Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — Deployment Policy values and hosted repository behavior.
- [Sonatype: Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html) — recommendation to separate Maven groups by Release and Snapshot policy.
- [Sonatype: Hosted Repository for Docker](https://help.sonatype.com/en/hosted-repository-for-docker.html) — Deployment Policy and the `latest` tag exception.
- [Sonatype: Repository Management](https://help.sonatype.com/en/repository-management.html) — repository management, status, and administrative permissions.
- [Sonatype: 2025 Release Notes](https://help.sonatype.com/en/nexus-repository-2025-release-notes.html) — error message changes when redeploy is denied in newer versions.
