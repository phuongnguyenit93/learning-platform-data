# Assuming a Public Release Can Be Edited or Deleted to Reuse the Same Version

## 1. The immutability rule for releases on Maven Central

A release published to Maven Central is **immutable**. The publisher cannot edit JAR contents, replace the POM, update sources/Javadoc, overwrite checksums/signatures, or delete a published component to reuse the same GAV coordinates and version.

Example component:

~~~text
com.acme.platform:slugify-core:1.2.0
~~~

Once version 1.2.0 is in the PUBLISHED state, the files belonging to that release must continue to represent the exact published content. If a bug or wrong metadata is discovered, a new version must be released, such as 1.2.1, instead of re-uploading different content under 1.2.0.

This rule applies even if an error is discovered just minutes after publishing. Sonatype explains that users may already have downloaded the artifact, stored it in local caches, or used it in a build; changing bytes on the repository side would cause the same GAV/version to have different contents depending on when and where it was downloaded. See the [FAQ on modifying or deleting published components](https://central.sonatype.org/faq/can-i-change-a-component/).

~~~mermaid
flowchart TD
    A["Release candidate"] --> B["Upload deployment"]
    B --> C["PENDING / VALIDATING"]
    C --> D{"Validation"}
    D -->|FAILED| E["Fix bundle and create new deployment"]
    D -->|VALIDATED| F{"Published yet?"}
    F -->|No| G["Can Drop deployment"]
    F -->|Yes| H["PUBLISHED: immutable"]
    H --> I["Fix source and metadata"]
    I --> J["Bump version"]
    J --> K["Build, sign, verify"]
    K --> L["Publish new version"]
    L --> M["Notify consumers to upgrade"]
~~~

## 2. Why does Maven Central keep published releases unchanged?

Immutability protects build reproducibility and dependency trust.

### 2.1. The same GAV must return the same content

A consumer declares:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

Maven, Gradle, and repository managers may download the artifact and store it in cache. Another consumer may have downloaded the same version the day before. If the publisher replaced the JAR on Central today, two consumers using the exact same dependency declaration could receive two different sets of bytes.

That causes several problems:

- Builds are no longer reproducible from the same dependency coordinates.
- Checksum verification results can differ across downloads.
- GPG/PGP signatures no longer match the file if bytes were altered.
- Repository proxies, mirrors, and local caches may retain the old copy while the origin serves the new copy.
- Production incident investigation struggles to determine the exact binary a system ran.

### 2.2. Checksums and signatures need stable values

Checksums detect whether file contents have changed. GPG/PGP signatures verify whether a file matches the publisher's signature. If a version could be altered after publishing, the meaning of this evidence would be undermined.

Therefore, a release version must be treated as an immutable record: if contents change, create a new version with a new POM, artifacts, checksums, and signatures.

### 2.3. Published releases can still remain in users' caches

Deleting a file from one distribution point cannot guarantee every copy disappears from:

- Local Maven repositories such as `~/.m2/repository`.
- Gradle dependency caches.
- Organizational Nexus/Artifactory proxies or mirrors.
- Caches inside CI runners.
- Images/containers or products that already packaged the dependency.
- Downstream systems that already downloaded and stored the artifact.

This is a key reason why deleting a public release is not an appropriate error-remediation mechanism.

## 3. Distinguishing an unpublished deployment from a PUBLISHED component

Do not confuse the **Drop deployment** button in the Central Publisher Portal with deleting a published component.

| State | Meaning | Can it be Dropped? | Appropriate action |
| --- | --- | --- | --- |
| PENDING | Deployment uploaded, awaiting processing | API does not document Drop for this state | Wait for next state, do not upload duplicates |
| VALIDATING | Portal is checking the bundle | API does not document Drop for this state | Wait for validation |
| VALIDATED | Bundle is valid but not yet published | Yes | If you do not want to release it, Drop deployment |
| FAILED | Deployment validation/publishing failed | Yes | Keep evidence if Support is needed; then Drop when appropriate |
| PUBLISHING | Syncing to Maven Central | API does not list this as a Drop state | Monitor until final state |
| PUBLISHED | Component is public | No | Release a new version to fix |

According to the Publisher API, Drop is supported for deployments in the VALIDATED or FAILED states. This is a cleanup operation for a deployment that has not become a public release. It is not an API to delete PUBLISHED artifacts. If a FAILED deployment requires Sonatype Support investigation, do not Drop it before Support asks, because the deployment's files may be useful for analysis. See [Publisher API](https://central.sonatype.org/publish/publish-portal-api/).

### 3.1. When a bundle is not yet published and an error is found

Examples:

- Wrong version uploaded.
- Wrong `artifactId` in the POM.
- Sources JAR belongs to another module.
- Invalid signature.
- JAR contains a file not permitted for distribution.

How to handle:

1. Check deployment state in the Portal.
2. If PENDING or VALIDATING, wait for the result; do not assume it can be deleted immediately.
3. If VALIDATED and you do not want to publish it, Drop the deployment.
4. If FAILED, save Validation Results/logs before Dropping; keep the deployment if Support is needed.
5. Fix source/build configuration.
6. Create a new bundle and upload it as a new deployment.
7. Publish only after verifying the right GAV and all files.

The Portal Guide also instructs fixing errors in the local build and creating a new deployment with the updated ZIP. See [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/).

### 3.2. When the component is already PUBLISHED

Once a deployment reaches PUBLISHED, you cannot Drop it to retract the component, edit the POM, or replace the JAR. Leave the old release untouched and prepare a new version.

Do not submit an upload request with the same GAV/version and modified contents. That is not a release update mechanism and may be rejected under the policy prohibiting release redeployment.

## 4. How to fix bugs with a new version

Suppose the current release is:

~~~text
com.acme.platform:slugify-core:1.2.0
~~~

After publishing, the team discovers `slugify()` handles Unicode incorrectly in certain cases. A backward-compatible fix is released as:

~~~text
com.acme.platform:slugify-core:1.2.1
~~~

New POM:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.1</version>
~~~

Workflow:

1. Create an issue and clearly note which release the bug affects.
2. Fix the source code and add regression tests.
3. Update the version of the module and related modules if needed.
4. Verify the POM, sources/Javadoc, checksums, and signatures.
5. Build a consumer test to confirm API and dependencies.
6. Publish the new version.
7. Confirm the deployment reaches PUBLISHED.
8. Update release notes, documentation, and notify consumers.

### 4.1. Choosing a version by scope of change

If the project uses Semantic Versioning:

| Change | Example from 1.2.0 | Typically appropriate version |
| --- | --- | --- |
| Bug fix, API compatibility preserved | 1.2.1 | Patch |
| Backward-compatible functionality added | 1.3.0 | Minor |
| Breaking API change | 2.0.0 | Major |

This is the project's SemVer selection rule. If the project has its own versioning policy, apply the published policy and explain migration to consumers.

Never pick a version that has already been published, even if that version was internally considered a "draft". Public release coordinates must be treated as permanently consumed.

## 5. Types of errors that cannot be fixed by re-uploading the same version

| Error discovered after publish | How to handle |
| --- | --- |
| Bug in bytecode/JAR | Fix code, test, and publish a new version |
| Wrong POM dependency or scope | Fix POM and publish a new version |
| Missing or wrong sources/Javadoc | Regenerate sources/Javadoc and publish a new version |
| Wrong license, developers, SCM, or description | Fix metadata and publish a new version |
| JAR accidentally contains a file or secret | Handle incident, release a clean build under a new version; assess security impact |
| Wrong classifier or secondary artifact | Publish a new version with the right classifier set |
| Wrong GAV or namespace coordinate | Determine proper coordinates, publish component at valid coordinates, and plan migration |
| Mismatched signature or wrong checksum | Regenerate artifacts/sidecars and publish a new version |
| Consumer incompatibility | Fix API or dependencies then release an appropriate new version |

If the error is only in documentation outside the artifact repository, you can fix the website, README, or release notes in the source repository and publish updated docs on that channel. However, the POM and files published on Central remain unchanged.

## 6. Updating a BOM and multi-module projects

For a multi-module project, releasing a new version requires synchronizing related coordinates.

Old release example:

~~~text
platform-bom: 4.2.0
platform-core: 4.2.0
platform-json: 4.2.0
~~~

Fixed release:

~~~text
platform-bom: 4.2.1
platform-core: 4.2.1
platform-json: 4.2.1
~~~

The new BOM must manage the new versions:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-core</artifactId>
      <version>4.2.1</version>
    </dependency>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-json</artifactId>
      <version>4.2.1</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Do not edit the already published BOM version 4.2.0 to point to 4.2.1. Publish BOM version 4.2.1 and guide consumers to import the new BOM.

If a parent POM or other modules also changed, clearly identify which GAVs need new releases. It is not mandatory to bump every module if a component did not change and the project's versioning policy permits reusing already published dependencies; however, every new POM/BOM must reference exact existing versions.

## 7. Guiding consumers to upgrade

After the new version is published, consumers must explicitly update their dependencies.

Before:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

After:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.1</version>
</dependency>
~~~

With Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("com.acme.platform:slugify-core:1.2.1")
}
~~~

