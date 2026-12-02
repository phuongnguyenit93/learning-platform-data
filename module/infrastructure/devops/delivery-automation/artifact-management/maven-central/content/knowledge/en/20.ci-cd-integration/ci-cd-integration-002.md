# Identify the release actor from a tag or controlled manual request

## 1. Why must a pipeline clearly identify who initiated a release?

A pipeline may successfully build and upload a Maven Central library yet still lack critical evidence: who requested the release, which commit they released, whether it was based on a tag or a manual request, who approved it, which workflow ran, and which identity signed the artifacts.

If a pipeline only checks that a branch or version has a release-like name, anyone with permission to run workflows or push tags could accidentally trigger a release. A manual workflow could also be run from an unreviewed branch, with a commit not on the main branch or a version not matching the POM. In that case, the release process could use the signing key and publishing token to publish unapproved code.

CI/CD needs to identify the **initiating actor**, **trigger source**, **target being released**, **approver**, and **pipeline execution identity**. These are distinct identities and must be recorded separately.

In the Maven Central artifact management module, this workflow protects the distribution of JVM libraries with clear provenance. This lesson focuses on two trigger paths:

- **Protected release tag:** an authorized person creates/pushes a signed release tag pointing to a reviewed commit on a protected branch.
- **Controlled manual request:** a maintainer selects a specific version and commit from the CI interface, provides a reason/ticket, and the workflow verifies and waits for approval in the release environment.

After this lesson, learners can design release trigger conditions, verify tags and commits, control manual workflows, separate build permissions from publish permissions, store release provenance, and avoid duplicate releases on rerun.

## 2. Distinguishing identities in a release

Do not collapse all information into a single actor field. A release can involve multiple principals:

| Identity | Meaning | Example evidence |
| --- | --- | --- |
| Trigger initiator | Person or bot initiating the event that runs the workflow | Event payload, push actor, or manual dispatch actor |
| Tag pusher | Account that pushed the tag ref to the repository | Git platform push event/audit log |
| Tagger | Name/email recorded inside the annotated tag object | Git tag metadata; not necessarily the tag pusher |
| Manual requester | Person submitting the release request from UI/API | User identity and workflow run inputs |
| Approver | Person approving the protected environment or deployment | Approval/deployment audit log |
| Workflow identity | Workflow, repository, ref, and commit containing the workflow definition | Workflow name, workflow ref/SHA, run ID |
| CI execution identity | Runner or service account executing the job | Runner identity, OIDC subject, or service account |
| Signing identity | OpenPGP key that signed the artifacts | Public key fingerprint |
| Publishing identity | Portal token/account used to upload the deployment | Secret reference/account identity and deployment ID |

For example: a maintainer creates tag v1.4.0; the workflow is executed by a CI bot; another release manager approves the environment; the job signs with a key whose fingerprint is published; Portal receives the bundle under the organization's publishing token. This is a chain of evidence, not a single identity.

### 2.1. Trigger actor is not synonymous with tagger

A Git tag can be a lightweight tag or an annotated tag. An annotated tag contains the tagger's name, email, and timestamp; these fields are written into the object by the tag creator and do not prove which account pushed the tag to the server.

To know who pushed the tag, use the push event actor or the Git platform's audit log. To verify that the tag object was signed by an authorized key, inspect the tag signature and check the signer's fingerprint.

Do not use git log author/committer, tagger name, or email in the tag as a substitute for the authenticated identity of the event initiator.

### 2.2. Recording the actor and rerun initiator

Some platforms distinguish the initial run initiator from the person requesting a rerun. For example, in GitHub Actions:

- github.actor is the actor associated with the initial workflow trigger.
- github.triggering_actor is the actor who triggered the current run, including rerun actions.

During a rerun, the two values may differ. Run permissions are still evaluated against the initial actor in some cases, so you should not record only one value and assume who requested the rerun.

