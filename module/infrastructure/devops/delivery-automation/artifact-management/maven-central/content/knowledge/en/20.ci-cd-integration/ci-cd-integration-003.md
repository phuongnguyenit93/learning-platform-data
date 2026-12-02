# Verify alignment between tag, version, and source commit

A Maven Central release must trace the published artifact back to the exact reviewed source revision. The three pieces of information that must match are the **Git tag**, the **project/artifact version**, and the **commit actually built by the pipeline**. If tag `v1.4.0` points to commit A while the pipeline builds branch `main` at commit B, the artifact may carry version 1.4.0 while its contents do not come from the source revision labeled for release.

A release gate should verify the chain of links before building and publishing:

~~~text
release tag
    |
    v
tag object resolves to commit SHA
    |
    v
CI checks out exactly that commit
    |
    v
Maven/Gradle project version matches tag version
    |
    v
published GAV and release metadata record the same version + commit
~~~

This lesson belongs to the **CI/CD Integration** chapter in the workflow of distributing JVM libraries to Maven Central. It guides how to create and protect release tags, verify that a tag points to the right commit, reconcile Maven/Gradle versions, handle multi-module builds, and store metadata so users can trace artifacts back to source code.

After this lesson, you can:

- Explain the roles of the tag, commit SHA, project version, and GAV in a release.
- Distinguish annotated tags, lightweight tags, and signed tags.
- Verify that a tag exists, points to the exact checked-out commit, and belongs to an allowed release branch.
- Normalize tag conventions like `v1.4.0` into artifact version `1.4.0`.
- Check the effective version in Maven and Gradle before packaging.
- Configure GitHub Actions or equivalent CI to build only from a verified tag.
- Record the tag, commit, version, and GAV in the release record.

## 1. Four identifiers that must be linked

The following pieces of information answer different questions:

| Information | Question answered | Example |
| --- | --- | --- |
| Git tag | What is the release named? | `v1.4.0` |
| Commit SHA | Which exact source code is built? | `a4f8c9...` (full 40 characters) |
| Project version | Which version is the build tool producing? | `1.4.0` |
| GAV | Which artifact will consumers resolve? | `com.acme.codec:codec-core:1.4.0` |

A Git tag is a named ref in a repository. A tag can point directly to a commit or to a tag object (annotated tag) which then points to a commit. The commit SHA identifies the source tree contents and history at that point in time.

The project version is used by Maven or Gradle to set the artifact version. When published to Maven Central, that version becomes the third part of the GAV. Tag names often have a `v` prefix for readability; this prefix does not necessarily appear in the Maven version.

Convention example:

~~~text
Git tag:        v1.4.0
Tag commit:     a4f8c9d...
Maven version:  1.4.0
Gradle version: 1.4.0
GAV:            com.acme.codec:codec-core:1.4.0
~~~

If the repository uses another convention such as `release-1.4.0`, define an explicit mapping. Do not strip prefixes by guesswork or derive the version from a branch name.

## 2. Annotated tags and signed tags for releases

Git supports two common tag types:

- **Lightweight tag:** merely a ref pointing to an object, usually a commit.
- **Annotated tag:** has its own tag object storing tagger, creation timestamp, message, and the tagged object.
- **Signed annotated tag:** an annotated tag with a cryptographic signature so recipients can verify the signer and the integrity of the tag object.

Git recommends annotated tags for releases; lightweight tags are better suited for temporary or personal labels. A signed tag can be verified with `git verify-tag` when the build environment has the appropriate keyring and trust policy.

Create an annotated tag:

~~~bash
git tag -a v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
~~~

Create a signed tag:

~~~bash
git tag -s v1.4.0 -m "Release 1.4.0"
git push origin v1.4.0
~~~

Verify signature:

~~~bash
git verify-tag v1.4.0
~~~

A signed Git tag and a GPG/PGP signature of an artifact are two different mechanisms:

