# Review Questions and Scenarios Explaining Publishing Workflow Choices

In a JVM project, there is no single publishing approach that fits every situation. Maven projects can use the Central Publishing Maven Plugin; custom pipelines can drive the Central Publisher API; legacy projects using Nexus Staging Plugin can temporarily transition via the OSSRH Staging API compatibility service; while SNAPSHOTs must go through a separate repository. The right choice depends on the build tool, automation level, release control model, module structure, and the type of version being distributed.

This hands-on exercise helps learners review concepts of GAV, namespace, POM, signatures, checksums, deployment states, and CI/CD, and then apply them to justify workflow choices. Each scenario requires stating **the approach, rationale, evidence to inspect, and risks if chosen wrongly**. Sample answers explain the reasoning so learners can apply it to other projects.

## 1. Review Objectives

After this lesson, learners will be able to:

- Distinguish releases and SNAPSHOTs, along with the repository and publishing conditions of each type.
- Explain the roles of groupId, artifactId, version, and verified namespaces.
- Choose among Central Publishing Maven Plugin, Central Publisher API, and the OSSRH compatibility service.
- Explain when USER_MANAGED or AUTOMATIC publishing type is needed.
- Identify required components in a bundle: POM, JAR, Sources, Javadoc, signatures, and checksums.
- Distinguish upload success, validation success, and PUBLISHED status.
- Choose how to organize releases for Maven, Gradle, and multi-module projects.
- Explain how to safely rerun when an upload times out or CI is interrupted.
- Provide reasoned justifications instead of merely naming plugins or commands to run.

## 2. Exercise Rules

For each question or scenario:

1. Read the goal carefully: publishing a release, sharing a SNAPSHOT, maintaining a legacy pipeline, or building a new workflow.
2. Identify the build tool and current plugins.
3. Identify who needs to control validation, approval, and publish.
4. Select the repository/endpoint matching the version type.
5. State the data to save for verification and rerun handling.
6. Explain at least one alternative option and why it was not chosen.

Do not evaluate answers solely by picking the right tool name. A good solution must connect the choice to real requirements and show how to prove the release succeeded.

## 3. Quick Reference Table for Choosing a Workflow

| Project Context | Typically Suitable Option | Why |
| --- | --- | --- |
| New Maven project wanting to integrate publishing into the Maven lifecycle | Central Publishing Maven Plugin | Integrates directly with Maven, supports creating and submitting deployments per Portal configuration |
| Project needing to control upload, status, publish, and drop from custom CI | Central Publisher API | CI manages the deployment ID and every lifecycle step |
| Existing project using nexus-staging-maven-plugin or Gradle Nexus Publish Plugin | OSSRH Staging API compatibility service as a transition step | Preserves part of the legacy Nexus workflow while moving content to the Portal |
| Project using Maven Deploy Plugin or Gradle maven-publish via compatibility service | Maven-like PUT API and manual upload | PUT only sends files; requires manual upload action to group into a Portal deployment |
| New Gradle project | Bundle per Maven Repository Layout then use Portal API, or an evaluated community Gradle plugin | Do not assume legacy Nexus plugins are official Portal plugins |
| Sharing unstable builds | Central Portal Snapshots repository | SNAPSHOTs use a dedicated endpoint and the namespace must have the feature enabled |
| Needing review before making a release public | USER_MANAGED | Deployment is validated and awaits an authorized person to publish |
| Allowing automatic publish after validation | AUTOMATIC | Portal automatically proceeds once validation succeeds |

This is a guidance table. Before implementing, check documentation for your plugin version, namespace settings, and endpoint limits.

## 4. Workflow Selection Decision Tree

~~~text
Start
  |
  v
Does version have -SNAPSHOT suffix?
  | Yes
  +----> Does namespace have SNAPSHOT enabled?
  |          | No: enable in Central Portal
  |          | Yes: use dedicated snapshot repository
  |
  No
  |
  v
Is this a stable release?
  |
  v
Build tool / current integration?
  |
  +---- Maven and want lifecycle integration
  |        -> Central Publishing Maven Plugin
  |
  +---- Custom CI, need deployment control
  |        -> Central Publisher API
  |
  +---- Currently using Nexus Staging Plugin
  |        -> Evaluate OSSRH compatibility service
  |
  +---- Maven Deploy / Gradle maven-publish via compatibility
           -> PUT artifacts then manual upload
  |
  v
