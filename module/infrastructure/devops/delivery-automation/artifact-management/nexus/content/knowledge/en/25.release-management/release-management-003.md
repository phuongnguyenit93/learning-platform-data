# Evaluating Staging, Tagging, and Edition-Based Support

## 1. The Problem: How Should Release Candidates Be Controlled?

A development team uses Sonatype Nexus Repository to store artifacts across multiple services. On each CI build, the pipeline generates JARs, npm packages, container images, and configuration files. Artifacts must be tested in a UAT environment before being published to production consumers.

If every build publishes directly to the production repository, consumers may accidentally pull untested builds. If a new repository is created for each build, repository counts grow rapidly, complicating cleanup and administration. The team needs a workflow that can:

- Group components of the same build into a release candidate.
- Expose candidates on an endpoint restricted to the testing group.
- Track candidates through development, UAT, and production stages.
- Promote an approved build to the next repository.
- Discard failed builds without accidentally deleting other releases.
- Retain metadata to trace which build reached production.
- Determine which tagging/staging capabilities are available in the edition in use.

Nexus Repository provides building blocks for this workflow: hosted repositories, component tags, and REST endpoints to move or delete components. CI/CD orchestrates testing steps and decides when to invoke promotion. Staging and Build Promotion capabilities are only available in properly licensed Nexus Repository entitlements; you cannot assume Community Edition provides this feature.

This lesson belongs to the **Release Management** chapter in the module on operating Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release pipeline. Its specific focus is **evaluating staging, tagging, and edition-based support**.

After this lesson, you will be able to:

1. Explain what problem staging solves in the artifact lifecycle.
2. Distinguish stage-based hosted repositories from group repositories used as read endpoints.
3. Explain tagging, component-level tag scope, and how to attach build tags.
4. Evaluate Staging/Build Promotion availability across Community, Pro, and Pro+.
5. Identify hosted formats supported by staging and version policy constraints.
6. Use the move/delete REST APIs in a controlled manner.
7. Design an incoming → UAT → production pipeline with quality gates and approvals.
8. Avoid confusing Nexus 3 Staging with the legacy Nexus 2 staging model.
9. Handle tag collisions, failed moves, failing builds, and cleanup.
10. Verify promotion, repository visibility, audit evidence, and rollback plans.

> This lesson is based on current Sonatype documentation verified on 2026-11-30. Edition, entitlement, Nexus version, and repository type determine actual capabilities. Cross-check your instance's feature matrix and API Reference before planning implementation. Example repository names, projects, build IDs, and endpoints are illustrative.

## 2. What Does Staging in Nexus Repository Solve?

### 2.1. Staging Creates Control Points in the Artifact Lifecycle

Staging is the practice of advancing components through a sequence of hosted repositories corresponding to release stages. For example:

~~~text
maven-incoming
      |
      v
maven-uat
      |
      v
maven-releases
~~~

Each repository represents a usage state:
- Incoming: artifacts just published by CI, not yet ready for broad consumers.
- UAT: artifacts that passed initial checks, currently consumed by testers or acceptance test systems.
- Releases: artifacts approved for production consumers to download.

Nexus supports moving components between hosted repositories. This enables organizations to isolate release candidates, promote qualifying ones, or remove rejected candidates from the pipeline.

### 2.2. Why Not Use a Single Repository?

If all builds appear in the same release repository:
- Consumers might accidentally resolve unapproved snapshots or candidates.
- It becomes hard to distinguish UAT-tested artifacts from freshly published ones.
- Access permissions are difficult to segment by stage.
- Cleanup might accidentally delete artifacts actively used in production.
- Audits struggle to answer which build was released.

Separating repositories by lifecycle stage lets operators create corresponding groups:
- Development group for developers.
- UAT group for testers.
- Production group for consumers.

Each stage's endpoint remains stable while members can be managed by design. Read permissions for each user group are assigned to the appropriate repository/group.

### 2.3. Staging Is Not a Compute Environment