| Mechanism | What object does it protect? | Purpose |
| --- | --- | --- |
| Signed Git tag | Tag object and tagging metadata | Verify the tag was created by a trusted key holder |
| GPG/PGP artifact signature | POM, JAR, sources/Javadoc, and release files | Allow consumers to verify the artifact signature |

A tag with a valid signature does not by itself prove that the published JAR was signed properly. Conversely, a JAR with a valid signature does not prove that the pipeline built from an approved tag.

Documentation: [Git — git-tag](https://git-scm.com/docs/git-tag).

## 3. Immutability rules for release tags

A release tag represents a version that has been released or prepared for release. Do not move a used tag to another commit to alter release contents.

Git allows force-updating a tag via `git tag -f` or `git push --force`. That technical capability should not become a workflow for fixing releases. Protect release tag patterns using a repository ruleset or branch/tag protection on the Git platform.

Rules to apply:

- Only authorized release managers or workflows may create release tags.
- Require tags to follow the agreed version convention.
- Prefer annotated tags; require signed tags if supply-chain policy requires verifying the creator's identity.
- Block force updates and deletions of release tags after creation.
- Do not reuse a tag name for another commit.
- If source needs fixes after tagging, create a new commit and a new version/tag.

If a pipeline fails before publishing, you can re-run the build from that exact tag and commit after identifying the environmental cause. If source must be modified, create a new release version per versioning policy; do not move the old tag to the new commit.

GitHub provides documentation on immutable releases and tag protection in [Using immutable releases and tags](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/using-immutable-releases-and-tags-to-manage-your-actions-releases) and [Immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases).

## 4. Verify the tag actually points to the commit being built

Do not only check that the tag name exists. Resolve the tag to a commit SHA and compare it with the workspace `HEAD`.

Bash example:

~~~bash
set -euo pipefail

RELEASE_TAG="${RELEASE_TAG:?RELEASE_TAG is required}"
TAG_REF="refs/tags/${RELEASE_TAG}"

git show-ref --verify --quiet "$TAG_REF"

TAG_COMMIT="$(git rev-parse "${TAG_REF}^{commit}")"
HEAD_COMMIT="$(git rev-parse HEAD)"

if [ "$TAG_COMMIT" != "$HEAD_COMMIT" ]; then
  printf 'Tag %s points to %s, but checkout is %s\n' \
    "$RELEASE_TAG" "$TAG_COMMIT" "$HEAD_COMMIT" >&2
  exit 1
fi

printf 'Verified tag %s at commit %s\n' "$RELEASE_TAG" "$TAG_COMMIT"
~~~

The `^{commit}` syntax instructs Git to peel the tag object down to the final commit. It works for both annotated tags and lightweight tags. Then compare the full SHAs to confirm the workspace is building the exact commit.

### Requiring annotated tags

If release policy requires an annotated tag, check the object type:

~~~bash
TAG_OBJECT_TYPE="$(git cat-file -t "$TAG_REF")"

if [ "$TAG_OBJECT_TYPE" != "tag" ]; then
  printf 'Release tag must be annotated: %s\n' "$RELEASE_TAG" >&2
  exit 1
fi
~~~

A lightweight tag returns object type `commit`, so it is rejected by this check.

### Requiring signed tags

If policy requires a signature:

~~~bash
git verify-tag "$RELEASE_TAG"
~~~

The command succeeds only when Git verifies the signature against the runner's trust/keyring configuration. Load the publisher's public key/fingerprint into a managed trust store; do not merely check that the tag appears to contain a signature. If the runner lacks a trusted key, the verification step must fail rather than skip.

### Checking a clean workspace

Before building, check that there are no tracked modifications or untracked files:

~~~bash
if [ -n "$(git status --porcelain)" ]; then
  printf 'Release workspace is not clean\n' >&2
  git status --short >&2
  exit 1
fi
~~~

Building from a modified workspace can produce artifacts that do not correspond to the commit SHA represented by the tag. Metadata files generated after the check must be managed separately and not alter source before packaging.

## 5. Ensure the tag is on an allowed release branch

A tag can be created from any commit in the repository, including commits not yet merged into the official release branch. If the workflow requires releases only from `main` or `release/*`, verify ancestry.

Example checking that the tag commit is an ancestor of `origin/main`:

~~~bash
RELEASE_BRANCH="main"

git fetch origin \
  "+refs/heads/${RELEASE_BRANCH}:refs/remotes/origin/${RELEASE_BRANCH}"

if ! git merge-base --is-ancestor \
  "$TAG_COMMIT" "refs/remotes/origin/$RELEASE_BRANCH"; then
  printf 'Tag commit is not contained in release branch %s\n' \
    "$RELEASE_BRANCH" >&2
  exit 1
fi
~~~

If the organization releases from maintenance branches such as `release/1.x`, replace the branch name with the release policy value. Do not hardcode `main` for repositories with a different release branch model.

The ancestry check shows the commit is in the history of an allowed branch; it does not replace review, approval, or tag creation protection.

## 6. Normalizing tag version and artifact version

A repository needs one convention mapping tags to versions. For example:

| Tag | Version passed to Maven/Gradle |
| --- | --- |
| `v1.4.0` | `1.4.0` |
| `v1.4.1` | `1.4.1` |
| `v2.0.0-rc.1` | `2.0.0-rc.1` |

With the `v<version>` convention, you can strip exactly one leading `v` character:

~~~bash
case "$RELEASE_TAG" in
  v*) TAG_VERSION="${RELEASE_TAG#v}" ;;
  *)
    printf 'Expected a release tag beginning with v: %s\n' \
      "$RELEASE_TAG" >&2
    exit 1
    ;;
