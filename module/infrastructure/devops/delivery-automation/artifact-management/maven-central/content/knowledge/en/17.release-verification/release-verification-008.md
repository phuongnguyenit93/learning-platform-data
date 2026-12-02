# Linking Versions to Commits, Tags, and Release Notes

When a JVM library is released to Maven Central, users see GAV coordinates such as `org.acme.libs:vector-core:1.2.0`. They need to know which source code produced that version, which commit was approved, which tag marks the source release, and which changes were announced in release notes. If these links are unclear, maintainers struggle to investigate bugs and users struggle to verify whether the binary they run matches the published source.

In the **Release Verification** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson guides linking GAV/version to the Git commit, release tag, and release notes. The workflow covers creating verifiable tags, protecting tags, running CI from the exact commit, recording build provenance inputs, authoring release notes, and cross-checking published artifacts against build outputs. The goal is for every release to have an unambiguous reference chain from Maven coordinates back to source and build results.

## 1. Required link chain for a release

~~~text
Maven coordinates (GAV)
        |
        v
Release version 1.2.0
        |
        v
Git tag v1.2.0
        |
        v
Git commit SHA
        |
        v
CI workflow + build inputs
        |
        v
Published JAR / POM / sources / Javadoc
        |
        +----> SHA-256 digest + PGP signature
        |
        +----> Release notes + changelog
        |
        +----> Build provenance / attestation (if available)
~~~

| Component | Question answered |
| --- | --- |
| GAV | Which exact artifact and version is the user requesting? |
| Git tag | What name did the team use to mark the source release? |
| Commit SHA | Which exact source state does the tag point to? |
| CI run | Which workflow built that source, using which toolchain and parameters? |
| Artifact digest | Do built or downloaded files match the recorded digest byte-for-byte? |
| PGP signature | Do the files match the publisher's trusted signing key? |
| Release notes | What changed in this release and what must users note? |
| Provenance/attestation | Is there signed evidence of the repository, commit, and workflow that built the artifact? |

No single field replaces this entire chain. For instance, `scm.tag` in the POM is a useful reference, yet does not prove the JAR was built from the commit that tag points to. A PGP signature verifies the artifact against a signing key, yet by itself does not reveal the source commit. Release notes describe changes, yet are not cryptographic proof of the source that produced the binary.

## 2. Convention for mapping GAV to Git tags

Before creating a tag, the team must agree on a tag naming convention. Examples:

| Project type | GAV | Tag |
| --- | --- | --- |
| Repository releasing a single shared version | `com.acme.libs:vector-core:1.2.0` | `v1.2.0` |
| Multi-module with independent per-module versions | `com.acme.libs:vector-core:1.2.0` | `vector-core-1.2.0` |
| Adapter module with separate version | `com.acme.libs:vector-adapter:2.0.0` | `vector-adapter-2.0.0` |

Tag names are not dictated by Maven. What matters is a convention that is consistent, unique in the repository, and traceable back from the version. If a repository has multiple artifacts sharing the same version and released from the same commit, a shared tag like `v1.2.0` may fit. If modules have independent release cycles, tags should specify both module and version.

Do not add a `v` prefix to GAV. Tag `v1.2.0` can correspond to Maven version `1.2.0`; these are two strings belonging to two different systems. The POM must record the exact Maven version, while `scm.tag` records the exact Git tag name.

Maintain a release mapping containing `groupId`, `artifactId`, Maven version, Git tag, full commit SHA, CI run URL, and release notes URL. Do not truncate the SHA to an overly short string when storing audit records.

## 3. Inspecting source before tagging

The tag must point to the commit containing source reviewed and approved for release. Before creating a tag:

~~~bash
git status --short
git fetch origin --prune
git fetch origin --tags
git switch main
git pull --ff-only origin main
git log -1 --oneline --decorate
git rev-parse HEAD
~~~

The commands above assume the release branch is `main`; replace with your organization's release branch. Check:

- Working tree is clean; no uncommitted changes or temporary build files accidentally placed in source.
- Release commit was merged through the review process.
- Mandatory CI checks on the commit all passed.
- Dependency lockfiles, build scripts, version, and changelog are updated.
- POM or Gradle publication uses the exact intended GAV.
- Release notes accurately reflect the scope of changes between the current tag and previous tag.
- The publisher is in the right repository and right remote.

Do not create a tag from a branch name without confirming the specific commit. A branch can advance with new commits after your check; a release must bind to a fixed SHA.

You can inspect commits between two release milestones:

~~~bash
git log --oneline --decorate v1.1.0..HEAD
git diff --stat v1.1.0..HEAD
~~~

Replace `v1.1.0` with the most recent release tag. `git log` helps review change contents; it does not automatically confirm those changes are fully described in the release notes.

## 4. Creating an annotated tag or signed tag

Git has two common tag types:

- **Lightweight tag:** merely a ref pointing to a Git object, usually a commit.
- **Annotated tag:** creates a tag object containing tagger, timestamp, and message. This is the appropriate type for release milestones.
- **Signed annotated tag:** an annotated tag with an added cryptographic signature. Verifiers must know and trust the signer's public key/fingerprint.

Creating an annotated tag:

~~~bash
git tag -a v1.2.0 -m "Release v1.2.0"
~~~

Creating a signed tag when the project has configured a signing key:

~~~bash
git tag -s v1.2.0 -m "Release v1.2.0"
~~~

If wanting to specify a key ID, Git supports `-u <key-id>` depending on the configured signing backend. Never recreate a tag with `-f` just to edit a message after the tag has been pushed; treat published release tags as protected milestones.

Inspect the tag and the commit it points to:

~~~bash
git show --no-patch --format=fuller v1.2.0
git rev-parse "v1.2.0^{commit}"
git cat-file -t v1.2.0
~~~

For an annotated tag, `git cat-file -t v1.2.0` usually returns `tag`; the expression `v1.2.0^{commit}` resolves to the commit referenced by the tag. Record the full commit SHA.

If the tag is signed:

~~~bash
git verify-tag v1.2.0
~~~

Signature verification is only meaningful when the signing key's fingerprint is compared against a trusted source per team policy. A `Good signature` message does not verify signer identity if that key has not been confirmed.

**A Git signed tag and an artifact's PGP signature are two separate signatures.** The tag signature verifies the Git tag object; the artifact signature verifies the bytes of the JAR/POM. Never treat verifying one signature type as having verified the other.