Record both fields if the platform provides them, along with run_id, run_attempt, event name, ref, and workflow SHA. For the approver, pull data from the deployment/environment approval record rather than inferring from the job actor.

## 3. First trigger path: protected release tag

### 3.1. Tag convention

A common convention is to use a tag with a v prefix and release version:

```text
v1.4.0
v1.5.0-rc.1
v2.0.0
```

The tag name must map accurately to the version produced by the POM or Gradle publication. For example, v1.4.0 corresponds to project version 1.4.0; do not publish artifact version 1.4.0-SNAPSHOT under tag v1.4.0.

Depending on project policy, prereleases such as 1.5.0-rc.1 may be allowed. Clearly define whether prereleases may be published to Maven Central or used only in testing repositories. Do not let tag regexes alone decide release policy.

### 3.2. Allow only authorized people to create tags

Configure tag protection/rulesets for the release pattern, e.g. v*:

- Only release maintainers or release bots can create tags matching the pattern.
- Prevent updating/force-moving existing tags.
- Prevent deleting release tags according to retention policy.
- Require tags to point to commits on a protected branch.
- Enable mandatory code reviews before commits are merged.
- Record audit logs of tag creation operations.

Do not treat a tag name starting with v as access control. Protection conditions must be configured on the Git platform, and the pipeline must re-verify tag/ref/commit before using the signing key or publishing token.

In addition to tag rulesets, organizations can maintain an actor allowlist in a repository/org variable. The pipeline matches the event-creating account against this list; the tag ruleset remains the primary control because an allowlist in a script cannot prevent tag creation on the Git server side.

### 3.3. Prefer annotated and signed tags

Annotated tags store metadata of the tagging action; signed annotated tags also include a signature to verify the tagger against a trusted key.

Create an annotated tag:

```bash
git tag -a v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
```

If policy requires signed tags, use:

```bash
git tag -s v1.4.0 -m "Release 1.4.0"
git verify-tag v1.4.0
git push origin v1.4.0
```

The pipeline can check the tag type and signature:

```bash
git cat-file -t "refs/tags/v1.4.0"
git verify-tag v1.4.0
git rev-parse "v1.4.0^{commit}"
```

The git cat-file -t command returns tag for an annotated tag; a lightweight tag points directly to a commit and has no tag object to sign. git verify-tag only verifies the signature against the existing keyring. The pipeline still needs to confirm that the signer fingerprint belongs to the organization's approved key allowlist.

If a project does not require signed tags, it must still control who creates tags, protect tag refs, and verify commits. In that case, do not record that the tag was cryptographically verified.

### 3.4. Verifying commit and version

Before building:

1. Read the tag name and event type.
2. Strip the v prefix according to convention to obtain the expected version.
3. Verify the tag exists and points to a specific commit.
4. Verify that commit belongs to the history of a protected branch, e.g. main.
5. Verify the commit passed code review and CI tests per policy.
6. Read the actual version from Maven/Gradle project metadata.
7. Compare the project version with the version derived from the tag.
8. Reject SNAPSHOT versions on the release path.

Example checking that the commit is an ancestor of the main branch:

```bash
git fetch origin main --no-tags
git merge-base --is-ancestor "$TARGET_SHA" origin/main
```

The command returns exit code 0 when the target commit is an ancestor of origin/main. Replace main with the project's protected release branch if policy permits releasing from another branch.

Do not build from a branch name that can move after the trigger time. After verification, check out the exact immutable commit SHA and record that SHA in provenance.

## 4. Second trigger path: controlled manual request

### 4.1. When is manual dispatch needed?

Manual dispatch is useful when a release requires an authorized person to actively choose the release timing, for example:

- Releasing a hotfix after testing completes.
- Releasing an approved commit without wanting to auto-release every tag.
- Resuming a release workflow that paused before the publish step.
- Running a release on a schedule coordinated with documentation changes or product announcements.