esac

if [ -z "$TAG_VERSION" ]; then
  printf 'Release version is empty\n' >&2
  exit 1
fi
~~~

Do not automatically strip strings like `release-`, `v`, or other prefixes without a formal rule. Normalization must be defined once and applied identically across the build, release notes, POM, Gradle publication, and release record.

Not every project is required to use SemVer, but a consistent versioning rule must be used. If a tag has a suffix like `-rc.1`, explicitly decide whether this is a pre-release and whether it may be published to Central or used only for testing.

## 7. Reconciling Maven's effective version

Maven versions can be declared directly in the POM or via CI-friendly properties such as `${revision}` and `${changelist}`. Therefore, you should not just read the <version> line in a POM file and conclude the artifact version.

Use the Maven Help Plugin to retrieve `project.version` as evaluated by Maven:

~~~bash
PROJECT_VERSION="$(
  mvn -B -q \
    org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate \
    -Dexpression=project.version \
    -DforceStdout
)"
~~~

If the project uses CI-friendly versions, pass the release property to Maven. POM example:

~~~xml
<version>${revision}${changelist}</version>

<properties>
    <revision>1.4.0</revision>
    <changelist>-SNAPSHOT</changelist>
</properties>
~~~

In the release gate, pass the normalized version from the tag into the version-evaluation command and store the result in a variable for comparison:

~~~bash
PROJECT_VERSION="$(
  mvn -B -q \
  -Drevision="$TAG_VERSION" \
  -Dchangelist= \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate \
  -Dexpression=project.version \
  -DforceStdout
)"
~~~

Maven will evaluate the version as `1.4.0` if the tag version is `v1.4.0`. After retrieving the version, compare strictly:

~~~bash
if [ "$PROJECT_VERSION" != "$TAG_VERSION" ]; then
  printf 'Tag version %s does not match Maven project version %s\n' \
    "$TAG_VERSION" "$PROJECT_VERSION" >&2
  exit 1
fi
~~~

Apache Maven supports the CI-friendly placeholders `${revision}`, `${sha1}`, and `${changelist}`. For multi-module builds, inter-module dependencies should use `${project.version}` per Maven's guide; when installing/deploying CI-friendly versions, flattened POMs must be handled so consumers receive concrete versions.

Documentation: [Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html) and [Maven Help Plugin — evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html).