Nexus does not run application tests in place of CI, nor does it independently decide whether a release meets quality standards. Staging is an artifact-management capability for moving components between repositories. CI/CD, test platforms, security scanning, and release approvals must supply the results deciding when to move or delete.

### 2.4. Key Benefits

| Need | How Staging helps |
| --- | --- |
| Isolate candidates | Holds components in a hosted repository dedicated to the current stage |
| Group a build | Tags multiple components into a logical group |
| Promote | Moves selected components to the next hosted repository |
| Discard | Deletes components of failing candidates |
| Traceability | Retains tags/metadata linked to build and lifecycle |
| Visibility management | Grants read access per stage's group/repository |
| Cleanup | Applies retention by lifecycle |

Documentation: [Sonatype Staging](https://help.sonatype.com/en/staging.html), [Staging Concepts](https://help.sonatype.com/en/staging-concepts.html).

## 3. Evaluating Editions and Entitlements

### 3.1. Do Not Infer Capability Simply from Running Nexus

Nexus Repository comes in multiple editions and deployment models. The feature matrix distinguishes Community, Pro, and Pro+ capabilities. Staging & Build Promotion is available in eligible paid entitlements; Community Edition does not provide Staging & Build Promotion.

According to current feature availability:

| Edition | Deployment model | Staging & Build Promotion | Tagging |
| --- | --- | --- | --- |
| Community | Self-hosted | Not available | Lacks this Pro capability |
| Pro | Cloud/SaaS, SAGE, self-hosted | Available | Available |
| Pro+ | Cloud/SaaS, SAGE, self-hosted | Available | Available |
| Enterprise | Cloud/SaaS, SAGE, self-hosted | Listed on dedicated Staging page; verify tenant/deployment entitlement | Verify entitlement and available APIs on instance |

The dedicated Staging page lists Nexus Repository Pro, Pro+, Enterprise Sonatype Cloud, and Self-Hosted as entitlements with Staging. The current overview editions page does not list Staging as a separate row in its comparison table. Therefore, for Enterprise or Cloud tenants, verify actual capabilities in your instance's entitlement and API/UI rather than inferring solely from the overview table.

Sources: [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html), [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html).

### 3.2. Questions to Verify Before Designing

1. Does the instance run Community, Pro, or Pro+?
2. Is it self-hosted or Nexus Repository Cloud?
3. Does the entitlement include Staging & Build Promotion?
4. Is Tagging granted under the entitlement?
5. Does the Nexus version have the required REST endpoints?
6. Are the repository formats in use supported by staging?
7. Do the source and destination hosted repositories share the same version policy?
8. Are there any Docker group writable members affecting the promotion flow?

Do not implement a workflow based on an API example before confirming the endpoint exists on your exact instance version.

### 3.3. When Community Lacks Staging & Build Promotion

Organizations can still manage hosted repositories and build a release process with custom automation, but must not represent it as Nexus Community's Staging/Build Promotion feature.

Options:
- Keep candidates in hosted incoming and use organization-managed scripts/orchestrators.
- Create stage-based hosted repositories using a format-appropriate, verified artifact transfer mechanism.
- Upgrade to an entitlement with Staging if native functionality is required.
- Store release metadata and approvals in a CI/release catalog system.

Custom automation replacements must handle consistency, conflicts, checksums, permissions, retries, auditing, and cleanup. Do not assume a file-copy script matches all native Nexus move behaviors.

## 4. Building Blocks of Staging

### 4.1. Hosted Repositories

Staging uses hosted repositories as start/end points for components. Example Maven flow:

~~~text
maven-incoming  (hosted)
maven-uat       (hosted)
maven-releases  (hosted)
~~~

Producers upload to incoming. When a build passes checks, CI calls the API to move selected components to UAT. After approval, CI or a release manager moves them onward to releases.

Repositories must share compatible formats and satisfy version policy constraints. Hosted repositories must also have permissions and deployment policies configured for their lifecycle stage.

### 4.2. Component Tags

Tags apply a logical label to group components. Examples:

~~~text
project-billing-build-8421
release-train-2026-q4
hotfix-2026-11-30-01
~~~

Nexus Staging uses tags to select a build's components in move/delete commands. Tags can carry descriptive data via attributes depending on tagging API capabilities.

Key point: **tags are applied at the component level, not per individual asset**. A Maven component contains a POM, JAR, sources JAR, and checksum assets; tagging the component identifies it as one logical unit. Do not plan to tag a single asset inside a component separately.

### 4.3. REST Endpoints

Staging uses REST APIs to move components from one hosted repository to another, or delete components matching search criteria.

Move endpoint:

~~~http
POST /service/rest/v1/staging/move/{repository}
~~~

Delete endpoint:

~~~http
POST /service/rest/v1/staging/delete
~~~

Tagging has dedicated REST APIs to create and manage tags. Check your instance's API Reference for exact schemas and privileges.

### 4.4. CI/CD as the Orchestrator

Nexus provides repository/tag operations. CI/CD decides:
- Which build ID gets tagged.
- When a candidate is ready.
- Which tests must pass.
- Who is authorized to approve.
- When to move to UAT/production.
- Which candidates are discarded.
- Which metadata must be stored as evidence.

Never let an automated upload step be interpreted as release approval.

## 5. Tagging: Creating a Build Identity

### 5.1. Why Tags Matter

A single build can produce multiple components:

~~~text
billing-api:2.8.0
billing-common:2.8.0
billing-client:2.8.0
billing-migration:2.8.0
~~~

If moving by only a single component name or version, the pipeline might miss dependent artifacts. Applying the same build tag to every component of the same release candidate enables batch operations.

Example tag:

~~~text
billing-api-build-8421
~~~

This tag is the key for querying every component marked as part of the same build.

### 5.2. Tag Naming Rules

Adopt a stable and unique convention:
- Project/service.
- Build ID or pipeline run ID.
- Optionally include a release train if grouping multiple projects.
- Avoid unnecessarily long names.
- Avoid characters difficult to URL-encode in APIs.
- Never reuse tags across different builds.

Examples:

~~~text
billing-api-build-8421
release-train-2026q4-07
payments-hotfix-20261130-01
~~~

Tag collisions can cause a move command to select components from different builds by mistake. Tags must be unique within management scope and have a cleanup procedure.

### 5.3. Tagging Components

Typical workflow:
1. CI builds components.
2. Uploads components to hosted incoming.
3. Obtains component IDs or identifies components via matching criteria.
4. Creates/associates the tag with the build's components.
5. Saves build ID, tag, and component list in the CI record.
6. Verifies the count of tagged components matches the build manifest.

Tagging documentation provides APIs to create and apply tags. Example create tag endpoint:

~~~http
POST /service/rest/v1/tags
~~~

Non-administrators require appropriate `nx-tags` privileges to call tagging APIs. Specific privileges must be verified in the instance's API Reference.

Sources: [Sonatype Tagging](https://help.sonatype.com/en/tagging.html), [Automation](https://help.sonatype.com/en/automation.html).

### 5.4. Tag Attributes and Metadata

Tags can hold JSON attributes for traceability, for example:

~~~json
{
  "pipeline": "billing-release",
  "runId": "8421",
  "gitCommit": "a1b2c3d4",
  "createdBy": "ci-release-service",
  "releaseCandidate": "2.8.0-rc.1"
}
~~~

This is illustrative data. Do not place tokens/passwords, sensitive data, or very large payloads inside tag attributes.

Tags and metadata assist with search/traceability, but do not create authorization boundaries. Do not rely on tag metadata to grant namespace permissions or replace RBAC/content selectors.

### 5.5. Tag Lifecycle

Tags require governance:
- Create at the right moment once uploads finish.
- Do not attach before the complete set of build components is known.
- Record tag → pipeline run → commit mappings.
- Never reuse old tags for new builds.
- Handle leftover tags when builds fail.
- Clean up expired tags per policy.
- Do not delete tags still needed for audit or release traceability.

Sonatype best practices recommend short tags with conventions that avoid collisions, and using the `Admin - Cleanup tags` task to purge old/unused tags. Excessively large attributes can degrade performance and increase storage consumption.

Source: [Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html).

## 6. Incoming → UAT → Production Workflow

### 6.1. Build Phase

Developer pushes code. CI:
1. Checks out source and records commit SHA.
2. Resolves dependencies through approved groups/proxies.
3. Builds and runs unit/integration tests.
4. Publishes components to incoming hosted.
5. Applies the same build tag to all components in the batch.
6. Stores manifest, component list, checksums, and pipeline run ID.

Example:

~~~text
Incoming repository: maven-incoming
Tag: project-billing-build-8421
Components:
  com.acme:billing-api:2.8.0-rc.1
  com.acme:billing-common:2.8.0-rc.1
  com.acme:billing-client:2.8.0-rc.1
~~~

Do not publish to the production release repository at this stage.

### 6.2. Test Phase

When the candidate is ready, CI invokes move to UAT:

~~~text
maven-incoming
      |
      | move components with tag
      v
maven-uat
~~~

Testers/deployment test jobs read via the UAT group. Tests cover:
- Functional and integration.
- Compatibility.
- Security policy/SCA.
- License checks.
- Signature/checksum/provenance.
- Smoke tests in a production-like environment.

If a step fails, the candidate is held or discarded by authorized decision. Do not delete immediately on a transient test timeout; distinguish environment failures from artifact defects.

### 6.3. Release Phase

Once UAT and approvals pass, CI/release manager moves the build to production hosted:

~~~text
maven-uat
    |
    | approved move by tag
    v
maven-releases
~~~

Production consumers use only the approved group/repository. Record:
- Tag.
- Build ID.
- Source commit.
- Destination repository.
- Component list.
- Approval and approver.
- Timestamp.
- Digest/manifest.
- API response and log reference.

### 6.4. Discarding Candidates

If a build fails and no longer needs to be kept in UAT/incoming, the Staging delete endpoint can delete components matching search criteria/tags. This is a destructive operation. Verify:
- The tag matches only the rejected build.
- Repository scope is correct.
- No other release shares the tag.
- Approval/retention policy permits deletion.
- The candidate is not being preserved by testers or incident teams as evidence.

Do not use the delete endpoint as a default cleanup tool for all old builds. Cleanup policies and lifecycle retention are more appropriate for periodic housekeeping.

## 7. Move and Delete REST APIs

### 7.1. Move by Tag

Sonatype documentation illustrates the endpoint:

~~~http
POST /service/rest/v1/staging/move/uat?tag=project-abc-142
~~~

Lab curl example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "https://nexus.example.internal/service/rest/v1/staging/move/uat?tag=billing-api-build-8421"
~~~

The target repository path in the example is `uat`. The `tag` query selects the group of components to move. In production:
- Obtain exact URLs and parameters from Swagger on your specific instance.
- Properly URL-encode query parameters.
- Use an identity with move permissions scoped to the workflow.
- Verify source/destination repositories and version policies.
- Inspect the response body, not just HTTP 200.
- Cross-check the component list before and after.

The API documentation may support search criteria other than tags. Do not invent search expressions without checking the schema.

### 7.2. Delete by Tag

Endpoint:

~~~http
POST /service/rest/v1/staging/delete?tag=billing-api-build-8421
~~~

Example:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --request POST \
  "https://nexus.example.internal/service/rest/v1/staging/delete?tag=billing-api-build-8421"
~~~

Do not run illustrative commands on production. Before deleting:
1. Preview the list of components matching the tag via API/search.
2. Confirm repository scope.
3. Confirm tag uniqueness.
4. Save manifest/component IDs and approval.
5. Invoke delete in a lab or under an approved production change.
6. Verify the response lists the deleted components.
7. Confirm other releases are unaffected.

### 7.3. The Move API Is State-Changing

Do not blindly retry POST requests. If a request times out, the move may have completed on the server while the client lost the response. Before retrying:
- Query the destination repository.
- Check components/tags at both source and destination.
- Cross-reference API responses if request IDs/logs exist.
- Determine the current state.
- Proceed only once you know whether the previous call succeeded, failed, or partially completed.

Design jobs with workflow-level idempotency: query state, check target, record movement, and then decide the next step.

### 7.4. Authorization

Staging/tagging has dedicated privileges. Non-admins require permissions matching the operation. Do not grant `nx-admin` to a pipeline just to invoke a move endpoint. Separate:
- Identity uploading to incoming.
- Identity tagging/selecting builds.
- Identity moving/promoting.
- Identity deleting/discarding.
- Read-only identity for consumers.

If using a single CI service account, its role should contain only actions actually required for that pipeline and must never be exposed to untrusted PR jobs.

## 8. Version Policy and Staging Limitations

### 8.1. Move Only Between Repositories with the Same Version Policy

Staging only supports moving between repositories that share the same version policy. You cannot move from a snapshot repository to a release repository via staging move.

Examples:
- maven-incoming with Release version policy → maven-uat Release → maven-releases Release.
- Snapshot candidates must stay in a compatible snapshot system and cannot be moved to Release using the staging endpoint.

Before building a pipeline, compare source and destination version policies. If they differ, design an appropriate release mechanism rather than calling move and expecting it to succeed.

### 8.2. Supported Hosted Formats

Current Staging documentation lists supported hosted repository formats:

| Format | Staging support |
| --- | --- |
| Apt | Yes |
| Docker | Yes, with configuration limitations |
| Helm | Yes |
| Maven | Yes |
| npm | Yes |
| NuGet | Yes |
| PyPI | Yes |
| Raw | Yes |
| Yum | Yes |

This is the format list from current documentation; verify your running Nexus version/entitlement before implementing.

Do not assume every repository type or format feature moves identically. Staging applies to hosted repositories per supported capabilities.

### 8.3. Special Limitation for Docker Writable Group Members

Staging move is not supported for Docker hosted repositories configured as a writable member of a Docker group repository. Calling move on such a repository will fail.

The reason stems from how Docker image deployment works: an image consists of tags, manifests, and layers. When deploying through a Docker group, manifests/layers already present in any member may not be uploaded to the target hosted repository. The Docker client checks remote files before uploading; thus some layers may already reside in a proxy or another repository outside the tagged component set.

Before using staging for Docker:
- Check whether the hosted repository is a writable member of a Docker group.
- Design separate push/pull endpoints.
- Do not assume a batch move can reconstruct all manifests/layers.
- Verify image digests, manifests, and layers after promotion.
- Test end-to-end in a lab matching production configuration.

### 8.4. Repository Format and Version Compatibility

A supported format table does not guarantee every client, endpoint, or deployment configuration is compatible. Test:
- Source and destination formats.
- Version policies.
- Docker group membership.
- Path collisions.
- Group consumers after move.
- Downloads and checksums/digests after promotion.
- Tasks/cleanup policies to ensure candidates are not lost.

Limitation source: [Sonatype Staging](https://help.sonatype.com/en/staging.html).

## 9. Repository Layout and Stage-Based Visibility

### 9.1. Hosted and Group per Stage

One possible layout:

~~~text
maven-incoming       hosted
maven-uat            hosted
maven-releases       hosted

maven-dev-group      group
  - maven-incoming
  - maven-proxy

maven-uat-group      group
  - maven-uat
  - maven-proxy

maven-prod-group     group
  - maven-releases
  - maven-proxy
~~~

Groups provide consumers a stage-specific endpoint. Group members can be adjusted without requiring clients to change URLs, provided access policies remain sound.

### 9.2. Permissions per Stage

| Identity | Incoming | UAT | Releases |
| --- | --- | --- | --- |
| CI publisher | Add | No | No |
| Developer | Read per policy | No or restricted read | No or read |
| UAT tester | No | Read | No |
| Release manager | Read/browse and workflow promotion | Read/browse and promotion | Per approval |
| Production consumer | No | No | Read |
| Cleanup operator | Per process | Per retention | Narrow permission, approved |

This is a suggested design matrix. Actual permissions must consider cumulative privileges, group membership, anonymous access, and repository-specific actions.

### 9.3. Never Expose Incoming to Production Consumers

The production group must not include incoming/uat if unapproved candidates could resolve from them. This is a configuration error that defeats staging even when the move API works properly.

Check:
- Group member lists.
- Anonymous/default roles.
- Consumer URLs.
- Direct member URLs.
- Package manager caches.
- Roles of production deployment identities.

## 10. Tagging and Metadata for Auditing

### 10.1. Information to Trace

A build tag can include fields such as:
- Project/service.
- CI pipeline and run ID.
- Git commit.
- Build timestamp.
- Release candidate/version.
- SBOM/report URL.
- Provenance/attestation reference.
- Approval/change ID.
- Owner/team.

Do not place secrets, tokens, passwords, private keys, or highly sensitive data into tag attributes.

### 10.2. Tags Do Not Replace Release Manifests

Tags group components. Release manifests describe specific artifacts and digests. A manifest may contain:

~~~json
{
  "release": "billing-api-2.8.0",
  "buildTag": "billing-api-build-8421",
  "sourceCommit": "a1b2c3d4",
  "artifacts": [
    {
      "repository": "maven-releases",
      "path": "com/acme/billing-api/2.8.0/billing-api-2.8.0.jar",
      "sha256": "replace-with-real-digest"
    }
  ]
}
~~~

Values are placeholders. Manifests must be generated from real pipelines, stored with proper permissions, and signed if assurance requires.

### 10.3. Preserving Evidence Across Promotion

When components are moved:
- Retain build tags per policy.
- Save the pre-move component/asset list.
- Save the destination repository and timestamp.
- Record the executing actor/service account.
- Save approvals and pipeline runs.
- After moving, download representative assets and compare digests.
- Record complete/partial/failed status.

Do not assume tags automatically carry full provenance or proof of approval.

## 11. Lifecycle-Based Cleanup and Retention

### 11.1. Candidates and Releases Have Different Lifecycles

| Stage | Suggested retention |
| --- | --- |
| Incoming | Short; keep builds under test and needed for reproduction |
| UAT | Retain for acceptance/review window |
| Production release | Retain for support lifecycle, rollback, and audit |
| Failed candidate | Short retention for investigation; then clean up per policy |
| Tag | Clean up when no longer needed by consumers/processes/audits |
| Release evidence | Per audit/compliance policy |

These are suggestions, not default day counts. Owners, SLAs, rollbacks, and retention obligations determine actual durations.

### 11.2. Combining with Cleanup Policies

Staging can be paired with Cleanup Policies to clean repositories by lifecycle. For example, incoming can purge old builds faster than production releases. Before applying:
- Identify repository stage and owner.
- Check which stages still hold tagged components.
- Ensure cleanup does not delete candidates undergoing UAT.
- Retain releases per rollback/audit policies.
- Test policies in a lab and review matched lists.

### 11.3. Cleaning Up Tags

Unused tags can accumulate. Sonatype recommends using the `Admin - Cleanup tags` task for old/unused tags and choosing short naming schemes to reduce collisions and overhead. Do not delete tags based solely on age if release records still reference them.

## 12. Upgrading from Nexus Repository 2

### 12.1. Nexus 2 Staging Is Incompatible with the Nexus 3 Model

Nexus Repository 3 Staging was redesigned compared to Nexus Repository 2 and is not directly compatible with Nexus 2 staging. Nexus 2 created staging repositories per build; Nexus 3 uses hosted repositories, tags, and REST endpoints as building blocks.

Do not assume:
- Old staging repositories automatically convert into tags.
- Old rules or workflows work as before.
- In-flight staging repositories automatically migrate.
- Nexus 2 promotion scripts work with Nexus 3 endpoints.

### 12.2. Migration Checklist

1. Inventory active Nexus 2 staging repositories.
2. Identify unreleased candidates/builds.
3. Save metadata, ownership, and approvals.
4. Design hosted repositories for each lifecycle stage in Nexus 3.
5. Define a tag naming convention.
6. Map CI pipelines to the new REST APIs.
7. Verify privileges/tagging roles.
8. Test move/delete and version policies.
9. Verify consumer endpoints/visibility.
10. Plan for in-flight candidates before cutover.

Documentation: [Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html).

## 13. Troubleshooting Staging and Tagging

| Symptom | Cause to check | How to verify |
| --- | --- | --- |
| Staging UI/API not visible | Unsupported edition/entitlement or different version | Feature matrix, license, and Swagger |
| POST tag returns 403 | Missing `nx-tags` privilege | Check roles and API security |
| Move returns 404 | Wrong target repository or path/URL | Check endpoint and repository existence |
| Move returns 400/validation error | Invalid search/tag/version policy | Read response body and repository settings |
| Move from snapshot to release fails | Mismatched version policies | Check source/destination version policies |
| Docker move errors | Hosted repo is a writable member of a Docker group | Check Docker group configuration |
| Only part of components moved | Build tag missing on some components or query mismatch | Compare component manifest and tag listing |
| Move succeeds but consumer cannot see it | Group member/permission/cache mismatch | Check direct destination, group, and client cache |
| Tag collision across builds | Non-unique naming convention | Query tag/component mappings |
| Delete removes wrong components | Shared tag or overly broad search | Audit selector, preview, and change records |
| POST times out, unclear if moved | Server finished processing while client lost response | Query source/destination before retrying |
| Candidate invisible to UAT | UAT group missing member or tester lacks read | Group membership and RBAC |
| Production consumers see incoming | Production group includes unapproved member | Check member lists and anonymous privileges |
| Tags/attributes slow down system | Long tags or large/excessive attributes | Audit tag lifecycle and cleanup tasks |
| Nexus 2 script fails on Nexus 3 | Staging API/model changed | Consult migration guide and API Reference |

### 13.1. Isolation Runbook

1. Confirm Nexus version, edition, and entitlement.
2. Confirm both source and destination are supported hosted repositories.
3. Check format and version policy.
4. Check tag existence and component mapping.
5. Verify identity has appropriate tagging/move/delete privileges.
6. Check Docker writable group membership if using Docker.
7. Read response body and Nexus logs.
8. If timed out, query state before retrying.
9. Check group visibility and client caches.
10. Save evidence and update the release record.

## 14. Lab Exercise: Creating a Build Tag and Promoting Through Two Stages

### 14.1. Lab Context

The lab has an entitlement supporting Staging/Build Promotion and three Maven hosted repositories:

~~~text
maven-incoming-lab
maven-uat-lab
maven-releases-lab
~~~

And groups:
~~~text
maven-uat-group-lab
  - maven-uat-lab
maven-prod-group-lab
  - maven-releases-lab
~~~

Create a release candidate containing at least two Maven components.

If the lab uses Community Edition without Staging entitlement, complete the edition evaluation section and simulate the workflow outside Nexus; do not report that native staging ran.

### 14.2. Part A — Check Capabilities

1. Record edition, Nexus version, and deployment model.
2. Check feature matrix/entitlement.
3. Confirm Staging/Tagging APIs in the instance Swagger.
4. Check hosted formats and version policies.
5. Check destination repositories and group membership.

### 14.3. Part B — Publish Build

1. CI builds two lab components.
2. Upload both to maven-incoming-lab.
3. Record component IDs and manifest.
4. Create a unique tag, e.g., `billing-api-build-8421`.
5. Associate the tag with each component.
6. Query the tag and confirm exactly two components.
7. Record pipeline run ID and source commit.

### 14.4. Part C — Promote to UAT

Use the move endpoint in the lab:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_MOVE_USER:$NEXUS_MOVE_TOKEN" \
  --request POST \
  "https://nexus.example.internal/service/rest/v1/staging/move/maven-uat-lab?tag=billing-api-build-8421"
~~~

After calling:
- Inspect the response body.
- Confirm components are in maven-uat-lab.
- Download artifacts via maven-uat-group-lab.
- Compare checksums against the manifest.
- Run integration/acceptance tests.

Do not retry on timeout before querying source/destination state.

### 14.5. Part D — Promote to Production or Discard

If UAT passes:
1. Record tester/release manager approval.
2. Invoke move from the appropriate repository to maven-releases-lab per workflow.
3. Confirm consumers via maven-prod-group-lab pull the right components.
4. Compare checksums and record the release entry.

If UAT fails:
1. Preserve failure test evidence.
2. Confirm the tag selects only this candidate.
3. Review retention/approval.
4. Use the delete endpoint in the lab if deciding to discard.
5. Confirm artifacts no longer exist in the deleted stage.
6. Retain release evidence per policy.

### 14.6. Part E — Test Limitations

In an isolated lab:
- Attempt to move from a snapshot policy to a release policy to observe validation.
- Test duplicate tags.
- Test components omitted when left untagged.
- Test a read-only identity calling move/tag.
- If a Docker lab is available, check writable members of a Docker group and note the staging limitation.
- Verify Community Edition does not expose Staging capabilities if using that edition.

Do not test delete operations or modify production groups.

### 14.7. Evidence Sheet

~~~text
Nexus version:
Edition/deployment/entitlement:
Staging API available:
Tagging API available:
Source hosted repository:
Destination hosted repository:
Format:
Source version policy:
Destination version policy:
Build tag:
Pipeline run ID:
Git commit:
Component IDs/count:
Tag verification:
Move request/status:
Move response:
UAT test result:
Approval reference:
Production move result:
Checksum verification:
Discard/delete result (if any):
Docker group writable member check:
Nexus log/audit reference:
Known limitations:
Reviewer/owner:
~~~

### 14.8. Acceptance Checklist

| Item | Passing evidence |
| --- | --- |
| Edition confirmed | Feature matrix and entitlement |
| Staging/Tagging capability | API/UI matches instance |
| Repository layout | Separate hosted repos for incoming/UAT/release |
| Version policy | Compatible source/destination |
| Format support | Listed among supported formats |
| Unique build tag | Tag mapping matches manifest |
| Component tagging | Correct component-level scope |
| Promotion | Move response and destination verified |
| Quality gate | Tests/approval prior to production |
| Discard safety | Tag scope and approval checked |
| Visibility | Per-stage groups have proper members/RBAC |
| Auditability | Build ID, commit, tag, approval, digest |
| Docker caveat | Writable group member checked if applicable |
| Cleanup | Retention and tag cleanup have owners |

## 15. Self-Assessment Questions

1. What problem does staging solve between build and production?
2. Why are separate hosted repositories needed for incoming, UAT, and production?
3. How do tags group multiple components of a single build?
4. Are tags applied at the component or asset level?
5. Is Staging & Build Promotion available in Community Edition?
6. How do Pro and Pro+ differ from Community regarding this capability?
7. Which hosted formats are supported by current Staging documentation?
8. Why can't you move from a snapshot repository to a release repository?
9. Why does a Docker hosted repository that is a writable member of a Docker group not support staging move?
10. How do the move endpoint and delete endpoint differ in purpose?
11. Why must you query state before retrying a timed-out move POST?
12. What role do group repositories play in stage-based visibility?
13. Why doesn't staging replace unit/integration/security testing?
14. How does Nexus 2 staging differ from Nexus 3 staging?
15. What metadata/evidence must be retained to answer which build was promoted to production?

**Completion criteria:** learners accurately evaluate edition/entitlement before designing staging, create unique tags for a build's components, understand format/version policy/Docker group limits, construct an incoming → UAT → release workflow via REST API, and prove promotion/discard using component lists, API responses, checksums, approvals, and audit evidence.