Manual dispatch is a trigger source, not an exemption from checks. The requester only proposes the version and commit; the pipeline still verifies the target, runs tests, produces artifacts, and waits for approval per policy.

### 4.2. Required inputs

A manual request should have a small, meaningful set of inputs:

| Input | Purpose | Verification rule |
| --- | --- | --- |
| version | Release version to produce | Matches project format, no SNAPSHOT, matches project metadata |
| target_sha | Exact commit to release | Valid SHA, exists, and belongs to a protected branch |
| change_ticket | Links request to review/change process | Non-empty, follows internal ticket format if applicable |
| release_note (optional) | Short description of changes | Contains no secrets or content not allowed to be public |

Do not add inputs such as skip_tests, disable_signing, publish_anyway, arbitrary repository_url, or free-form shell commands to production workflows. Those options allow the requester to alter control policies from the UI.

Do not accept private keys, passphrases, or publishing tokens as workflow inputs. Credentials must only be supplied via a secret manager/protected environment.

### 4.3. Running the workflow from a protected ref

The manual workflow must be defined and run from the default branch or a protected release branch. Do not allow the requester to select an arbitrary branch that might contain modified workflow definitions altering control conditions.

The target_sha input specifies which commit to build; it does not determine which workflow definition is trusted. The pipeline needs to:

1. Confirm the workflow run is using an allowed ref.
2. Fetch the target commit from the official repository.
3. Verify the commit belongs to a protected branch.
4. Check out the target SHA to build.
5. Verify version metadata matches the version input.
6. Store the requester and ticket in the release record.

### 4.4. Independent approval

After preflight and build/test succeed, the publish job should be attached to a protected environment, e.g. maven-central-production.

The environment can require:

- Reviewers belonging to the release manager group.
- An approver different from the requester if policy requires separation of duties.
- Allowed deployment branches/tags.
- Only jobs belonging to trusted workflows can access environment secrets.
- Approval record stored alongside the deployment/run ID.

Separating the build/test step from the publish step ensures the test job does not need permission to read the publishing token or signing secret. Only an approved publish job receives credentials to sign and upload.

## 5. GitHub Actions example: identifying tag or manual dispatch

The example below illustrates a workflow with two trigger sources. Adjust main, version rules, and metadata checks according to your project. In production, pin third-party actions by full commit SHA rather than relying solely on version tags.

