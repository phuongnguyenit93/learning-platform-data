# Distinguish dropping an unpublished deployment from deleting a version on Central

When releasing a JVM library, a publisher can upload a deployment bundle to Central Publisher Portal, wait for validation, and then decide to publish. During the period before publication, a deployment can be held for fixes or dropped if the team decides not to release it. However, once a component has been published to Maven Central, a regular publisher cannot delete, replace, or edit files of that version.

For example, the team uploads a bundle for `com.example:order-client:2.1.0`. Portal reports `VALIDATED`, meaning the bundle passed validation yet is still awaiting a publish decision if using user-managed mode. A reviewer discovers faulty Javadoc and decides not to release. The team can drop the unpublished deployment, fix the build, and submit a new bundle. If the team already clicked Publish and the deployment moved to `PUBLISHING` or `PUBLISHED`, the earlier drop action is no longer a way to retract the published version.

**Two entities must be distinguished: a deployment residing in Portal's release workflow and a component/version synchronized to Maven Central.** Dropping the first entity before publishing does not equate to deleting the second entity after publishing.

This lesson belongs to the **Deployment Lifecycle** chapter, focusing on deployment states, when dropping is allowed, deletion limits for published components, handling faulty bundles, and recovery procedures to keep Maven Central stable.

## 1. Two entities with different lifecycles

In Central Publishing Portal, one bundle upload creates a **deployment** with its own deployment ID. The deployment represents that bundle submission and its validation/publishing process.

After publication, components inside the bundle become contents of Maven Central, identified by GAV such as `com.example:order-client:2.1.0`. Consumers access components via Maven coordinates and may cache them in local repositories or organizational repository managers.

| Entity | Where managed? | Can it be dropped/deleted via standard workflow? |
|---|---|---|
| Unpublished deployment | Central Publisher Portal | Can be dropped in states supported by Portal/API |
| Deployment validating or publishing | Central Publisher Portal | Do not assume immediate cancellation is possible; must check state and supported actions |
| PUBLISHED component | Maven Central | Cannot be edited, updated, or deleted under standard policy |
| Consumer cached copy | Developer machine or private repository manager | Managed per consumer's cache policy; does not alter Maven Central |

The name “drop deployment” often misleads newcomers into thinking it deletes a released version. In reality, this operation applies to deployments still in Portal's workflow and not yet finished publishing. A version already on Central is subject to its own immutability policy.

### 1.1. Why does Central keep published components immutable?

Maven and build tools rely on the assumption that release versions are immutable. When a consumer downloads `order-client:2.1.0`, Maven may store the files in its local repository. A repository manager may also cache artifacts for multiple teams or pipelines.

If a publisher later swaps the JAR or POM file under the same GAV, two consumers declaring the identical version could receive different contents depending on download/cache timing. This breaks build reproducibility and can break systems depending on the original artifact.

Therefore, Central requires releasing a new version to fix published contents. If `2.1.0` has a bug, the publisher can release `2.1.1` or another new version matching the project's versioning policy; never edit `2.1.0` files in place.

## 2. Deployment lifecycle on Central Publisher Portal

Portal Publisher API defines the following deployment states:

| State | Meaning | Appropriate action |
|---|---|---|
| `PENDING` | Bundle uploaded and waiting for validation service processing | Monitor status |
| `VALIDATING` | Validation service is inspecting the bundle | Wait for results; do not conclude published yet |
| `VALIDATED` | Bundle passed validation and awaits publisher clicking Publish if user-managed | Review results; Publish or Drop |
| `PUBLISHING` | Deployment was requested for release and is syncing to Maven Central | Monitor until terminal state |
| `PUBLISHED` | Deployment was successfully published to Maven Central | Verify component; cannot drop to retract version |
| `FAILED` | Validation or publishing encountered an error; details may be in errors field | Read errors, fix bundle, or retain deployment for support |

A user-managed flow typically looks like:

~~~mermaid
flowchart TD
    A["Upload bundle"] --> B["PENDING"]
    B --> C["VALIDATING"]
    C --> D{"Validation"}
    D -->|"Has errors"| E["FAILED"]
    D -->|"Passed"| F["VALIDATED"]
    F --> G{"Publisher decision"}
    G -->|"Do not release"| H["DROP deployment"]
    G -->|"Release"| I["PUBLISHING"]
    I --> J{"Sync outcome"}
    J -->|"Success"| K["PUBLISHED"]
    J -->|"Error"| E