Choose USER_MANAGED or AUTOMATIC?
  |
  +---- Need releaser review -> USER_MANAGED
  |
  +---- Allow auto publish after validation -> AUTOMATIC
  |
  v
Check PUBLISHED and verify artifacts from repository
~~~

If using the compatibility service, determine whether the plugin calls the Nexus Staging API or only sends PUT requests following Maven repository layout. The two integration types use different paths and completion steps.

## 5. Review Questions

### Question 1 — GAV and Namespace

A team creates a library with coordinate:

~~~text
com.example.platform:runtime-api:2.4.0
~~~

The team picked groupId based on the company's domain name, but has not registered or verified the namespace on Central Portal yet.

**Question:** Can they start uploading the release immediately? What must be verified first?

**Answer and explanation:**

They should not upload yet. GAV is the artifact's coordinate; namespace determines ownership of the groupId scope on Central. The team must register/verify the namespace, confirm the account has publishing permissions, and ensure the component's groupId falls under the verified namespace. A domain name that looks valid does not automatically prove ownership.

**Required evidence:** Namespace displayed in Central Portal with verified status, planned GAV, and account/team having namespace management permissions.

### Question 2 — Library POM and Artifacts

A component with packaging jar contains only the main JAR file. The POM already has groupId, artifactId, and version, but lacks license, developer, SCM, Sources JAR, or Javadoc JAR.

**Question:** Why is the file set not ready for Central yet?

**Answer and explanation:**

The POM needs project metadata per publication requirements. For components with packaging other than pom, the main JAR must be accompanied by corresponding Sources JAR and Javadoc JAR. Users need to know the license, source location, and project info; sources and Javadoc support debugging, API inspection, and library usage. Checksums and signatures must also be added per publishing requirements before uploading.

**Required evidence:** Final POM, Maven Repository Layout file list, contents of the three JARs, and verified checksums and signatures.

### Question 3 — Choosing the Maven Plugin

The project uses Maven, has a standard POM, and wants to release via a single deploy command in the Maven lifecycle. The team does not want to build an HTTP client to drive every deployment state.

**Question:** Which tool should be considered first?

**Answer and explanation:**

Central Publishing Maven Plugin is the natural starting choice because it integrates with the Maven lifecycle and is provided by Sonatype for the Central Publisher Portal workflow. The team must pin the plugin version, configure the publishing server ID, and supply the Central Portal user token via settings.xml or a secret store.

Central Publisher API remains suitable if the team needs deeper CI control or uses a bundle built in a separate job. However, if the need is simply standard Maven integration, writing a custom API client increases the code requiring maintenance and error handling.

### Question 4 — Choosing the Portal Publisher API

An organization has a custom release pipeline: build on one runner, inspect the bundle on another runner, approve via an internal system, then publish from a restricted-permission job. The organization wants to store the deployment ID and decide the exact moment to publish.

**Question:** Why might the Portal Publisher API fit better than running a single Maven deploy command?

**Answer and explanation:**

The Publisher API gives CI the ability to upload bundles, receive deployment IDs, query status, and publish or drop according to the lifecycle. This fits multi-gate pipelines with approvals external to Maven. The pipeline must keep the exact built/verified bundle, store the deployment ID durably, and handle timeouts by querying the existing deployment.

In exchange, the team must implement polling, bounded retries, FAILED handling, approval, and release record logging themselves. The API fits when workflow control benefits outweigh the extra operational overhead.

### Question 5 — USER_MANAGED and AUTOMATIC

One small team wants a releaser to inspect Validation Results and perform final confirmation before artifacts go public. Another team already has full automated checks and allows the Portal to publish automatically as soon as validation succeeds.

**Question:** Which publishing type should each team choose?

**Answer and explanation:**

- The team needing human confirmation chooses USER_MANAGED. The deployment is uploaded and validated; when state is VALIDATED, an authorized person inspects and publishes.
- The team allowing automation after validation can choose AUTOMATIC. The Portal automatically proceeds to publish after validation succeeds.

AUTOMATIC does not mean skipping validation. Regardless of the type chosen, CI must still monitor the final state and verify artifacts after publishing.

### Question 6 — Understanding Deployment States

The Upload API returns HTTP 201 and a deployment ID. One minute later, the status API returns HTTP 200 with deploymentState set to VALIDATING.

**Question:** Can the release be marked complete?

**Answer and explanation:**