## 8. Reconciling Gradle's effective version

Gradle uses the `Project.version` property to determine the publication version. A common approach is accepting the release version via a Gradle project property.

Example in `build.gradle.kts`:

~~~kotlin
version = providers.gradleProperty("releaseVersion")
    .orElse("0.0.0-SNAPSHOT")
    .get()

tasks.register("printReleaseVersion") {
    doLast {
        println(project.version.toString())
    }
}
~~~

In local development, the project uses the `0.0.0-SNAPSHOT` fallback. In release CI, pass the normalized version from the tag:

~~~bash
PROJECT_VERSION="$(
  ./gradlew -PreleaseVersion="$TAG_VERSION" -q printReleaseVersion
)"
~~~

Then compare:

~~~bash
if [ "$PROJECT_VERSION" != "$TAG_VERSION" ]; then
  printf 'Tag version %s does not match Gradle project version %s\n' \
    "$TAG_VERSION" "$PROJECT_VERSION" >&2
  exit 1
fi
~~~

Gradle's `providers.gradleProperty()` can read values from command-line `-P`, system properties, `ORG_GRADLE_PROJECT_` environment variables, and `gradle.properties` files. Using the Provider API ensures the version is read from the build environment from a clear single source.

For Groovy DSL, the equivalent configuration:

~~~groovy
version = providers.gradleProperty('releaseVersion')
    .orElse('0.0.0-SNAPSHOT')
    .get()

tasks.register('printReleaseVersion') {
    doLast {
        println project.version
    }
}
~~~

Documentation: [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) and [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts.html).

## 9. Multi-module builds must verify each component

A repository tag can produce multiple GAVs. If modules share a single version, confirm that all publications use the same normalized version. If each module has its own version, the release manifest must map each GAV to its corresponding version.

Example of a Maven reactor:

~~~text
codec-suite
├── codec-api       com.acme.codec:codec-api:1.4.0
├── codec-core      com.acme.codec:codec-core:1.4.0
├── codec-jackson   com.acme.codec:codec-jackson:1.4.0
└── codec-bom       com.acme.codec:codec-bom:1.4.0
~~~

For Maven, retrieve the effective `project.version` from each publishable module or inspect the effective POM of each GAV. Do not inspect only the root aggregator if child modules can override the version.

For Gradle, you can create a task that prints the release coordinates of the projects:

~~~kotlin
tasks.register("printReleaseCoordinates") {
    doLast {
        allprojects
            .sortedBy { it.path }
            .forEach { target ->
                println(
                    "${target.path}|${target.group}|${target.name}|${target.version}"
                )
            }
    }
}
~~~

Run:

~~~bash
./gradlew -PreleaseVersion="$TAG_VERSION" -q printReleaseCoordinates
~~~

Match each publishable module against the release manifest. If a module is not part of the release train, document the reason for excluding it from publication. Do not assume every project in the build is a public artifact.

If a project uses independent versions per module, the manifest should contain one line per component:

~~~text
module       groupId             artifactId       version
codec-api    com.acme.codec      codec-api        1.4.0
codec-core   com.acme.codec      codec-core       1.4.0
codec-tools  com.acme.codec      codec-tools      2.3.1
codec-bom    com.acme.codec      codec-bom        1.4.0
~~~

A tag can represent a release train containing multiple versions. In that case, not every artifact version has to equal the tag string; however, the relationship between the tag, commit, and each GAV must be explicitly declared, reviewed, and stored.

## 10. GitHub Actions: build only from a verified tag

GitHub Actions can run workflows on tag pushes. When checking ancestry or signed tags, the checkout must include full tags and Git history; `actions/checkout` defaults to fetching a single commit, so set `fetch-depth: 0` to fetch full history and tags.

Example workflow focusing on verifying source identity:

~~~yaml
name: Verify release source

on:
  push:
    tags:
      - "v*"

permissions:
  contents: read