If consumers use a BOM, update the BOM version:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>4.2.1</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Do not edit caches to turn 1.2.0 into 1.2.1. Two versions are two distinct dependency coordinates. You can clear local caches to diagnose a download issue, but that action does not change contents on Central and is not a way to fix a release.

## 8. Deprecation, advisories, and defective release notices

Old releases cannot be deleted, yet maintainers can help consumers avoid continuing to use them.

Useful measures:

- Flag the defective version in release notes and documentation pages.
- Announce the replacement version and state clearly which bug was fixed.
- Describe impact severity, trigger conditions, and how to check whether a system is affected.
- Update the README, website, changelog, and security advisories.
- If there is a CVE/GHSA or advisory, link the advisory to affected versions and fixed versions.
- Update BOMs or dependency constraints in projects maintained by the same organization.
- Notify downstream maintainers if the library is widely used.

Do not claim the old version was retracted or is no longer downloadable if it still exists on Central. Use accurate wording such as "1.2.0 has issue X; upgrading to 1.2.1 is recommended".

### 8.1. Release note example

~~~markdown
## 1.2.1

- Fixed Unicode normalization for supplementary characters.
- Recommended upgrade for users of 1.2.0 affected by issue #123.

## Affected release

Version 1.2.0 remains available on Maven Central and is immutable.
Applications affected by this issue should upgrade to 1.2.1.
~~~