Not yet. HTTP 201 indicates the upload request created a deployment; HTTP 200 from the status API indicates the status query succeeded. VALIDATING means the Portal is checking the bundle. A release is considered complete only when the deployment reaches PUBLISHED and artifacts can be downloaded from Maven Central.

The pipeline should save the deployment ID and continue polling with appropriate sleep intervals, timeouts, and error handling.

### Question 7 — SNAPSHOT Without Validation Results

A team publishes version 3.1.0-SNAPSHOT to Central Portal Snapshots. The upload succeeds, yet the team cannot find Validation Results like those for a release.

**Question:** Is this necessarily an error?

**Answer and explanation:**

No. SNAPSHOTs go through a separate repository and do not run component validation like releases. The team should check that the namespace has SNAPSHOT enabled, the endpoint is exact, metadata/artifacts can be downloaded, and Maven/Gradle consumers can resolve the test build. SNAPSHOT quality must be verified by the team's tests and CI.

Do not send a SNAPSHOT version through the release deployment workflow expecting the same validation states.

### Question 8 — Parent POM in a Multi-Module Project

A project has a parent POM and three child modules. The reactor build succeeds, yet an independent consumer reports Non-resolvable parent POM when downloading a child module from Central.

**Question:** What needs to be investigated?

**Answer and explanation:**

The reactor build can pick up the parent from relativePath or the local Maven repository. That does not prove the parent was published. Check whether the parent POM was included in the release bundle or previously published, whether the parent's GAV in the child POM is accurate, and whether the entire ancestor chain can resolve.

Create a consumer fixture outside the checkout with a fresh local repository and an empty relativePath to test fetching the parent from the repository.

### Question 9 — OSSRH Compatibility

A project currently uses nexus-staging-maven-plugin and wants to minimize changes now that OSSRH has shut down.

**Question:** Which migration path can be considered? What does close mean?

**Answer and explanation:**

You can evaluate the OSSRH Staging API compatibility service if the plugin version and workflow fall within the supported compatibility scope. Replace the old endpoint with the compatibility endpoint, swap the OSSRH token for a Central Portal user token, and check the plugin/version.

In this workflow, close transfers the staging repository to the Central Publisher Portal. Close does not mean the deployment is PUBLISHED; locate the deployment on the Portal, inspect validation, and publish according to publishing type.

### Question 10 — Maven-Like PUT API

A pipeline uses Gradle maven-publish to PUT files to the OSSRH Staging API compatibility endpoint. Logs show all PUTs succeeded, yet no deployment appears on the Portal.

**Question:** Which step might be missing?

**Answer and explanation:**

The Maven-like PUT API does not automatically know the boundary of a deployment. After uploading all POM, JAR, classifiers, signatures, and checksums, the pipeline must call the manual upload endpoint from the same egress IP to convert the repository into a Portal deployment. If it cannot call immediately, use manual search to find the repository key and then upload that repository.

The compatibility service repository key and the Portal deployment ID are two distinct identifiers.

### Question 11 — Release GAV Already PUBLISHED

A team discovers a bug in the JAR after version 1.5.0 has reached PUBLISHED. The team wants to re-upload the fixed file while keeping the same GAV.

**Question:** How should this be handled?

**Answer and explanation:**

Do not overwrite a published component. Release GAVs on Maven Central are immutable. Fix the source, bump the version, rebuild, test, sign, generate checksums, and release a new version, for example 1.5.1. Write release notes or notify of the change per project process.

### Question 12 — Upload Timeout and Rerun

CI times out right after sending the upload request and has not received a deployment ID yet. An automatic job rerun is about to re-execute the upload.

**Question:** What must be done before resending?

**Answer and explanation:**

Look up Central Portal by deployment name, namespace/GAV, and upload timestamp to determine whether the previous request created a deployment. If a deployment is found, save the ID and continue status polling. If undetermined, do not upload blindly as it could create duplicate deployments.

For a deployment that already has an ID, reruns should query status using that ID, without creating a new bundle or re-uploading.

## 6. Workflow Selection Scenarios

In this section, read the context and write your solution before looking at the sample answer. Each scenario should answer four points: which workflow to choose, why, what to verify, and what would make that choice no longer suitable.

### Scenario A — New Maven Library, Single Release with Human Approver

**Context**

The team develops a single-module Java library with Maven. The POM and tests are stable. Each release is created from a Git tag. The releaser needs to inspect Validation Results before making the version public. The team has no need to integrate approvals with an external system.