```yaml
name: Maven Central Release

on:
  push:
    tags:
      - "v*"
  workflow_dispatch:
    inputs:
      version:
        description: "Release version, e.g. 1.4.0"
        required: true
        type: string
      target_sha:
        description: "Approved commit SHA"
        required: true
        type: string
      change_ticket:
        description: "Ticket/change request"
        required: true
        type: string

permissions:
  contents: read

jobs:
  preflight:
    runs-on: ubuntu-latest
    outputs:
      version: ${{ steps.identity.outputs.version }}
      target_sha: ${{ steps.identity.outputs.target_sha }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Identify and validate release request
        id: identity
        env:
          EVENT_NAME: ${{ github.event_name }}
          EVENT_REF: ${{ github.ref }}
          EVENT_REF_NAME: ${{ github.ref_name }}
          EVENT_SHA: ${{ github.sha }}
          INPUT_VERSION: ${{ inputs.version }}
          INPUT_SHA: ${{ inputs.target_sha }}
          CHANGE_TICKET: ${{ inputs.change_ticket }}
          TRIGGER_ACTOR: ${{ github.actor }}
          TRIGGERING_ACTOR: ${{ github.triggering_actor }}
          RELEASE_ACTORS: ${{ vars.RELEASE_ACTORS }}
        run: |
          set -euo pipefail

          if [ "$EVENT_NAME" = "push" ]; then
            case "$EVENT_REF" in
              refs/tags/v*) ;;
              *) echo "Release requires a v-prefixed tag"; exit 1 ;;
            esac

            tag="$EVENT_REF_NAME"
            version="$(printf '%s' "$tag" | sed 's/^v//')"
            target_sha="$EVENT_SHA"

            tag_type="$(git cat-file -t "refs/tags/$tag")"
            test "$tag_type" = "tag"
            git verify-tag "$tag"
            tag_sha="$(git rev-parse "$tag^{commit}")"
            test "$tag_sha" = "$target_sha"

          elif [ "$EVENT_NAME" = "workflow_dispatch" ]; then
            test "$EVENT_REF" = "refs/heads/main"
            test -n "$CHANGE_TICKET"
            version="$INPUT_VERSION"
            target_sha="$INPUT_SHA"

          else
            echo "Unsupported release trigger"
            exit 1
          fi

          for actor in "$TRIGGER_ACTOR" "$TRIGGERING_ACTOR"; do
            case " $RELEASE_ACTORS " in
              *" $actor "*) ;;
              *) echo "Actor is not allowed to request or rerun a release"; exit 1 ;;
            esac
          done

          [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?$ ]]
          case "$version" in
            *SNAPSHOT*|*snapshot*)
              echo "A release version cannot be SNAPSHOT"
              exit 1
              ;;
          esac

          [[ "$target_sha" =~ ^[0-9a-f]{40}$ ]]
          git cat-file -e "$target_sha^{commit}"
          git fetch origin main --no-tags
          git merge-base --is-ancestor "$target_sha" origin/main

          echo "version=$version" >> "$GITHUB_OUTPUT"
          echo "target_sha=$target_sha" >> "$GITHUB_OUTPUT"
          echo "trigger_actor=$TRIGGER_ACTOR" >> "$GITHUB_OUTPUT"
          echo "triggering_actor=$TRIGGERING_ACTOR" >> "$GITHUB_OUTPUT"
```

In the example, a signed annotated tag is mandatory for push triggers. Configure trusted public signing keys on the preflight runner before the git verify-tag command; then verify the signer fingerprint against the allowlist. If the project does not use signed tags, replace that condition with an approved policy and clearly record the actual verification level.

The RELEASE_ACTORS variable is a repository/org variable containing a space-separated list of allowed usernames, e.g. release-manager release-bot. Set this value in platform configuration; do not accept the allowlist from workflow inputs. Checking the actor in the example is an additional layer on top of tag protection and manual access policy.

The preflight job receives neither the signing key nor the publishing token. Outputs consist only of version, commit SHA, and actor information needed by downstream jobs. For tag-triggered runs, the workflow file in the tagged commit may be older than the current workflow; critical releases should invoke a reusable release workflow pinned to a trusted ref/SHA or verify the workflow version/policy before granting publish permissions.

### 5.1. Build and test from the verified commit

The next job checks out the exact SHA output from preflight:

```yaml
  verify:
    needs: preflight
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ needs.preflight.outputs.target_sha }}
      - name: Build and test
        env:
          EXPECTED_VERSION: ${{ needs.preflight.outputs.version }}
        run: |
          set -euo pipefail
          PROJECT_VERSION="$(./mvnw -q -DforceStdout help:evaluate -Dexpression=project.version)"
          test "$PROJECT_VERSION" = "$EXPECTED_VERSION"
          case "$PROJECT_VERSION" in
            *SNAPSHOT*|*snapshot*) echo "Release project version cannot be SNAPSHOT"; exit 1 ;;
          esac
          ./mvnw -B clean verify
```

With Gradle, use the Gradle Wrapper and the project's verification tasks, e.g. ./gradlew clean check. Provide a task/project property that reads the configured version, then compare it with the version output from preflight; do not trust only the input or tag name. In both cases, run checks on a checkout of the target SHA, not branch HEAD.

This job does not need the Central Portal token. If signing is needed during the verify stage per build configuration, grant signing credentials only to a protected release context after policy permits; do not put secrets into builds from pull requests or untrusted refs.

### 5.2. Publish after environment approval