This is sample content; replace it with actual bugs, issues, and versions.

## 9. Handling a release containing secrets or security risks

If a published JAR, sources, POM, or classifier contains a token, private key, password, or sensitive data, treat it as a security incident.

1. **Revoke or rotate the secret immediately.** Assume the secret is compromised; do not wait for the artifact to disappear.
2. Identify affected components/versions/files and the time of public exposure.
3. Audit code, CI logs, package contents, and places where the secret might have been reused.
4. Build a clean release without the secret.
5. Publish a new version with new checksums and signatures.
6. Clearly announce the affected version and the replacement version.
7. If there are legal obligations or personal data involved, contact Sonatype Support and legal/security teams to ask about appropriate procedures. Do not promise that a public artifact will be deleted.

Rotating credentials protects systems using the secret; releasing a new version fixes package contents. Both actions must happen in parallel.

## 10. If a published groupId or artifactId was chosen wrongly

If a release is already public under unintended coordinates, the old coordinates cannot be fixed by replacing the POM at the same version.

Example:

~~~text
Published coordinates:
org.example:slugify-core:1.2.0

Intended coordinates:
com.acme.platform:slugify-core:1.2.1
~~~

Treat this as a migration between coordinates:

- Confirm the new namespace belongs to the publisher.
- Publish the component at the valid coordinates.
- Pick a new version based on the release history of the new coordinates.
- Update all dependency declarations, BOMs, parents, and documentation.
- Clearly state that the old coordinates still exist and consumers should migrate to the new coordinates.
- Do not attempt to upload a replacement POM for `org.example:slugify-core:1.2.0`.