~~~

The diagram depicts the main states. In automatic publishing mode, a deployment can automatically transition to `PUBLISHING` after validation passes, without waiting for manual Publish. Therefore, the upload mode must be selected to match the level of control the team requires.

### 2.1. `VALIDATED` does not mean the version is on Central

`VALIDATED` only confirms the bundle passed Portal's validation steps. For user-managed deployments, the publisher still must perform the Publish action. Before publishing, consumers cannot treat that deployment as an available release on Maven Central.

This is the right moment for a final review:

- Check deployment name and GAV.
- Read validation results.
- Confirm POM, JAR, sources/Javadoc, and signatures belong to the exact release.
- Verify commit/tag and approver.
- Decide to Publish or Drop.

If a reviewer discovers a wrong version, wrong POM, wrong artifact, or missing signature while the deployment is still in `VALIDATED`, drop the deployment and build a corrected bundle.

### 2.2. `PUBLISHING` is a stage that should not be treated as cancelable

After a publisher requests Publish, Portal transitions the deployment to `PUBLISHING` while syncing components to Central. API documentation describes Drop for deployments in `VALIDATED` or `FAILED` states; DELETE deployment should not be treated as a reliable cancel mechanism once the state is `PUBLISHING`.

If a problem is discovered after publishing has started:

1. Check deployment status and returned errors.
2. Do not hastily resubmit the same bundle.
3. Monitor whether the deployment ends in `PUBLISHED` or `FAILED`.
4. If the outcome is unclear or partial sync is suspected, verify GAVs on Central and contact Central Support when needed.

Do not assume clicking Publish can be undone simply because the UI still displays the deployment in history.

## 3. When to drop an unpublished deployment?

Drop is appropriate when a deployment is no longer intended for publication and Portal permits the operation in its current state.

Common scenarios:

- Bundle is `VALIDATED` yet a reviewer finds wrong POM, version, license, JAR, or sources/Javadoc.
- A valid deployment exists, yet the team decides to postpone or cancel the release.
- Deployment `FAILED` validation and the team does not need to retain data for a support request.
- A duplicate deployment was created by mistake and has not been published.

Drop removes the deployment from the release workflow per Portal's mechanism. It does not delete the namespace, does not delete the publisher account, and does not delete other already-published versions.

### 3.1. Checking status before dropping

Before taking action, confirm:

1. Exact deployment ID and deployment name.
2. Deployment is in a state where Portal permits Drop.
3. Deployment has not moved to `PUBLISHING` or `PUBLISHED`.
4. No need to keep bundle/logs for Sonatype investigation support.
5. No one else is currently reviewing or preparing to publish the same deployment.

Do not select a deployment solely by display name if multiple uploads share the same name. Use deployment ID and GAV in deployment details to avoid dropping the wrong one.

### 3.2. Dropping in the Portal UI

For a deployment in a droppable state:

1. Open Central Publisher Portal and go to the Deployments tab.
2. Select the exact deployment.
3. Verify deployment ID, name, and state.
4. Read validation results if the deployment has been checked.
5. Choose the Drop action and confirm per UI prompts.
6. Record the outcome and create a new deployment if continuing the release.

Labels and control placements may vary across Portal UI updates. Confirm the exact deployment before proceeding because dropping removes an unpublished deployment.

## 4. Dropping a deployment via Portal Publisher API

Portal Publisher API provides endpoints to check status, publish, or drop a deployment. Operations require user token authentication per API documentation.

| Purpose | HTTP method and endpoint | Condition |
|---|---|---|
| Read status | `POST /api/v1/publisher/status?id=<deploymentId>` | Has deployment ID |
| Publish deployment | `POST /api/v1/publisher/deployment/<deploymentId>` | Deployment is `VALIDATED` |
| Drop deployment | `DELETE /api/v1/publisher/deployment/<deploymentId>` | Deployment is `VALIDATED` or `FAILED` per API docs |

Drop endpoint example:

~~~text
DELETE https://central.sonatype.com/api/v1/publisher/deployment/<deploymentId>
~~~

The API returns HTTP `204` when the request is processed successfully per documentation examples. A successful response code for drop does not mean a previously released component was deleted; this endpoint operates on unpublished deployments.

Do not confuse Portal's drop deployment endpoint with the legacy OSSRH Staging repository drop API. Those are two different services and two different object types.