jobs:
  verify-release:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout tagged source
        uses: actions/checkout@v7
        with:
          fetch-depth: 0

      - name: Verify tag and commit
        shell: bash
        env:
          RELEASE_TAG: ${{ github.ref_name }}
        run: |
          set -euo pipefail

          TAG_REF="refs/tags/${RELEASE_TAG}"
          git show-ref --verify --quiet "$TAG_REF"

          TAG_COMMIT="$(git rev-parse "${TAG_REF}^{commit}")"
          HEAD_COMMIT="$(git rev-parse HEAD)"

          test "$TAG_COMMIT" = "$HEAD_COMMIT"

          test "$(git cat-file -t "$TAG_REF")" = "tag"
          git verify-tag "$RELEASE_TAG"

          TAG_VERSION="${RELEASE_TAG#v}"
          test -n "$TAG_VERSION"

          printf "tag=%s\n" "$RELEASE_TAG"
          printf "commit=%s\n" "$TAG_COMMIT"
          printf "version=%s\n" "$TAG_VERSION"
~~~

The example requires an annotated tag and a valid signature. If the organization does not yet require signed tags, remove `git verify-tag` and decide separately whether annotated tags are mandatory. When signed tags are required, the runner must be provisioned with trusted public keys/fingerprints before running.

In a real release workflow, add the Maven/Gradle version reconciliation step after tag verification. Only grant the Central user token and signing key to the job after source/version checks pass and the job is running from a protected tag.

GitHub describes `GITHUB_REF` and `GITHUB_SHA` per event in [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows). Even though the workflow provides these variables, you should still resolve the tag via Git and compare it with `HEAD` to verify the actual object being built.