The publish job depends on preflight and verify, and uses a protected environment:

```yaml
  publish:
    needs: [preflight, verify]
    runs-on: ubuntu-latest
    environment: maven-central-production
    concurrency:
      group: release-${{ needs.preflight.outputs.version }}
      cancel-in-progress: false
    permissions:
      contents: read
    steps:
      - name: Publish approved release
        run: |
          echo "Run the project's signing and Central Publisher Portal upload steps here"
```

This condensed example does not contain actual upload commands. In a real workflow, the publish step must retrieve the verified artifact, sign it according to procedure, create the bundle, upload to Central Publisher Portal, store the deployment ID, and wait for validation. Tokens and signing secrets are granted only to this job/environment.

Do not rebuild from branch HEAD in the publish job. Publish the exact artifact produced from the verified target SHA that passed verify. If the pipeline must rebuild, re-bind the commit, toolchain, dependencies, and checksums, then run full checks before uploading.

## 6. Equivalents on other CI platforms

Variable names differ between GitHub Actions, GitLab CI, Jenkins, or internal platforms. However, the data to collect remains similar:

| Concept | GitHub Actions | GitLab CI (example) |
| --- | --- | --- |
| Trigger source | github.event_name | CI_PIPELINE_SOURCE |
| Tag ref | github.ref_type, github.ref_name | CI_COMMIT_TAG |
| Built commit | github.sha or verified input | CI_COMMIT_SHA or verified selected SHA |
| Actor | github.actor, github.triggering_actor | GITLAB_USER_LOGIN and pipeline/job audit |
| Manual trigger | workflow_dispatch | Web/manual pipeline or manual job |
| Release protection | Tag ruleset, protected environment | Protected tags, protected environment, and deployment approvals |

This is a conceptual mapping, not a substitute for environment variable documentation for each platform version. For GitLab, distinguish pipelines created from push, web, api, trigger, or schedule; CI_COMMIT_TAG is set when the pipeline runs for a tag. For a manual job in an existing pipeline, the person clicking the job may differ from the pipeline creator, so store both the pipeline actor and deployment/job approval audit if provided by the platform.

In Jenkins or internal CI, obtain the actor from the authentication system and controller audit log; do not fabricate an actor variable from user-entered parameters.

## 7. Verification policy for each trigger source

### 7.1. Tag-triggered release

Before building:

- [ ] Event is a tag push, ref matches protected release pattern.
- [ ] User/bot pushing the tag belongs to an authorized group.
- [ ] Tag is an annotated tag; signature is valid if policy requires.
- [ ] Signer fingerprint is in the allowlist.
- [ ] Tag was not moved or reused.
- [ ] Tag points to a specific commit belonging to a protected branch.
- [ ] Version derived from the tag matches project metadata.
- [ ] Version is not a SNAPSHOT.
- [ ] No already-published deployment exists for the same GAV that needs handling first.

### 7.2. Manual release request

Before building:

- [ ] Workflow runs from a protected default/release branch.
- [ ] Requester has permission to request a release.
- [ ] Version has a valid format and has not yet been published.
- [ ] Target SHA exists and belongs to a protected branch.
- [ ] Change ticket or release reason is recorded.
- [ ] Inputs do not allow bypassing tests, signing, or Portal validation.
- [ ] Build/test runs from an immutable target SHA.
- [ ] Protected environment has appropriate reviewers.
- [ ] Approval record is stored and traceable.

### 7.3. Separating requester and approver

For libraries affecting many consumers or high-risk releases, apply separation of duties:

1. Requester proposes version and commit.
2. CI verifies ref, commit, version, and quality gates.
3. Release reviewer inspects artifact inventory, test results, and provenance.
4. Approver approves the protected environment.
5. Publish job signs and uploads with least privilege.
6. CI verifies Portal status and records the deployment ID.

Do not allow an input approved=true to replace the approval record generated by the CI platform. Approval must be authenticated by the environment/deployment protection mechanism.