**Requirement**

Select the plugin/API and publishing type. List the steps from build until consumers can download the artifact.

**Sample Answer**

Choose Central Publishing Maven Plugin combined with USER_MANAGED. The reason is the project uses Maven and needs a manual confirmation step after validation; the plugin integrates with the Maven lifecycle, while USER_MANAGED keeps publish authority with the releaser.

Recommended flow:

1. Verify the namespace and generate a Central Portal user token.
2. Pin Maven Wrapper, JDK, and plugin versions.
3. Build/test from the Git tag, generating JAR, Sources, Javadoc, and POM metadata.
4. Sign artifacts, generate checksums, and inspect the bundle.
5. Run the publish lifecycle per plugin configuration.
6. Save the deployment ID and monitor to VALIDATED.
7. An authorized person reviews Validation Results and publishes.
8. Monitor to PUBLISHED, download POM/JAR, and run consumer smoke tests.

If the organization later needs approval outside Maven or wants to split build and publish into separate jobs, consider the Portal Publisher API.

### Scenario B — Custom CI with Multiple Gates and Immutable Artifact Store

**Context**

A team has a pipeline with build, test, sign, security scan, approval, and publish stages. Bundles are stored in an immutable artifact store. The publish job must not check out source or re-run the compiler. The system needs to persist the deployment ID to resume if the runner is interrupted.

**Requirement**

Select the Central integration approach and describe how to guarantee the exact set of bytes is published.

**Sample Answer**

Choose Central Publisher API and USER_MANAGED if organizational approval must occur before the final publish action. The build job generates the Maven Repository Layout bundle, signs it, and creates a manifest/checksum. The bundle is stored immutably along with its SHA-256. The verify job checks the POM, GAV, classifiers, checksums, and signatures. The approval gate approves that exact bundle. The publish job retrieves the archive, compares SHA-256, uploads, and saves the deployment ID.

If the upload job times out after getting an ID, query status by ID. If it times out before getting an ID, check the Portal before re-uploading. Never rebuild or re-sign in the publish job. Once VALIDATED, perform approval/publish and verify remote artifacts.

This option has higher operational cost than the Maven plugin because the team must maintain the API client and handle polling/retries, but it fits separation of duties and multi-gate requirements.

### Scenario C — Gradle Project Using Legacy Nexus Plugin

**Context**

A multi-module Gradle project has used gradle-nexus/publish-plugin for years. The team wants to migrate to Central Portal within one sprint, minimize build structure changes, and lacks time to write a custom API client.

**Requirement**

Propose a short-term approach and criteria to decide whether to keep it long term.

**Sample Answer**

Evaluate the OSSRH Staging API compatibility service because the current plugin uses the Nexus Repository Manager 2 Staging API model and may fall within the compatibility-tested plugin group. Update the endpoint to the compatibility service, swap the token for a Portal user token, test on a new GAV, and confirm the close action creates a deployment on the Portal.

This is a transition step, not a full restoration of legacy Nexus. Check per-user/IP limits, plugin versions, and close behavior. If CI is distributed across multiple runners/IPs or needs clearer deployment control, evaluate migrating to the Portal Publisher API or a community Gradle solution with reliable maintainers.

### Scenario D — Gradle maven-publish and No Deployment Appears

**Context**

A pipeline uses Gradle maven-publish to PUT files to the compatibility deploy/maven2 endpoint. Logs show all PUTs succeeded, yet no deployment appears on Central Portal.

**Requirement**

Explain the likely cause and the completion step.

**Sample Answer**

Gradle maven-publish is a Maven-like publisher and does not emit a Nexus staging close signal. After all files are PUT, a POST to manual upload/defaultRepository/<namespace> from the same IP that uploaded is required. If the pipeline cannot retain the runner, use manual search to obtain the repository key and then call manual upload/repository/<key>. Save the Portal deployment ID from the conversion response and monitor state on the Portal.

If PUT requests were split across multiple egress IPs, check repository grouping limits by IP. Consolidate upload and manual upload onto the same runner or switch directly to the Portal API.

### Scenario E — SNAPSHOT for Continuous Integration Across Application Teams

**Context**

An API library changes daily. Three application teams need the latest build from the develop branch for integration testing. There is no requirement to issue an official release yet.

**Requirement**

Select the version, namespace, endpoint, and verification method. Explain why the release workflow should not be used.