Checkout documentation: [actions/checkout](https://github.com/actions/checkout).

## 11. Build from the verified tag, not from the branch tip

After verifying the tag, the pipeline must build that exact commit. In GitHub Actions, checking out a tag event usually already places HEAD at the tagged commit; the SHA comparison step proves it.

In general CI, you can check out a detached HEAD from the tag commit:

~~~bash
git checkout --detach "$TAG_COMMIT"

CHECKED_OUT_COMMIT="$(git rev-parse HEAD)"
test "$CHECKED_OUT_COMMIT" = "$TAG_COMMIT"
~~~

Detached HEAD is suitable for release builds because it does not depend on a branch tip that could move while the workflow is running.

Do not use the following as the sole source of version or source identity:

- Building the `main` branch after receiving a tag event.
- Using `git describe --tags` without checking whether the tag matches HEAD exactly; the command can return the nearest tag even if the commit has additional changes.
- Using a short SHA as the sole proof; store the full commit SHA.
- Using a version taken from a workflow input without reconciling it against the tag and effective project version.

You can use `git describe --tags --exact-match HEAD` as an extra check to confirm HEAD has an exact tag match, while still verifying the tag ref and commit SHA.

## 12. Record release metadata to trace artifacts

Once the tag, commit, and version match, create a release record. The record can be stored as a build artifact or attached alongside deployment metadata.

Example `release-metadata.txt`:

~~~text
releaseTag=v1.4.0
sourceCommit=a4f8c9d3a6e2...
projectVersion=1.4.0
groupId=com.acme.codec
artifactId=codec-core
buildRun=release-1842
sourceBranch=main
~~~

For multi-module builds, write one line per GAV or store a structured JSON/CSV manifest. Record the full commit SHA, not just the short SHA. You can also include:

- Repository URL and source revision.
- Tagger/release actor and verify-tag result.
- Build tool version, JDK version, and runner image.
- Dependency lock/verification metadata.
- SHA-256 of JAR, POM, sources/Javadoc, and bundle.
- Central deployment ID and publish status.

Do not put tokens, private keys, passphrases, or Authorization headers into the release record. This metadata helps correlate published artifacts with Git tags and commits when investigating or reproducing a build.

Note: matching tag, commit, and project version is an important traceability condition, though not sufficient alone to guarantee bit-for-bit reproducible builds. Dependencies can change, toolchains can differ, and build timestamps can affect archives. Use concrete dependency versions, appropriate locking/verification, and reproducible-build settings to further control those factors.

## 13. Consolidated release gate for Maven and Gradle

A release pipeline can be divided into sequential gates:

| Gate | Checks | Pass condition |
| --- | --- | --- |
| 1. Tag policy | Tag matches pattern, is annotated/signed per policy, and was not replaced | Tag is valid and authorized for release |
| 2. Source identity | Tag resolves to commit and commit equals HEAD | Full SHAs match |
| 3. Branch policy | Commit lies on an allowed release branch | Ancestry check succeeds |
| 4. Workspace | No uncommitted changes | `git status --porcelain` is empty |
| 5. Version mapping | Maven/Gradle effective version matches normalized tag version | Version strings match exactly |
| 6. Multi-module coordinates | All publishable GAVs match manifest | No module has an incorrect version |
| 7. Build/test | Tests and dependency/provenance checks pass | CI checks succeed |
| 8. Publish | Package bundle, sign artifacts, upload to Central | Publish only after prior gates pass |

Overall flow:

~~~mermaid
flowchart TD
    A["Push release tag"] --> B["Fetch tags and Git history"]
    B --> C["Resolve tag object to commit SHA"]
    C --> D{"Tag SHA = checkout HEAD?"}
    D -->|No| X["Fail: wrong source revision"]
    D -->|Yes| E["Check annotated/signed tag and branch policy"]
    E --> F{"Tag policy passed?"}
    F -->|No| X
    F -->|Yes| G["Normalize tag into project version"]
    G --> H["Read effective Maven/Gradle version"]
    H --> I{"Version matches?"}
    I -->|No| Y["Fail: version mismatch"]
    I -->|Yes| J["Verify GAV of each module"]
    J --> K["Build, test, and create release metadata"]
    K --> L["Sign artifacts, create bundle, and publish"]
~~~

Do not grant publishing credentials before the source identity and version mapping gates complete. That way, tag/version errors halt the pipeline before the job has permission to upload artifacts.

## 14. Mismatch scenarios and mitigations

| Symptom | Possible cause | Mitigation |
| --- | --- | --- |
| Tag is `v1.4.0` but Maven version is `1.4.1` | POM/property was not updated or workflow passed wrong revision | Stop release, fix version mapping, and create the right tag on the reviewed commit |
| Tag resolves to SHA different from HEAD | Checked out wrong branch/ref or tag was moved | Stop build; re-fetch ref and verify tag policy |
| Tag is lightweight when policy requires annotated | Tag was created with `git tag` without `-a` | Create a valid release tag per process; do not silently skip checks |
| Signed tag fails verification | Runner lacks public key, key is untrusted, or signature is invalid | Update trust store or investigate tag; do not ignore verify errors |
| Tag commit is not on release branch | Tag created from an unmerged commit or wrong branch | Select an approved commit on an allowed branch |
| Root Maven version matches but child module is wrong | Module overrides its own version | Inspect effective POM of each module and reconcile with manifest |
| Gradle root version matches but subproject is wrong | Subproject sets an independent version | Print and verify version of each publishable project |
| Tag matches but artifact is not reproducible | Dependencies/toolchain or build environment changed | Pin dependencies/toolchain, use locking/verification, and store build metadata |
| Release already published but wrong commit discovered | Tag/version/commit gate was bypassed or release data altered | Do not overwrite published GAV; investigate provenance and release a new fix version |

If the version or commit is wrong, halt the pipeline before publishing. Do not edit POM files or build scripts in the CI workspace to make version strings “look like they match” without creating a reviewed commit/tag. Artifacts must be built from the source revision that the tag represents.

## 15. Practice exercise: verifying tag and GAV

Suppose repository `codec-suite` has the convention:

~~~text
Tag:       v1.4.0
Version:   1.4.0
Commit:    approved commit on main
GAV:       com.acme.codec:codec-core:1.4.0
~~~

Practice steps:

1. Create a release candidate commit on the `main` branch and ensure CI tests pass.
2. Create an annotated tag `v1.4.0` on that exact commit.
3. Retrieve the tag commit using `git rev-parse "refs/tags/v1.4.0^{commit}"`.
4. Check out the tag in detached HEAD and confirm `git rev-parse HEAD` matches.
5. Inspect the object type with `git cat-file -t refs/tags/v1.4.0`.
6. If using a signed tag, run `git verify-tag v1.4.0`.
7. Normalize the tag into version `1.4.0`.
8. Retrieve Maven `project.version` or Gradle `project.version` in CI and compare.
9. For multi-module builds, list the GAVs of all publishable modules and check each version.
10. Generate `release-metadata.txt` containing the tag, full commit SHA, project version, and GAV.
11. Try changing the POM to `1.4.1` in a practice branch; confirm the release gate rejects tag `v1.4.0`.
12. Only after checks pass should you wire build/sign/upload steps into the release pipeline.

You do not need to publish real artifacts to complete this exercise. The goal is to prove the pipeline can halt when the tag, commit, or version does not match.

### Self-assessment questions

1. Which two different questions do the Git tag and commit SHA answer?
2. Why is an annotated tag better suited for releases than a lightweight tag?
3. How does a signed Git tag differ from a JAR's GPG signature?
4. What does `^{commit}` in `git rev-parse` do?
5. Why must the tag commit be compared with `HEAD`?
6. When the tag is `v1.4.0` but the project version is `1.4.1`, how should the pipeline handle it?
7. Which properties do Maven CI-friendly versions allow passing the release version through?
8. Why must a multi-module build verify each publishable GAV?
9. Which verifications does `fetch-depth: 0` in GitHub Actions support?
10. Why must you not move an already-used tag to a new commit to fix a release?

## 16. Checklist before publishing to Maven Central

- [ ] Tag follows the project's naming convention and version policy.
- [ ] Tag is an annotated tag; signed tag is verified if policy requires.
- [ ] Tag ref resolves to a full commit SHA.
- [ ] Tag commit SHA matches the HEAD being built.
- [ ] Commit belongs to an allowed release branch.
- [ ] Workspace is clean before building.
- [ ] Tag version is normalized according to a single rule.
- [ ] Maven effective `project.version` matches the version from the tag.
- [ ] Gradle `project.version` matches the version from the tag.
- [ ] Every publishable module has a GAV matching the release manifest.
- [ ] Pipeline checks out the specific tag/commit, not a branch tip.
- [ ] GitHub Actions fetches sufficient tags/history when ancestry/signature checks are needed.
- [ ] Release metadata records tag, full commit SHA, version, GAV, and build run.
- [ ] Dependencies/toolchain are managed to improve reproducibility.
- [ ] Publishing secrets are granted only after source/version gates pass.
- [ ] Release tags are protected against force updates and deletion.
- [ ] Never reuse a tag or already-published GAV for different source.

## Official references

- [Git — git-tag](https://git-scm.com/docs/git-tag): annotated, signed, and lightweight tags; verifying tags.
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse): resolving refs/tags to commit objects.
- [Git — git-merge-base](https://git-scm.com/docs/git-merge-base): checking ancestry relationships between commits and branches.
- [GitHub Actions — Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows): tag push event, GITHUB_REF, and GITHUB_SHA.
- [GitHub — actions/checkout](https://github.com/actions/checkout): checking out refs/SHAs and fetch-depth to fetch history/tags.
- [GitHub — Immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases): protecting tags and release assets from modification.
- [Apache Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html): using revision/changelist in POM and multi-module builds.
- [Apache Maven Help Plugin — evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html): retrieving `project.version` expression values for scripts.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): passing project properties via `-P`, system properties, and environment variables.
- [Gradle — Writing Build Scripts](https://docs.gradle.org/current/userguide/writing_build_scripts.html): accessing `group`, `name`, and `version` in `Project`.