Reference: [Git — git-tag](https://git-scm.com/docs/git-tag).

## 5. Pushing the tag and protecting the release milestone

After checking the local tag:

~~~bash
git push origin v1.2.0
~~~

Then confirm the remote has the tag on the same commit:

~~~bash
git ls-remote --tags origin "v1.2.0"
git fetch origin --tags
git rev-parse "v1.2.0^{commit}"
~~~

`git ls-remote` displays the object ID of the tag ref and may include a `^{}` line for the peeled commit when the remote publishes an annotated tag. Compare the recorded commit SHA against the SHA after fetching.

Git tags are not inherently immutable. Users with sufficient permissions can still delete or force-update a tag if the server lacks protection. For GitHub repositories, you can create a ruleset targeting release tag patterns, restricting who can create/update/delete tags and blocking force updates per organizational policy. If the repository supports immutable releases, enable that feature for published releases and follow the draft, attach assets, and publish workflow.

Recommended controls:

- Only release automation or the maintainer group can create release tags.
- Block deletion and force updates on released tags.
- Protect tag patterns such as `v*` or module-specific tag patterns.
- Require reviews and CI status before tagging.
- Store both the commit SHA and tag object ID in the release record.
- If a tag is wrong after pushing, stop the pipeline, record the incident, and handle per release procedure; never silently move the tag.

GitHub documents managing rulesets and tag protection at [Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository). Specific permissions and options depend on repository type and organizational policy.

## 6. CI must build from the tag, not from a moving branch

A release pipeline must check out source from the requested tag and confirm the tag points to the event's commit. Do not build from `main` and then label it with an old tag's version; `main` may have advanced with newer commits.

Abbreviated GitHub Actions example:

~~~yaml
name: Release JVM library

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  verify-source:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout release source
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Verify tag points to event commit
        shell: bash
        run: |
          set -euo pipefail
          TAG="$GITHUB_REF_NAME"
          test "$GITHUB_REF_TYPE" = "tag"
          TAG_COMMIT="$(git rev-parse "$TAG^{commit}")"
          test "$TAG_COMMIT" = "$GITHUB_SHA"
          git status --short
          git show --no-patch --format=fuller "$TAG"

      - name: Build and verify
        run: ./mvnw -B -ntp clean verify
~~~

This example illustrates source verification; in real pipelines, pin GitHub Actions to organization-approved SHAs, configure explicit Java/toolchains, and add a signed-tag verification step if required by the project. `fetch-depth: 0` ensures checkout fetches history and tags needed for checks; if using another checkout strategy, ensure both the tag object and commit are fetched.

Release conditions:

1. Event is a tag push matching the release pattern.
2. `GITHUB_REF_NAME` is the expected tag.
3. `GITHUB_REF_TYPE` is `tag`.
4. Commit resolved from the tag equals `GITHUB_SHA`.
5. Tag signature is valid if the project requires signed tags.
6. Build uses pinned wrappers/toolchains.
7. Build does not pull source from another branch or use uncommitted files.
8. Deployment is created only after tests and preflight checks pass.

With Maven, use the Maven Wrapper (`./mvnw`) and record Java/Maven versions. With Gradle, use the Gradle Wrapper (`./gradlew`) and record JDK/Gradle versions. Wrappers lock build tool versions, though distribution URLs/checksums and used plugins/dependencies must still be checked.

## 7. Binding the tag into POM SCM metadata

The POM should point to the source code repository and corresponding release tag. Example:

~~~xml
<scm>
    <connection>scm:git:https://github.com/acme/vector-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/vector-core.git</developerConnection>
    <url>https://github.com/acme/vector-core</url>
    <tag>v1.2.0</tag>
</scm>
~~~

If the actual Git tag is `vector-core-1.2.0`, the `<tag>` element must record that exact name. Do not use `HEAD`, `main`, or the nearest tag if the POM describes a fixed release. The tag value is the Git tag name, not the Maven version if the two strings differ.

You can add a release notes URL in project docs or the GitHub Release page. The POM has no dedicated standard mandatory field for representing release notes across all Maven tools; do not invent non-standard XML elements in the POM. Use the project page, SCM, changelog, or release page to link release notes.

After generating the POM, inspect the generated POM and the POM downloaded from Maven Central to ensure `scm.tag` was not omitted or replaced with a default value. With Gradle `maven-publish`, configure `pom.scm.tag` in the publication; with Maven, configure `scm.tag` via a release profile or update the release POM per project policy.

## 8. Writing traceable release notes

Release notes are documentation for users and maintainers. They should clearly state what this version changed compared to the previous version and what actions users must take.

Recommended contents:

- **Version and release date:** match Maven version and tag.
- **Summary:** a few sentences describing release goals.
- **New features:** new APIs, behaviors, or capabilities.
- **Breaking changes:** removed/changed APIs, behavior changes, migration requirements.
- **Fixes:** user-impacting bugs and conditions under which they occurred.
- **Dependencies/toolchain:** major dependency updates, minimum JDK, plugin, or build environment changes.
- **Warnings:** known issues, deprecations, security advisories if any.
- **Traceability links:** tag, commit, changelog, related issues/PRs, and Maven coordinates.
- **How to upgrade:** dependency declaration and migration guide when needed.

Template:

~~~markdown
# Vector Core 1.2.0

Release date: 2026-11-30
Maven coordinates: com.acme.libs:vector-core:1.2.0
Git tag: v1.2.0
Source commit: FULL_COMMIT_SHA

## Highlights
- Added bulk vector normalization API.
- Reduced allocation in matrix multiplication.

## Breaking changes
- Removed deprecated LegacyVector constructor.
- See migration notes before upgrading from 1.x.

## Fixes
- Fixed boundary handling for empty input.
- Corrected overflow behavior in integer conversion.

## Dependencies and runtime
- Minimum JDK: 17.
- Updated the numerical backend dependency.

## Verification
- Build workflow: link to CI run.
- Published artifacts: Maven Central coordinates.
- Checksums/signatures: link to release verification record.

## Changes
- Compare: link to previous tag...v1.2.0
~~~

The information above is an example only. Never write "security fixes" if the release has no confirmed security patches; never state a minimum JDK or dependency update without verifying build metadata.

GitHub can automatically generate release notes from merged pull requests, contributors, and changelogs between two tags. Review generated contents to ensure only changes actually belonging to the release are included; PR titles or labels do not always fully describe user impact. See [GitHub — Automatically generated release notes](https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes).

## 9. Creating a GitHub Release from an existing tag

Once the tag is pushed and verified, create a release bound to that exact tag. With GitHub CLI:

~~~bash
gh release create v1.2.0 \
  --verify-tag \
  --title "Vector Core 1.2.0" \
  --generate-notes
~~~

`--verify-tag` requires the tag to already exist on the remote; the command will not create a tag from the default branch if the tag is missing. After generating notes, read and edit the contents to add breaking changes, migration notes, dependencies/toolchains, and necessary commit/CI links.

If release notes are maintained in a file:

~~~bash
gh release create v1.2.0 \
  --verify-tag \
  --title "Vector Core 1.2.0" \
  --notes-file RELEASE_NOTES.md
~~~

Depending on the GitHub CLI version, the option name may be `--notes-file`/`-F`; check `gh release create --help` in the actual environment. Never attach a JAR different from the JAR released to Central. If the GitHub Release includes binary assets, record digests and verify their contents match the published artifacts.

A GitHub Release is a page publishing notes and assets attached to a tag. It does not by itself prove Maven Central received the same binary. Link the release page to the GAV, deployment ID, and digest of the Central artifact.

## 10. Recording commit and build inputs in the release record

In addition to user-facing release notes, the team should store a machine-readable release record. Example:

~~~json
{
  "groupId": "com.acme.libs",
  "artifactId": "vector-core",
  "version": "1.2.0",
  "gitTag": "v1.2.0",
  "gitCommit": "FULL_COMMIT_SHA",
  "tagObject": "FULL_TAG_OBJECT_SHA",
  "repository": "https://github.com/acme/vector-core",
  "workflow": ".github/workflows/release.yml",
  "workflowRun": "https://github.com/acme/vector-core/actions/runs/123456789",
  "javaVersion": "17",
  "buildTool": "Maven Wrapper",
  "buildToolVersion": "PINNED_VERSION",
  "artifacts": [
    {
      "file": "vector-core-1.2.0.jar",
      "sha256": "FULL_SHA256_DIGEST"
    },
    {
      "file": "vector-core-1.2.0.pom",
      "sha256": "FULL_SHA256_DIGEST"
    }
  ],
  "releaseNotes": "https://github.com/acme/vector-core/releases/tag/v1.2.0"
}
~~~

This is an illustrative schema, not a standard format mandated by Maven Central. Organizations can store JSON in a release system, immutable CI artifacts, or a release evidence store. Never put tokens, private keys, passphrases, or credentials into the record.

The release record should distinguish:

- `gitCommit`: the source commit the build had to use.
- `tagObject`: object ID of the annotated/signed tag; distinct from the commit SHA the tag points to.
- `workflowRun`: the CI run that produced the artifacts.
- `sha256`: digest of each released file.
- `releaseNotes`: page describing changes.

Storing only a tag name without a commit SHA makes later verification unable to detect if a tag was moved. Storing only a commit SHA without artifact digests provides no proof that downloaded binaries match built binaries.

## 11. Verifying artifacts after publishing

After the Central Publisher Portal reports `PUBLISHED`, download the POM and artifacts from Maven Central for the exact GAV. Example:

~~~text
https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom
https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.jar
~~~

`curl` can be used to download:

~~~bash
curl -fL -o published.pom \
  "https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom"

curl -fL -o published.jar \
  "https://repo.maven.apache.org/maven2/com/acme/libs/vector-core/1.2.0/vector-core-1.2.0.jar"
~~~

Compute SHA-256 of the CI-built artifact and the newly downloaded artifact:

~~~bash
sha256sum build/libs/vector-core-1.2.0.jar
sha256sum published.jar
~~~

Both digests must be equal if the published file is indeed the recorded build file. If they differ:

1. Confirm you downloaded the right `groupId`/`artifactId`/`version` and right classifier.
2. Check whether the artifact inside the bundle was modified after computing the digest.
3. Check whether CI rebuilt a second time, used a different output, or uploaded the wrong file.
4. Compare the deployment record, build logs, artifact storage, and SHA-256.
5. Halt declaring the release verified until the discrepancy is explained.

Maven Central may require synchronization/cache time after the Portal reports `PUBLISHED`. If URLs are not immediately available, wait according to sync status and retry later; do not create a duplicate deployment just because mirrors do not return the file immediately.

In addition to SHA-256, verify PGP signatures with a trusted public key/fingerprint:

~~~bash
gpg --verify published.jar.asc published.jar
gpg --verify published.pom.asc published.pom
~~~

If the signature is invalid or the fingerprint does not match the confirmed publisher, stop using the artifact and handle as a release incident. A hash proves file content matches the compared digest; a PGP signature provides evidence the file was signed by the corresponding key. Neither by itself proves the source commit without a provenance link.

## 12. Verifying build provenance with attestation

A build provenance attestation is signed evidence linking an artifact digest to source information and the process that built the artifact. When using GitHub Actions, GitHub Artifact Attestations can record the repository, organization, workflow, environment, commit SHA, and event that triggered the build.

Example workflow generating an attestation for a JAR:

~~~yaml
name: Release and attest JVM artifact

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  release:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - name: Checkout release source
        uses: actions/checkout@v4

      - name: Build
        run: ./mvnw -B -ntp clean verify

      - name: Generate build provenance
        uses: actions/attest@v4
        with:
          subject-path: target/vector-core-1.2.0.jar
~~~

This example must be integrated into a real release workflow; pin actions by approved SHA and grant `id-token`/`attestations` permissions only to the job creating provenance. The attestation must be generated for the exact final artifact released. If rebuilding or modifying the JAR after attestation, the digest will no longer match.

Verifiers can use GitHub CLI:

~~~bash
gh attestation verify target/vector-core-1.2.0.jar \
  --repo acme/vector-core
~~~

After verifying, inspect predicate details: whether repository, signer workflow, commit SHA, event, and subject digest match the release record. Do not merely look at exit code 0 while ignoring expected workflow identity policies.

Artifact attestation provides a signed link between an artifact and its build context; it **does not guarantee the artifact is secure, vulnerability-free, or thoroughly reviewed**. Teams still must evaluate source, dependencies, tests, and release policies. GitHub features, repository permissions, and plan requirements may change; see [GitHub — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations) and [Establishing provenance for builds](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations).

## 13. Handling mismatches between tags, notes, and artifacts

| Symptom | Possible cause | Solution |
| --- | --- | --- |
| POM states `scm.tag=v1.2.0` yet remote lacks the tag | Forgot to push tag or wrong tag name | Check remote, recreate accurate release record after confirming source |
| Tag points to a commit different from CI SHA | Workflow built from branch or checked out wrong ref | Halt release, check event/ref, and rebuild from verified tag |
| Tag was force-updated after release | Ruleset lacked protection or write permissions too broad | Record incident, inspect old tag object/commit, and lock tag permissions |
| Release notes list PRs not in the release | Wrong previous tag selected or notes generator error | Compare commit range and fix notes before publishing |
| Release notes state a different version from GAV | Release title/template entered incorrectly | Cross-check POM version, artifact path, tag, and release page |
| JAR downloaded from Central has different SHA-256 from CI | Wrong artifact uploaded, non-reproducible build, or file modified | Halt release confirmation, trace deployment and bundle files |
| Git tag signature valid yet JAR signature fails | Tag and artifact use separate signatures | Verify each signature type and fingerprint independently |
| Attestation points to a commit different from tag | Build workflow received wrong ref or attestation bound to wrong file | Reject provenance; inspect workflow, subject digest, and commit |
| Tag is right yet POM `scm.tag` is `HEAD` | POM metadata not updated for release | Fix configuration and release a new version per Central policy |

Once a component is `PUBLISHED`, Maven Central does not allow editing or deleting that version's contents. When discovering a broken POM or binary, create a fixed new version, publish release notes explaining the issue, and guide users to upgrade. Never move a tag to make source appear to match an already-released binary.

## 14. Verifiable release workflow

~~~mermaid
flowchart TD
    A["Review and merge source"] --> B["Finalize GAV and release notes"]
    B --> C["Create annotated/signed tag"]
    C --> D["Push tag and protect tag"]
    D --> E["CI checks out tag"]
    E --> F["Compare tag commit with event SHA"]
    F --> G["Build, test, and create artifacts"]
    G --> H["Record SHA-256 and build record"]
    H --> I["Sign artifacts and create provenance"]
    I --> J["Publish via Central Portal"]
    J --> K["Confirm deployment PUBLISHED"]
    K --> L["Download artifacts and compare digests"]
    L --> M["Verify signatures, POM, tag, and release notes"]
    M --> N["Publish release record"]
~~~

A release is only marked **verified** when the following links all have evidence:

- GAV in the POM matches the approved path and version.
- Remote tag exists, follows convention, and points to the release commit.
- CI built from that exact commit.
- Release notes match the commit range between the two tags.
- Digest of the artifact downloaded from Central matches the saved build file digest.
- PGP signature is valid under a trusted fingerprint.
- Provenance/attestation (if required by the organization) points to the right repository, workflow, commit, and artifact digest.
- Release record stores necessary IDs/links so others can repeat verification.

## 15. Pre-release and post-release checklist

**Before creating a tag**

- [ ] GAV and Maven version are finalized.
- [ ] Release branch/commit passed review and CI checks.
- [ ] Working tree is clean.
- [ ] Tag convention is clear and does not collide with old tags.
- [ ] Release notes have been reviewed against the previous tag.
- [ ] POM/Gradle publication has the intended SCM tag.

**When tagging and building**

- [ ] Use an annotated tag; signed tag if required by policy.
- [ ] Verify tag signature and fingerprint.
- [ ] Push tag and confirm remote tag points to the exact commit SHA.
- [ ] Protect tag from force updates/deletion.
- [ ] CI builds from tag and compares tag commit against event SHA.
- [ ] Record toolchain, workflow run, commit SHA, and artifact digests.

**After publishing**

- [ ] Portal reports deployment `PUBLISHED`.
- [ ] Downloaded POM has accurate GAV and `scm.tag`.
- [ ] Downloaded artifact has SHA-256 matching the build file.
- [ ] PGP signature verified with trusted fingerprint.
- [ ] Release notes are bound to the right tag and version.
- [ ] Attestation (if present) confirms the right workflow, commit, and subject digest.
- [ ] Release record is archived and accessible for audit/support.

## 16. Practical exercise and self-check questions

**Exercise.** A team prepares to release `com.acme.libs:vector-core:1.2.0`. The intended tag is `v1.2.0`. Construct release evidence:

1. Inspect working tree and release commit.
2. Create an annotated tag or signed tag `v1.2.0` from the reviewed commit.
3. Obtain the commit SHA the tag points to; verify signature if present.
4. Push tag, fetch back from remote, and compare commit SHA.
5. Configure CI to run on tag push; verify tag commit against event SHA.
6. Update POM `scm.tag` and generate release notes from the previous tag.
7. Build artifacts, record SHA-256, workflow run URL, and toolchain.
8. Publish via Central Publisher Portal; after `PUBLISHED`, re-download JAR/POM and compare digests.
9. Verify PGP signatures and attestation (if enabled).
10. Create a release record recording GAV, tag, commit, digest, and release notes URL.

**Question 1.** Why does tag `v1.2.0` not necessarily have to be identical to Maven version `1.2.0`?

**Answer:** A Git tag is a source label defined by repository convention; the Maven version is part of GAV. The two values must be linked consistently in the release record and POM, but are not forced to be identical strings.

**Question 2.** How does an annotated tag differ from a lightweight tag?

**Answer:** An annotated tag is a Git tag object containing tagger, timestamp, and message, and can be signed. A lightweight tag is merely a ref pointing to an object. Annotated/signed tags are better suited for marking releases.

**Question 3.** Does `git verify-tag v1.2.0` succeeding prove the JAR on Central was built from that tag?

**Answer:** No. It verifies the tag signature. You must verify that CI built from the commit the tag points to, and cross-check artifact digests and provenance if available.

**Question 4.** Why must CI compare the tag commit against `GITHUB_SHA`?

**Answer:** To detect if the workflow checked out the wrong branch or a commit other than the tag. If the two SHAs differ, do not continue publishing under that version.

**Question 5.** Can GitHub auto-generated release notes be published immediately without review?

**Answer:** They should not be. Auto-generated notes help summarize PRs and contributors but may omit breaking changes, migrations, or impact descriptions. Review against the commit range and actual change contents.

**Question 6.** Does a matching SHA-256 replace PGP signatures and provenance?

**Answer:** No. SHA-256 checks integrity against a known digest; PGP verifies the file matches a signing key; provenance links the artifact to source/workflow. Each type of evidence answers a different question.

**Question 7.** If a `PUBLISHED` JAR is found to have a bug, can you force-update the tag and re-upload the same GAV?

**Answer:** No. Maven Central enforces an immutability policy on published components. Create a new version with the fix, update release notes, and guide users to upgrade.

---

## Official references

- [Git — git-tag](https://git-scm.com/docs/git-tag)
- [Git — Signature format and signed tags](https://git-scm.com/docs/signature-format)
- [GitHub — Creating rulesets for a repository](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)
- [GitHub — Automatically generated release notes](https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes)
- [GitHub CLI — gh release create](https://cli.github.com/manual/gh_release_create)
- [GitHub — Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
- [GitHub — Establishing provenance for builds](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/)

Command names, GitHub UI, and attestation features depend on tool versions, repository types, and organizational policies. Check documentation matching the environment in use. GAV, tag, SHA, and URL values in examples are illustrative only and do not represent a verified release.

**Guiding principle:** Every version should point to one tag, every tag should point to one commit, every artifact should have a digest and signature, and release notes should accurately describe the commit range. When CI builds from the exact tagged commit and artifacts downloaded from Central match saved digests, the team has clear evidence explaining where the release came from and what changes it contains.