## 8. Preventing reruns, replays, and duplicate releases

Workflows can be rerun due to timeouts, operator clicks, or canceled jobs. A rerun does not mean a new release is allowed to create a new deployment.

Before uploading:

1. Construct a release identity from GAV, target commit SHA, and workflow run.
2. Check Central Publisher Portal to see if the version already has a deployment or is already PUBLISHED.
3. If a deployment exists, query its status using the deployment ID.
4. If PENDING/VALIDATING/PUBLISHING, continue monitoring the existing deployment.
5. If VALIDATED, verify the exact GAV and publish the existing deployment only after approval.
6. If PUBLISHED, stop uploading and run post-publish verification.
7. If FAILED, save errors and create a new candidate following the approved process.
8. Only perform a new upload after proving the previous attempt created no deployment or after a clear handling decision has been made.

A concurrency group by version helps prevent two workflows from publishing the same GAV simultaneously. However, concurrency does not replace Portal checks because two runs may originate from different systems or workflows.

Do not modify contents and re-upload the same release version that is already PUBLISHED. Maven Central releases are immutable; create a new version if artifacts need fixes.

## 9. Release provenance and audit record

After preflight, build, and publish, store a minimal release record:

| Field | Contents |
| --- | --- |
| Trigger type | push_tag or manual_dispatch |
| Trigger actor | User/bot initiating the event |
| Tag | Tag name and tag object SHA if applicable |
| Tag signer | Tag signing fingerprint, if using signed tags |
| Manual requester | Actor and change ticket, if manual |
| Approver | Identity of person approving the protected environment |
| Target commit | Commit SHA built |
| Workflow identity | Repository, workflow path, workflow ref/SHA |
| CI run | Run ID, attempt, URL, and timestamp |
| Toolchain | JDK, Maven/Gradle, plugin versions |
| GAV | GroupId, artifactId, version |
| Artifact checksums | SHA-256 of POM/JAR/Sources/Javadoc/bundle |
| Signing identity | Artifact signing key fingerprint |
| Publishing identity | Account/secret reference, do not store raw token |
| Portal deployment | Deployment ID, validation status, and publish status |

The release record should be stored in an audit/artifact storage system with appropriate access permissions. Do not store private keys, passphrases, publishing tokens, or bearer tokens in provenance.

## 10. Release flow diagrams

### 10.1. Tag-triggered

```mermaid
flowchart TD
    A["Release maintainer creates tag vX.Y.Z"] --> B["Protected tag rule"]
    B --> C["Push event / actor identity"]
    C --> D["Verify tag, signer, commit, version"]
    D --> E{"Preflight pass?"}
    E -- "No" --> F["Stop and write audit"]
    E -- "Yes" --> G["Build + test from commit SHA"]
    G --> H["Protected release approval"]
    H --> I["Sign + upload"]
    I --> J["Portal validation"]
    J --> K["Publish and post-verification"]
```

### 10.2. Manual dispatch

```mermaid
flowchart TD
    A["Maintainer submits version + target SHA + ticket"] --> B["Workflow from protected branch"]
    B --> C["Authenticate requester and inputs"]
    C --> D["Verify commit ancestry + project version"]
    D --> E{"Preflight pass?"}
    E -- "No" --> F["Stop and write audit"]
    E -- "Yes" --> G["Build + test from target SHA"]
    G --> H["Reviewer approves protected environment"]
    H --> I["Sign + upload"]
    I --> J["Portal validation"]
    J --> K["Publish and post-verification"]
```

Both flows converge on the same release pipeline after verifying the actor, ref, commit, and version. The same set of quality gates, signing policy, and Portal validation must apply to both.

## 11. Common errors