If the project wants to provide a Maven redirect mechanism using POM relocation, treat that as a new release published at a new version of the old coordinates, after verifying consumer behavior and Central requirements. It cannot fix the already public old version and does not guarantee every build tool or repository mirror will switch automatically right away.

## 11. Emergency exceptions are not a right to self-edit releases

Sonatype has published a **Central Approved Remediation for Emergencies (CARE)** page, but this page is currently explicitly marked as a **draft policy** for feedback; its contents may change substantially or not be implemented.

The draft describes a mechanism where Central could approve a new emergency remediation release under existing coordinates in certain severe ecosystem-risk situations, such as a widespread vulnerability in an abandoned project or an unresponsive maintainer. This mechanism:

- Does not edit or delete the old release.
- Does not grant general publishing rights to third parties.
- Requires Central approval and verification.
- Is restricted to emergency remediation, not normal features or maintenance.
- May require provenance, source, patch, SBOM, VEX, and build evidence.

Do not use the `-care` suffix yourself or publish into another maintainer's namespace. The draft specifies that the CARE suffix is reserved and only used if Central approves it under the program. For severe security incidents, contact Sonatype and coordinate with maintainers/security teams; do not treat CARE as a way to overwrite normal release versions.

## 12. Distinguishing release errors from cache or Search index issues

Sometimes publishers think an artifact was deleted or needs re-uploading because it is not found in the Search UI. Determine the actual state before acting.

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Deployment PUBLISHED, not yet in Search | Search index has not updated yet | Check direct repository path and wait for indexing |
| Repository URL returns file, local Maven still uses old bytes | Local cache or mirror holds previously downloaded copy | Check cache/mirror; do not republish the same GAV |
| Second upload with same GAV/version rejected | Release already exists | Check release history and pick a new version |
| Portal only shows old deployments in Deployments tab | Deployment history, not the public component catalog | Check deployment state and repository path |
| Deployment FAILED | Bundle was not published successfully | Read Validation Results, fix bundle, and create a new deployment |
| Deployment VALIDATED | Bundle passed validation, not necessarily public | Review then Publish or Drop if not releasing |

The Portal Deployments page may clean up deployment history after 90 days. That does not mean published artifacts were deleted; the two storage systems serve different purposes.

## 13. Safe release workflow to avoid having to fix a published version

### Before Publish

- Lock the release tag and commit SHA.
- Check GAV and version.
- Check POM metadata, dependencies, and scopes.
- Check JAR, sources/Javadoc, and classifiers.
- Verify checksums and GPG/PGP signatures.
- Run an independent consumer project with the exact GAV/version.
- Review bundle contents and deployment validation.
- With USER_MANAGED, only Publish after approval.

### After Publish

- Confirm the deployment reaches PUBLISHED.
- Download POM/JAR from the repository path and verify digests.
- Save deployment ID, commit, bundle hash, and release record.
- Update release notes and BOM if applicable.
- Run a consumer smoke test from Maven Central.
- Monitor bug reports and prepare the next version if needed.

### If an error is found before Publish

- Keep the deployment ID and read its state.
- If the deployment is VALIDATED or FAILED, Drop if evidence does not need to be retained for Support.
- Fix build/bundle.
- Create a new deployment.
- Only publish a verified candidate.

### If an error is found after Publish

- Do not try to edit/delete the same version.
- Fix source and metadata.
- Bump the version per versioning policy.
- Build, sign, checksum, and re-verify.
- Publish the new version.
- Publish upgrade instructions and an advisory if needed.