**Sample Answer**

Use a version ending in -SNAPSHOT, enable SNAPSHOT publishing on the namespace in Central Portal, and publish to the Central Portal Snapshots repository. Maven can use a Central Publishing Maven Plugin version supporting SNAPSHOTs or Maven Deploy Plugin with snapshotRepository. Gradle can use maven-publish pointing to the snapshot endpoint.

Consumers declare a dedicated snapshot repository and enable snapshots. When checking new builds, intentionally use Maven -U or Gradle --refresh-dependencies. Record the commit SHA of each build because the same SNAPSHOT version can be updated. SNAPSHOTs do not run component validation like releases and are purged after 90 days; the team's CI tests must ensure quality.

Do not use the release workflow because SNAPSHOTs are not immutable versions and are not processed as release deployments.

### Scenario F — Multi-Module with Parent and BOM

**Context**

A Maven project has a parent POM, a BOM, and four JAR modules. Parent/BOM contain dependencyManagement and pluginManagement. The team wants to publish once so consumers can use any module.

**Requirement**

State the components needed in the release set and how to verify consumability.

**Sample Answer**

List GAVs for the parent POM, BOM, and four JAR modules. Parent/BOM have packaging pom, so the main artifact is the POM; do not create dummy JARs. Each JAR module needs a POM, main JAR, Sources JAR, Javadoc JAR, signatures, and checksums as required. Verify child POMs reference the exact parent/BOM and all ancestors resolve.

You can publish in the same reactor/bundle if plugins and configuration support all modules. If splitting deployments, publish parent/BOM first, verify they download cleanly, and then publish children. After PUBLISHED, create a consumer project outside the checkout with a fresh Maven local repository and dependency tree to prove parent, BOM, and modules all resolve from the public repository.

### Scenario G — Release Is VALIDATED but Not Yet Public

**Context**

A USER_MANAGED deployment is VALIDATED. The releaser is waiting for the product owner to confirm release notes content. A team member wants to re-run upload to “make sure the files are up”.

**Requirement**

Choose the next action and explain what not to do.

**Sample Answer**

Keep the current deployment and wait for approval. Once the product owner confirms, an authorized person publishes the VALIDATED deployment via Portal UI or API. Do not re-upload the bundle because the Portal already holds a validated deployment; re-uploading can create duplicate deployments or cause confusion. If you need to verify files, inspect the deployment contents/Validation Results and the saved bundle checksum.

### Scenario H — Fixing a Bug After Release PUBLISHED

**Context**

Consumers discover a bug in version 4.2.0. The team fixed the source and wants to upload a new JAR to the exact GAV 4.2.0 to avoid asking consumers to change dependencies.

**Requirement**

Propose handling aligned with Maven Central's immutability.

**Sample Answer**

Do not modify the contents of an already PUBLISHED GAV. Create a new version, for example 4.2.1, update release notes, build/test/sign/checksum, and publish through the release workflow. Notify consumers to upgrade the dependency. If impact needs to be minimized, issue a fast patch release, but it must still use a new GAV.

## 7. Template for a Reasoned Solution

When writing a workflow selection report for a real project, use the structure:

~~~text
Goal:
Publication type: RELEASE / SNAPSHOT
Build tool:
Current integration:
Namespace and GAV:
Chosen workflow:
Publishing type:
Endpoint/repository:

Reasons for choosing:
1.
2.
3.

Verification steps:
1. Build and inspect artifacts.
2. Upload and save deployment ID (if release).
3. Validation/publish or SNAPSHOT repository check.
4. Consumer test from clean cache.

Alternative option:
Reason not chosen:

Risks and mitigations:
Acceptance criteria:
~~~

A high-quality solution must state observable evidence. For example, “use Publisher API because it is flexible” is insufficient; explain that the pipeline needs separate approvals, the deployment ID is stored durably, and reruns must query status instead of re-uploading.

## 8. Matching Scenarios to Workflows Exercise

Match each scenario to the best-fitting approach:

| Scenario | Approach |
| --- | --- |
| 1. New Maven project, lifecycle publish, human reviews validation | A. USER_MANAGED with Central Publishing Maven Plugin |
| 2. Multi-gate pipeline, need to retain deployment ID and control status | B. Central Publisher API |
| 3. Project using Nexus Staging Plugin, needs fast migration | C. OSSRH Staging API compatibility service |
| 4. Gradle maven-publish PUT via compatibility endpoint | D. Manual upload after PUT, same IP |
| 5. Develop branch sharing unstable builds | E. SNAPSHOT repository, namespace enabled |
| 6. Organization allows auto publish after validation | F. AUTOMATIC publishing type |