### 4.1. Do not drop a FAILED deployment if Sonatype investigation is needed

Portal API documentation notes that if a publisher is requesting support for a `FAILED` deployment, it should not be dropped because files attached to the deployment are often useful for resolving the ticket.

The workflow should be:

- Read the `errors` field and save error details.
- Record deployment ID, timestamp, GAV, and related logs.
- If Central Support investigation is needed, keep the deployment untouched.
- Drop only when the team confirms that data is not needed for support and the deployment remains in a permissible state.

Do not delete evidence before understanding the failure. A deployment FAILED due to bundle configuration differs from a failure caused by Portal service or publishing synchronization.

## 5. Automatic publishing and user-managed publishing

Portal supports two main publishing modes via the `publishingType` parameter:

| Mode | Behavior | Appropriate when |
|---|---|---|
| `USER_MANAGED` | Upload, validation, then wait for publisher's manual Publish decision | Need final review or publisher approval |
| `AUTOMATIC` | Automatically transition to publish after validation passes | Pipeline already has full gates and team accepts automatic publication |

`USER_MANAGED` is the default mode of the Publisher API. In this mode, a deployment can remain at `VALIDATED` awaiting a decision. With `AUTOMATIC`, if validation passes, publishing can begin with no pause for manual review.

### 5.1. Choosing mode based on control level

If the workflow is newly rolled out, the library carries high compatibility risk, or someone needs to review metadata, user-managed gives the team a pause before going public.

If the pipeline already verifies source revision, GAV, POM, artifacts, signatures, dependencies, provenance, and consumer tests, automatic publishing can reduce manual work. However, you must understand that once Portal transitions to `PUBLISHING`, the team has crossed the publication decision boundary.

Do not turn on auto-publish merely to shorten the pipeline without defining who is accountable when a bundle is wrong.

### 5.2. Maven plugin configuration can auto-publish

With Central Publishing Maven Plugin, depending on version and configuration, the `autoPublish` property determines whether the plugin automatically publishes the deployment after validation. Defaults and parameters can vary across plugin versions; check documentation for the exact version in use.

A pipeline wanting a manual review checkpoint should configure behavior matching user-managed. An automated pipeline must place release gates prior to the publish command, because automation does not add any rollback capability once a component has become public.

## 6. If validation fails, fix the bundle and submit a new deployment

`FAILED` does not mean the version has been released. Read the error type and identify which step the deployment failed at.

Common error categories:

| Error | Example | Handling direction |
|---|---|---|
| Metadata | POM missing required fields or invalid GAV | Fix POM and rebuild bundle |
| Signature | Missing signature or signature mismatches file | Re-sign files after contents are finalized |
| Checksum | Missing or wrong checksums | Regenerate checksums from final files |
| Namespace/permission | Unverified namespace or account lacks publish rights | Verify namespace and publisher permissions |
| Bundle layout | Incorrect Maven repository layout or invalid archive | Fix bundle structure |
| Publishing/service | Error during synchronization or service | Keep deployment, collect errors, and contact support if needed |

Fix procedure:

1. Keep the FAILED deployment if opening a support request.
2. Save the deployment ID and specific errors.
3. Fix source/POM/build pipeline in the repository.
4. Rebuild the entire bundle from the same approved release source revision.
5. Verify GAV, POM, JAR, sources/Javadoc, signatures, and checksums.
6. Upload the fixed bundle as a new deployment.
7. Monitor the new state to `VALIDATED` or `PUBLISHED` per chosen mode.

Each upload creates its own deployment ID. Do not assume you can swap file contents inside an already-uploaded deployment; build a new bundle after fixing.

### 6.1. Must the version be bumped after a FAILED deployment?

If the deployment was never made public and no component has ever been released for that GAV, the team can fix the bundle and submit a new deployment for the intended release. There is no need to bump the version merely because a prior validation failed.

However, if a deployment already entered `PUBLISHING` and then `FAILED`, do not automatically assume no components were synchronized. Inspect errors, state, and component paths; if the outcome is unclear, contact Central Support before resubmitting the same GAV.

If the GAV is already `PUBLISHED`, any content change must be released under a new version.

## 7. After PUBLISHED: cannot delete or edit a version on Central

Sonatype's official FAQ states clearly: components released/published to Central cannot be changed, edited, deleted, removed, or updated. If an artifact has a bug, the publisher must release a new version.

Examples:

| Post-publish issue | Mitigation |
|---|---|
| JAR has a bug | Fix code and release a new version |
| POM missing a dependency | Update metadata and release a new version |
| Sources JAR mismatches JAR | Produce accurate sources and release a new version |
| Javadoc is wrong | Fix docs and release a new version |
| Signature or metadata needs change | Create new bundle for a new version and re-sign |
| Release used wrong GAV | Release the planned correct version, document that the old version is faulty/deprecated |

You cannot use Drop in Portal to delete a published component. Removing a deployment from Portal history—when possible for an unpublished deployment—does not affect other versions or make a PUBLISHED version cease to exist.

### 7.1. Why is replacing files under the same GAV disallowed?

Suppose consumer A downloads `order-client:2.1.0` into a local Maven repository before the publisher swaps the JAR. Consumer B downloads the same GAV after the file is replaced. Two systems could run different bytecode despite declaring identical dependencies.

Repository managers may also cache old contents. If artifacts change over time, builds are no longer reproducible and debugging incidents becomes difficult.

Immutability gives GAVs stable meaning: the same release coordinate always represents the same published contents.

### 7.2. Releasing a fix version

When a published version has a bug:

1. Determine the scope of impact and affected GAVs.
2. Fix source, POM, or build configuration.
3. Run tests and consumer verification.
4. Increment the version per project versioning policy.
5. Produce a new bundle, sign, and re-verify.
6. Publish the new version.
7. Update release notes, documentation, and guide users to migrate to the new version.
8. If the old version poses risks, publish an advisory through project channels.

Never re-release the same GAV with modified contents. For severe security vulnerabilities or extraordinary circumstances requiring consideration of intervention, contact Central Support and follow formal handling procedures; do not treat support requests as a routine version-deletion privilege.

## 8. Deployment history purged after 90 days does not mean components are deleted

Central Publisher Portal states that deployments shown in the Deployments tab are purged after 90 days. This is Portal's deployment history retention policy.

Distinguish:

- A deployment record is a tracking record of an upload and validation/publishing attempt.
- A PUBLISHED component is an artifact stored on Maven Central by GAV.
- Purging deployment history is not an operation to remove published components.

Therefore, if a PUBLISHED deployment no longer appears in Portal's list after the retention period, it does not mean the version was deleted from Central.

For auditing purposes, teams should store necessary information outside Portal:

- Deployment ID and deployment name.
- GAV of each component.
- Commit/tag or source revision.
- Checksums and signature verification status.
- Upload, validation, and publish timestamps.
- Release gate and consumer verification results.
- Approvers or related workflow runs.

Do not rely solely on UI history as a long-term release record.

## 9. Distinguishing Central Publisher Portal from the legacy OSSRH Staging API

Some projects have migrated from OSSRH to Central Publisher Portal yet still use legacy compatibility integrations. Identify which system you are operating on.

| System | Entity | Meaning of Drop |
|---|---|---|
| Central Publisher Portal | Deployment bundle with deployment ID | Drops an unpublished deployment per Portal state |
| OSSRH/Nexus Staging | Staging repository with repository key | Drops a staging repository before transferring contents to Portal or before release |
| Maven Central Repository | Published component by GAV | Does not support regular publishers deleting/editing published versions |

OSSRH Staging API has dedicated endpoints such as `DELETE /manual/drop/repository/<repository key>`. This endpoint cleans up a staging repository in the legacy compatibility workflow. It is not an endpoint for deleting versions on Maven Central.

Sonatype also clearly distinguishes Central Publisher Portal and OSSRH Staging API as two separate services. Dropping a deployment in Portal does not automatically drop a repository still present in OSSRH Staging; conversely, dropping a staging repository does not delete components already published on Central.

If legacy pipelines use Nexus Repository Manager Staging Plugin or the Staging API, identify accurately where the staging repository lives before cleanup. Do not call one system's drop API with the other system's ID.

## 10. Real-world scenarios and mitigations

### Scenario A: Bundle is VALIDATED yet wrong version discovered

The team uploaded bundle `2.1.0`, yet the POM inside the bundle declares `2.0.0`. The deployment is still `VALIDATED`.

**Mitigation:** Do not click Publish. Confirm the exact deployment ID, drop the unpublished deployment, fix the version in build/POM, create a new bundle, and re-upload. If GAV `2.1.0` has never been published, that version can still be used for the corrected bundle.

### Scenario B: Deployment FAILED due to missing signature