## 14. Checklist to avoid the "published releases can still be edited" mistake

### Recognizing state

- [ ] Distinguish a Portal deployment from a published component.
- [ ] Check `deploymentState` before acting.
- [ ] Do not confuse Dropping a deployment with deleting a public component.
- [ ] Do not confuse 90-day deployment history cleanup with artifact deletion.

### When an error is found

- [ ] Identify whether the error is in code, POM, classifiers, signatures, or metadata.
- [ ] If not yet published, handle the deployment according to supported states.
- [ ] If already PUBLISHED, leave the old GAV/version unchanged.
- [ ] Choose a new version per SemVer or versioning policy.
- [ ] Update BOM/parent and related modules.
- [ ] Regenerate checksums and signatures for the new files.

### Consumers and communication

- [ ] Release notes describe the bug and replacement version.
- [ ] Consumer dependencies are updated to the new version.
- [ ] Advisory published if there is a security impact.
- [ ] Do not claim the old version was deleted/retracted if it remains public.
- [ ] Archive release and deployment evidence for traceability.

## 15. Hands-on exercises

1. Publish a test component version 1.0.0 in an appropriate environment. After reaching PUBLISHED, attempt to upload a different JAR with the same GAV/version and record the result.
2. Create a VALIDATED deployment without Publishing. Use the Portal or Publisher API to Drop the deployment and explain why this operation is not the same as deleting a public release.
3. Create a FAILED deployment, save Validation Results, then Drop it; compare with the case where the deployment must be kept to send to Support.
4. Suppose version 1.2.0 has a Unicode bug. Design patch release 1.2.1 and list the files that must be regenerated.
5. Suppose BOM 4.2.0 manages core/json 4.2.0. Create BOM 4.2.1 managing the fixed modules and update the consumer.
6. Write a release note stating that the old version still exists yet has a bug, and the new version is the replacement.
7. Simulate a secret packaged inside a JAR. Write an incident checklist covering secret rotation, impact assessment, releasing a clean build, and notifications.
8. Create two consumer projects: one using the old version and one using the new version. Compare GAVs and dependency resolution.
9. Read Sonatype's draft CARE policy. Distinguish Central-approved emergency remediation from normal maintainer publishing permissions.
10. Write a runbook for handling errors found before Publish versus errors found after PUBLISHED.

## 16. Self-assessment questions

1. Why does Maven Central prohibit editing or deleting published components?
2. How does immutability help checksums, signatures, and build reproducibility?
3. Why must the same GAV/version not return different bytes over time?
4. How does Dropping a VALIDATED deployment differ from deleting a PUBLISHED component?
5. Which deployment states are supported for Drop by the Publisher API?
6. If a bug is discovered after publishing 1.2.0, which version should be chosen under SemVer for a backward-compatible fix?
7. Why should you not re-upload the same version even when fixing only a single POM field?
8. What must consumers change to use the new version?
9. If an old release contains a secret, why must the secret be rotated instead of merely publishing a new JAR?
10. Does the Portal cleaning up deployment history after 90 days make public artifacts disappear?
11. What is CARE and why can maintainers not use the CARE suffix themselves?
12. If a wrong `groupId` is already public, how should a migration be planned?

## References

- Sonatype — [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/): immutability policy and requirement to release a new version when bugs occur.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): reasons for protecting build reproducibility, checksums, signatures, and remediating via patch releases.
- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): deployment states and Drop conditions for VALIDATED/FAILED.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): Validation Results, creating a new deployment after fixing a bundle, and deployment history cleanup.
- Sonatype — [Central Approved Remediation for Emergencies (CARE) — Draft Policy](https://central.sonatype.org/policies/care-policy/): draft mechanism for emergency remediation, scope, approval, and versioning.
- Apache Maven — [Guide to uploading artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload.html): releases are only published as releases and Central does not replace published releases.
- Apache Maven — [Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): artifact coordinates and how Maven identifies dependencies.