**Answers:** 1-A, 2-B, 3-C, 4-D, 5-E, 6-F.

**Explanation:** each option corresponds to a deciding characteristic: build tool/lifecycle, level of CI control, existing legacy API, PUT style without a close signal, version type, and approval policy. Never choose an approach simply because the team is familiar with a plugin name.

## 9. Reasoning Fallacies to Avoid

| Insufficient Argument | Why Insufficient | Better Reasoning |
| --- | --- | --- |
| “Upload succeeded means the release is done” | Upload only creates a deployment; validation/publish still follow | State deployment ID, PUBLISHED state, and remote artifact verification |
| “Close succeeded means Central published it” | Compatibility close moves the staging repository to Portal | Check the Portal deployment and proceed with validation/publish |
| “GAV is valid so publishing is allowed” | GAV does not prove namespace ownership | Verify namespace and account permissions |
| “Having a JAR is enough” | Missing POM metadata, Sources/Javadoc, checksums, or signatures | Check the entire publication file set |
| “SNAPSHOT lacking Validation Results is an error” | SNAPSHOTs do not go through component validation like releases | Check namespace, endpoint, metadata, and consumer |
| “Can re-upload a release GAV to fix a bug” | Published release components are immutable | Create a new version and notify consumers |
| “On rerun just re-run upload” | Can create duplicate deployments after a timeout | Query old deployment by ID or check Portal first |
| “Gradle maven-publish equals Nexus Staging Plugin” | PUT does not create deployment boundaries automatically | Call manual upload or use Portal API |
| “BOM replaces parent POM” | BOM imports dependency constraints; parent is an inheritance relationship | Pick the right mechanism for the configuration goal |

## 10. Grading Rubric

| Competency | Points |
| --- | ---: |
| Distinguishing releases, SNAPSHOTs, and namespace conditions | 15 |
| Choosing the right plugin/API for the build tool and CI | 20 |
| Explaining publishing type and deployment lifecycle | 15 |
| Accurately identifying GAV, POM, classifiers, signatures, and checksums | 15 |
| Explaining multi-module/parent/BOM handling | 10 |
| Proposing safe rerun and error handling | 10 |
| Specifying consumer/post-publish verification evidence | 10 |
| Clearly presenting alternatives and risks | 5 |
| **Total** | **100** |

Suggested evaluation tiers:

- **90–100:** Chooses the right workflow, explains trade-offs, and provides complete acceptance evidence.
- **75–89:** Picks the right main direction, yet misses a few checks or error handling steps.
- **60–74:** Knows the tools, yet fails to tie choices to release states and CI needs.
- **Below 60:** Needs to review GAV/namespace, release/SNAPSHOT, validation/publish, and artifact verification.

## 11. Submissions

Each learner submits:

1. Answers to the 12 review questions.
2. Solutions to at least 4 of the 8 scenarios, mandatorily including one release scenario and one SNAPSHOT scenario.
3. Scenario-to-workflow matching table.
4. One short report following the template in section 7.
5. List of evidence to collect to prove the release completed.

Learners may pick different scenarios, yet must clearly explain assumptions. If a project does not use a particular tool, still state the conditions under which that tool would or would not fit.

## Official References

- [Sonatype: Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — Central Publishing Maven Plugin.
- [Sonatype: Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — upload, status, publish, and drop deployment.
- [Sonatype: Portal OSSRH Staging API](https://central.sonatype.org/publish/publish-portal-ossrh-staging-api/) — compatibility service, manual upload, and limitations.
- [Sonatype: Publishing -SNAPSHOT Releases](https://central.sonatype.org/publish/publish-portal-snapshots/) — enabling namespace, publishing, and consuming SNAPSHOTs.
- [Sonatype: Publishing Requirements](https://central.sonatype.org/publish/requirements/) — GAV, POM metadata, Sources/Javadoc, checksums, and signatures.
- [Sonatype: Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/) — validation, publishing, and deployment lifecycle.

The scenarios and GAVs in this exercise are hypothetical for learning purposes. Before applying to a real project, check Sonatype documentation and your plugin version; never use example namespaces to publish artifacts.