Portal reports missing signature for sources JAR.

**Mitigation:** Keep the deployment if submitting support; inspect source generation and signing steps; re-sign the exact final file; create a new bundle and re-upload. Do not reuse signatures created before the sources file changed.

### Scenario C: Already clicked Publish and state is PUBLISHING

After publishing, a reviewer discovers wrong Javadoc.

**Mitigation:** Do not treat Drop as a rollback. Monitor the deployment to its terminal state, verify whether the component synchronized, and prepare a fix version if published. If state fails or is unclear, gather the deployment ID and contact Central Support.

### Scenario D: Version is PUBLISHED yet JAR has a bug

Consumers report a bug in `order-client:2.1.0`.

**Mitigation:** Do not try to upload another JAR under GAV `2.1.0`. Fix the code, test, and release a new version, e.g., `2.1.1` if appropriate. Update release notes and instruct consumers to upgrade.

### Scenario E: Old deployment disappears from Deployments tab

The team searches for a deployment published a few months ago yet no longer sees it in Portal.

**Mitigation:** Check stored release records and access the component by GAV on Maven Central. Portal purging deployment history after its retention window does not mean the component was removed from the repository.

## 11. Checklist before Publish

Before clicking Publish or enabling automatic publishing, reviewers should confirm:

- [ ] Exact deployment ID, deployment name, and GAV.
- [ ] Current state is `VALIDATED`.
- [ ] POM, JAR, sources/Javadoc, and signatures belong to the same source revision.
- [ ] No internal files, secrets, or extraneous artifacts present.
- [ ] Dependencies and parent can be resolved by consumers.
- [ ] Release version has never been published with different contents.
- [ ] Validation results contain no unresolved errors.
- [ ] An accountable person approved the release.
- [ ] Pipeline uses user-managed or automatic mode intentionally.
- [ ] Deployment ID and release evidence are stored.

Before Drop:

- [ ] Exact deployment ID and state permits Drop.
- [ ] Deployment has not transitioned to PUBLISHING/PUBLISHED.
- [ ] No need to retain FAILED deployment for support request.
- [ ] Errors and investigation details are saved.
- [ ] Plan exists to create a new deployment if continuing the release.

After PUBLISHED:

- [ ] Verify GAV and files on Central.
- [ ] Test resolving dependencies from a clean consumer.
- [ ] Save deployment ID, commit/tag, and test results.
- [ ] If content flaws exist, prepare a new version rather than attempting to edit the old version.

## 12. Practice exercise

A team releases `com.example:order-client:2.1.0` and encounters three situations:

- Deployment A is `VALIDATED`, yet a reviewer finds a missing dependency in the POM.
- Deployment B is `FAILED` due to a signature error; the team opened a ticket requesting Central Support investigation.
- Deployment C is already `PUBLISHED`, yet the JAR contains a severe bug.

Determine:

1. Should Deployment A be Published or Dropped? Why?
2. Should Deployment B be Dropped immediately after opening the ticket?
3. Can Portal API DELETE be used to delete Deployment C?
4. For C, what must the team do to fix the bug for consumers?
5. If a PUBLISHED deployment disappears from the Deployments tab after 90 days, can we conclude the version was deleted?
6. If a legacy system still has an OSSRH staging repository, can the staging drop endpoint delete a component already published on Central?

**Hints:** Drop A while still VALIDATED, fix the POM, and create a new deployment. Keep B so data remains available for support. C is already PUBLISHED so it cannot be edited/deleted under normal workflows; release a new version. Purging deployment history does not delete components. OSSRH staging and Portal are two separate services.

The deployment lifecycle has a crucial boundary: **before publishing, the publisher can drop a deployment if its state permits; after a component is PUBLISHED to Maven Central, that version is immutable and flaws must be addressed with a new version**. Checking the deployment ID, Portal state, and GAV before every action prevents confusing cleanup operations with retracting a release consumers may already be using.

## Official references

- [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — validation states, Publish/Drop actions, and deployment history retention period.
- [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — deployment states and API publish/drop conditions.
- [Can I change, modify, delete, remove, or update a component on Central?](https://central.sonatype.org/faq/can-i-change-a-component/) — post-publish immutability policy.
- [OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — differences between the legacy staging API and Central Publisher Portal.
- [Sonatype Support](https://central.sonatype.org/pages/support/) — support channels when validation or publishing encounters errors.