| Symptom | Possible cause | Mitigation |
| --- | --- | --- |
| Tag matches pattern but pipeline rejects | Tag is lightweight or signature is invalid | Create an annotated/signed tag per policy and verify signer |
| Tagger name matches but actor is unauthorized | Tagger metadata is not the authenticated push identity | Use push event/audit log and tag protection |
| Tag points to commit outside main | Tag was created from an unreviewed branch | Reject preflight, create tag on a merged commit |
| Tag version differs from POM/Gradle | Release metadata out of sync | Fix version config, create new candidate/tag per policy |
| Manual dispatch runs from feature branch | Workflow ref is not protected | Allow dispatch only from default/release branch |
| Manual target SHA does not exist | Incorrect SHA or not fetched | Check repository/ref and re-verify SHA |
| Manual target SHA not on main | Request selected an unreviewed commit | Reject request and use a merged commit |
| Requester self-approves release | Lack of separation of duties | Enable required reviewers and independent approver policy |
| Rerun creates a second deployment | Pipeline does not reconcile Portal state | Look up deployment by GAV/name/run before uploading |
| Actor log missing rerun initiator | Only recorded initial actor | Record actor, triggering actor, run ID, and run attempt |
| Pull request can read signing secret | Secret granted in untrusted workflow | Grant secrets only in protected release environment |

## 12. Checklist before allowing publish job

- [ ] Trigger source is a protected tag or controlled manual dispatch.
- [ ] Initiating actor and event type have been recorded.
- [ ] For tags: ref, tag object, signer, and commit have been verified per policy.
- [ ] For manual: requester, version, target SHA, and ticket have been verified.
- [ ] Workflow runs from a protected branch/ref.
- [ ] Target commit belongs to a protected branch and passed review.
- [ ] Project version matches requested version.
- [ ] Version is not SNAPSHOT.
- [ ] Build/test ran from a fixed commit SHA.
- [ ] Candidate artifacts and checksums are stored prior to publish.
- [ ] Protected environment was approved by an authorized approver.
- [ ] Signing secret and Portal token are granted only to the publish job.
- [ ] Workflow checked Portal to prevent duplicate deployments.
- [ ] Provenance records actor, approver, commit, workflow, GAV, and fingerprint.

## 13. Practice exercises and self-assessment questions

### Exercise 1 — verifying a tag release

A repository receives a push for tag v1.4.0. Identify the fields to read from the event, how to distinguish the tagger from the pusher, how to verify an annotated/signed tag, how to verify the commit belongs to main, and how to match the version against the POM.

### Exercise 2 — controlling manual dispatch

Design workflow inputs consisting of version, target SHA, and change ticket. State the rejection conditions when the workflow runs from a feature branch, the SHA does not belong to main, the version is SNAPSHOT, or project metadata mismatches.

### Exercise 3 — separation of permissions

A maintainer submits a manual release request, CI builds successfully, a release manager approves the environment, and a service account uploads the bundle. Draft a release record for each identity and explain why the signing fingerprint does not replace the approver identity.

### Exercise 4 — handling reruns

A publish job times out after sending the bundle but before receiving the deployment ID. On rerun, the workflow must find the existing deployment and decide whether to continue polling, publish, or retry. Design the handling branches to avoid creating duplicate deployments.

### Self-assessment questions

1. How does the trigger actor differ from the tagger and tag pusher?
2. Why is a tag name matching a pattern not enough to permit a release?
3. What does a signed annotated tag prove, and what does it not prove?
4. Which inputs must manual dispatch validate before building?
5. Why must a manual workflow run from a protected ref?
6. What additional control does protected environment approval provide?
7. Why should a build/test job not receive the publishing token?
8. How do github.actor and github.triggering_actor differ during a rerun?
9. How do you link tag/commit, GAV, checksums, signer fingerprint, and deployment ID?
10. Why does a concurrency group not replace checking Portal status?

A trustworthy release pipeline must prove who requested the release, which code was selected, who approved it, and which artifacts were signed and uploaded. When both tag and manual requests go through the same preflight, quality gates, and approval policy, an organization can automate releases while preserving control and traceability.
