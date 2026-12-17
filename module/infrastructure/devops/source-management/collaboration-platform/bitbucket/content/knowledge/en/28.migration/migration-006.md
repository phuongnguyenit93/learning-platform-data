# Migrating LFS, Wikis, Downloads, and Package Data by Tool

> **Chapter:** Migration  
> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; applying merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Scope:** Migrating data categories often excluded from the main repository transfer stream: Git Large File Storage (LFS), wikis, distribution files (Downloads/build artifacts), and package registries. This lesson distinguishes two primary routes: Bitbucket Data Center to Data Center and Data Center to Bitbucket Cloud. Command examples use placeholders; substitute approved URLs, workspaces, projects, repositories, and tokens. Content cross-checked against Atlassian documentation on **15/12/2026**.

A development team prepares to move Bitbucket Data Center to a new Data Center instance or Bitbucket Cloud. Git repositories have a migration plan, yet substantial data resides outside Git: large design files tracked via LFS, wikis containing deployment guides, installers stored in Downloads, and container images plus Maven/npm packages hosted in registries.

If only Git commits and branches are transferred, users may see the repository at the target yet fail to download LFS files; wikis are missing; release download links return 404; pipelines still point to the old registry. This is a common pitfall when treating all development assets as if they lived inside a single Git repository.

**Core principle:** No single "copy repository" operation guarantees migrating all Bitbucket data. Inventory by data category, choose the right tool for each category, keep manifests/checksums, migrate in order, and verify from the consumer's perspective.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish Git objects, Git LFS objects, wikis, pull request attachments, Downloads, and package artifacts.
2. Select the right tool for the Data Center-to-Data Center or Data Center-to-Cloud route.
3. Explain why the Data Center Migration tool and Bitbucket Cloud Migration Assistant do not automatically transfer all LFS, wikis, downloads, and package registries.
4. Use `git lfs fetch --all` and `git lfs push --all` to transfer LFS objects.
5. Clone and push a wiki as a standalone Git repository.
6. Use Bitbucket Cloud REST API 2.0 to list, download, and upload Downloads.
7. Distinguish long-lived Downloads from pipeline artifacts with retention limits.
8. Select appropriate tools/package managers for containers, Maven, npm, NuGet, and PyPI.
9. Protect tokens, package visibility, checksums, signatures, and provenance.
10. Plan freeze, cutover, validation, and rollback.
11. Troubleshoot common errors such as undownloadable LFS pointers, wiki 403s, colliding Download filenames, or failed package publishes.
12. Complete a hands-on lab migrating non-Git assets and produce an acceptance record.

## 2. Identify Data Types Accurately

The following components may live alongside a repository while being stored and managed differently:

| Data Type | Example | Storage/Characteristics | Common Tools |
| --- | --- | --- | --- |
| Git repository | Source code, commits, branches, tags | Git object database | Data Center Migration tool, BCMA, Git |
| Git LFS | Videos, models, design files, large binaries | LFS object store; Git stores pointers only | Git LFS client |
| Wiki | Project guides, runbooks, diagrams | A separate Git repository | `git clone`, `git push` |
| Pull request attachment | Images, logs, files attached in PRs | Attachment storage and metadata | Route-specific migration tool; verify separately |
| Downloads | Installers, checksums, direct-download release files | Bitbucket Cloud repository Downloads | REST API 2.0, `curl` |
| Build artifacts | Files produced in Jenkins, Bamboo, or Pipelines | CI artifact storage; may have retention | CI API/export, `curl`, storage CLI |
| Package | Maven artifact, npm package, wheel, NuGet, container image | Package registry | Maven/npm/NuGet/twine/Docker or registry tools |
| Pipeline artifact | Files shared across steps of a pipeline | Temporary pipeline storage | Pipeline artifact mechanism |

**Do not conflate concepts:**

- An LFS pointer is a small text file committed to Git; the corresponding LFS binary resides in the LFS store.
- A wiki is a separate repository, not a `wiki/` directory inside the source repository.
- Downloads are distribution files uploaded separately; not files inside commits or source archives.
- Pipeline artifacts mainly pass files between steps and carry retention limits; do not treat them as long-term release storage.
- A package has an identifier and version, typically with metadata, manifests, checksums, signatures, and dedicated access policies.

## 3. Select the Right Migration Route and Tool

### 3.1. Data Center to Data Center

Use **Data Center Migration** to export/import projects and repositories via REST API. The tool can transfer Git data, pull request metadata, comments, and attachment history within supported scope. However:

- Git LFS objects must be transferred separately.
- Wikis must be handled as separate repositories.
- Marketplace app data does not transfer automatically.
- Webhooks, access keys, tokens, branch permissions, merge checks, and certain other settings require separate plans.
- Attachments referenced from another repository may fail to import properly.

The LFS setting may be preserved on the target repository, but that **does not mean LFS binary objects have transferred**.

### 3.2. Data Center to Bitbucket Cloud

**Bitbucket Cloud Migration Assistant (BCMA)** is Atlassian's recommended method to move repositories and pull requests from Bitbucket Server/Data Center to Cloud.

BCMA supports selecting projects/repositories, running pre-migration checks, and inspecting warnings/errors. However, do not treat BCMA as a sync tool for every asset type:

- Git LFS objects require manual transfer after migration.
- Wikis are not migrated by BCMA as standard repository data.
- Built-in Wiki and Issue Tracker are unsupported in workspaces managed by `admin.atlassian.com`; those features will be disabled in destination workspaces of that type.
- Pull request attachments and activity feeds are excluded from the migrated data list.
- Repository Downloads and package registries are also absent from BCMA's migrated data list; plan separate export/upload steps for these assets.
- Marketplace app data does not auto-migrate.
- Repository settings, branch restrictions, webhooks, and other data must be verified against the current pre-migration report.

Use BCMA's **pre-migration report** as the final verification source. Repository size limits, data types, and migration capabilities can change across releases; do not rely on stale numbers copied from old runbooks.

### 3.3. Select Tools by Asset

| Asset | Data Center → Data Center | Data Center → Cloud |
| --- | --- | --- |
| Git history/PRs | Data Center Migration REST API | BCMA |
| LFS objects | Git LFS client | Git LFS client after BCMA |
| Wiki | Clone/push wiki repository | Clone/push if target workspace supports wiki; otherwise move to docs repo/Confluence |
| PR attachments | Check Data Center Migration scope | Prepare non-BCMA solution |
| Downloads | Identify where files are actually stored | Upload via Downloads REST API or alternate distribution store |
| CI build artifacts | Use CI artifact store API/export | Use CI artifact store API/export then upload to target |
| Package registry | Registry vendor API/replication or package client | Package manager/registry-specific client |
| Marketplace app data | App/vendor-specific tool | App/vendor-specific tool |

Do not run a single `git push --mirror` to replace all the steps above. That command affects Git refs only; it does not transfer LFS binaries, wikis, Downloads, package metadata, or CI artifacts.

## 4. Pre-Migration Inventory

The inventory is the reconciliation record between source and target. Collect information before selecting tools.

### 4.1. Repositories and Git LFS

For each repository, record:

- Project key, repository slug, clone URL, and repository owner.
- Default branch, branch list, and tags.
- Repository size, commit count, and fork relationship.
- Whether LFS is enabled.
- LFS paths, object count, and total size.
- Which branches contain LFS pointers.
- Submodules and URLs needing updates.
- Users/groups, permissions, deploy keys, and automation accounts.

Verification commands:

```bash
git lfs ls-files --all --long
git branch -a
git tag --list
git count-objects -vH
```

`git lfs ls-files` helps identify pointers/files managed by LFS. It does not replace verifying that objects exist at the target.

### 4.2. Wiki

Record:

- Which repositories have wikis enabled.
- Wiki clone URLs.
- Page counts and image/attachment counts.
- Wiki home page and table of contents.
- Relative links and links to source code, pull requests, or Jira.
- Users with wiki read/write permissions.
- Whether the target Cloud workspace supports wikis.

### 4.3. Downloads and Build Artifacts

For each distribution file:

- Associated repository/workspace.
- Filename, version, size, release date.
- SHA-256 or official checksum.
- Current URL referenced by pipelines or users.
- Source storage location: Bitbucket Cloud Downloads, Jenkins, Bamboo, S3, CDN, or other systems.
- Whether the file is a signed release.
- Whether files share identical names across different versions.

Do not assume Data Center has the same Downloads area as Bitbucket Cloud. In Data Center, artifacts typically originate from CI systems or external file stores; trace build links back to find the real data source.

### 4.4. Packages

Create a separate inventory per registry:

| Field | Example |
| --- | --- |
| Registry | Nexus, Artifactory, Docker registry, Bitbucket Packages |
| Package type | Maven, npm, NuGet, PyPI, OCI image |
| Package name | `com.example:billing-api` |
| Version/tag | `2.4.1`, `latest` |
| File/manifest | `.jar`, `.pom`, `.tgz`, `.whl`, `.nupkg`, OCI manifest |
| Digest/checksum | SHA-256, image digest |
| Signature/provenance | `.asc`, SBOM, attestation |
| Consumer | CI pipeline, deployment, developer workstation |
| Permission | Reader, publisher, maintainer |

Record older versions still used by consumers. Do not move only `latest` or the newest version if systems still need to install/rebuild older releases.

### 4.5. Create a Verification Manifest

Example on Linux:

```bash
find ./migration-assets -type f -print0 \
  | sort -z \
  | xargs -0 sha256sum > SHA256SUMS
```

On Windows PowerShell:

```powershell
Get-ChildItem .\migration-assets -File -Recurse |
  Get-FileHash -Algorithm SHA256
```

Save the manifest with the change record. For container images, record both tag and digest; a tag can be repointed to a different digest in the future.

## 5. Prepare and Protect Source Data

Before starting:

1. Designate migration owners and change approvers.
2. Select a maintenance/cutover window.
3. Capture source backups or snapshots per policy.
4. Verify source and destination have sufficient disk space.
5. Create destination projects/repositories/packages before uploading.
6. Provision service accounts/tokens with minimal required permissions.
7. Verify TLS, DNS, firewall, and connectivity between the migration host and both ends.
8. Run a trial on a sample repository containing LFS, wiki, Downloads, and packages.
9. Build the manifest and record pre-migration checksums.
10. Announce the write freeze timestamp.

Never leave passwords/tokens in shell history, Git repositories, wikis, CI logs, or manifest files. Use a secret manager or protected environment variables. Migration tokens must carry an expiry and minimal scope; revoke them post-cutover.

## 6. Data Center Migration: Export/Import Projects and Repositories

This section applies to the **Data Center-to-Data Center** route. The migration tool is driven via REST API; check the exact version's docs before running.

### 6.1. Preview Export Scope

Example exporting a single project:

```bash
curl -u "$BB_ADMIN" -sS -n \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"repositoriesRequest":{"includes":[{"projectKey":"PROJ","slug":"*"}]}}' \
  "$SOURCE_URL/rest/api/1.0/migration/exports/preview" \
  | jq .
```

Use `.netrc` or a secure credential mechanism for Basic authentication. Do not place passwords directly on the command line.

Preview identifies repositories that will be included in the export. If selecting a repository inside a fork hierarchy, repositories across the hierarchy may be pulled into export scope; review preview output before executing.

### 6.2. Run Export

```bash
curl -u "$BB_ADMIN" -sS -n \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"repositoriesRequest":{"includes":[{"projectKey":"PROJ","slug":"*"}]}}' \
  "$SOURCE_URL/rest/api/1.0/migration/exports" \
  | jq .
```

The response returns a job ID. Monitor status:

```bash
curl -u "$BB_ADMIN" -sS -n \
  "$SOURCE_URL/rest/api/1.0/migration/exports/$JOB_ID" \
  | jq .
```

Read warnings/errors:

```bash
curl -u "$BB_ADMIN" -sS -n \
  "$SOURCE_URL/rest/api/1.0/migration/exports/$JOB_ID/messages" \
  | jq .
```

Proceed only once the job completes and the archive is usable. Export archives are normally placed in:

```text
$BITBUCKET_SHARED_HOME/data/migration/export/
```

### 6.3. Transfer Archive to Target and Import

Copy the archive to:

```text
$BITBUCKET_HOME/shared/data/migration/import/
```

After copying, compare archive checksums at source and target. For example:

```bash
md5sum Bitbucket_export_JOB.tar
```

MD5 here is solely to catch copy errors per migration guidance; use SHA-256 for long-term integrity manifests.

Start import on target:

```bash
curl -u "$BB_ADMIN" -sS -n \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"archivePath":"Bitbucket_export_JOB.tar"}' \
  "$TARGET_URL/rest/api/1.0/migration/imports" \
  | jq .
```

Monitor the job and messages similarly to export. Check `COMPLETED`/`completed`, warnings, and errors; do not open traffic merely because the import API returned a job ID.

### 6.4. Key Conditions

- Source and target should connect to the same user directory per Atlassian guidance.
- Permissions reconcile by username; identical usernames belonging to two distinct identities can grant access erroneously.
- Marketplace app data does not transfer automatically.
- Git LFS objects must transfer separately.
- Settings such as webhooks, merge checks, branch permissions, access keys, and tokens must be recreated.
- Cross-repository attachment references may not import completely.

**Do not use the Data Center Migration workflow for Bitbucket Cloud.** The Cloud route uses BCMA or an appropriate Git/API workflow.

## 7. Migrate Git LFS Objects

### 7.1. Understand LFS Data

When a file is added with Git LFS:

1. The Git commit contains a pointer file.
2. The pointer records an OID (typically SHA-256) and file size.
3. The actual binary resides in LFS object storage.
4. Normal clones fetch pointers without fetching binaries if the target LFS object store lacks the data.

Therefore, seeing the file in the source tree does not prove LFS migration succeeded.

### 7.2. Required Permissions

The migration host needs:

- Read access to each source repository.
- Write access to the corresponding target repository.
- Git and Git LFS client installed.
- Network access to both source and target.
- Sufficient local disk space for full clones and LFS objects.

### 7.3. Move LFS Between Two Data Center Instances

Use a full clone to preserve full history:

```bash
git clone "$SOURCE_REPO_URL" repo-lfs
cd repo-lfs

git lfs install --local
git lfs fetch --all origin

git remote add target "$TARGET_REPO_URL"
git lfs push --all target
```

The Data Center Migration tool handles Git repositories and supported metadata; LFS binaries are fetched and pushed separately. Do not delete the source clone until the target is verified.

### 7.4. Move LFS After BCMA

BCMA transfers Git history/refs within supported scope without transferring LFS objects. After repositories appear in Cloud:

1. Clone the source repository or use a dedicated clone containing full history.
2. Fetch all LFS objects.
3. Add a remote pointing to the destination repository.
4. Push LFS objects to the destination.
5. Verify checkout and file download on the target.

Example:

```bash
git clone --mirror "$SOURCE_REPO_URL" repo-mirror.git
cd repo-mirror.git

git lfs install --local
git lfs fetch --all origin

git remote add target "$TARGET_REPO_URL"
git lfs push --all target
```

If `target` already contains Git refs created by BCMA, push only LFS objects. Do not run `git push --mirror target` to overwrite refs migrated by BCMA.

### 7.5. Which Branches Contain LFS?

Do not inspect only the default branch. A repository can store LFS objects on release branches, feature branches, or older tags.

- Use a full clone if complete history is required.
- Run `git lfs fetch --all` to download objects across refs present in the clone.
- Reconcile branch/tag inventory before and after migration.
- Check out every key branch and verify LFS files download from the target.
- If using only a shallow clone, clearly document which old history was excluded.

Some migration guides describe transferring LFS files only from the main branch in supported flows; therefore, inspect other branches and use manual procedures when complete objects are required.

### 7.6. Verify LFS

On the migration clone:

```bash
git lfs ls-files --all --long
git lfs fsck
```

On the target, clone/fetch the repository with a clean client and try checking out key branches:

```bash
git clone "$TARGET_REPO_URL" target-check
cd target-check

git lfs pull
git checkout release/2.x
git lfs pull
```

Compare:

- Pointer/OID list.
- File sizes.
- SHA-256 of sample binaries or all critical files.
- Count of downloadable files per branch.
- LFS server logs if clients receive 404/403.

### 7.7. Specific Note for Bitbucket Cloud

Bitbucket Cloud enforces plan-based LFS storage limits; verify current quota before migrating. Do not use the Transfer repository feature on repositories with LFS while current documentation warns transferring can cause pointers to lose access to the LFS store. If moving manually, create a new destination repository, push Git data and LFS objects, then reconfigure permissions/users and inspect metadata because clone/push does not carry full PRs/settings.

## 8. Migrate Wikis as Separate Git Repositories

### 8.1. Why Do Wikis Need a Separate Step?

Bitbucket wikis are stored as standalone repositories. Page contents, history, and image files can be cloned/pushed via Git. A wiki is distinct from the source repository; exporting projects/repositories should not be taken as proof the wiki migrated.

### 8.2. Obtain Clone URLs

- In Data Center, open the repository Wiki and use the clone URL displayed by Bitbucket.
- In Bitbucket Cloud, wikis have their own clone URL; Cloud docs illustrate URLs like `https://bitbucket.org/<workspace>/<repository>/wiki`.
- Do not guess URLs if the instance uses a custom context path or SSH/HTTPS configuration.

### 8.3. Clone and Push Wiki

Example where target is an empty wiki:

```bash
git clone --mirror "$SOURCE_WIKI_URL" wiki.git

git -C wiki.git fsck --full

git -C wiki.git push --mirror "$TARGET_WIKI_URL"
```

`--mirror` preserves wiki refs/history, but can delete or replace refs on the destination remote. Use only with approved empty/new wikis. If the target already has content, stop and follow a merge/reconciliation process instead of overwriting.

### 8.4. Organization-Managed Cloud Workspaces

Bitbucket Cloud's built-in wiki and Issue Tracker are not supported in workspaces managed by `admin.atlassian.com`; BCMA disables those features at the destination.

If the destination workspace is of this type:

- Do not attempt to push the wiki to an unsupported wiki endpoint.
- Choose Confluence or a documentation repository as the target store.
- Preserve history via Git if converting the wiki into a documentation repository.
- Audit old wiki links in READMEs, source comments, pull requests, and pipelines.
- Record the old URL → new URL mapping.

### 8.5. Verify Wiki Contents

- [ ] Wiki Home displays properly.
- [ ] Page count matches inventory.
- [ ] Commit history is preserved.
- [ ] Images/attachments render.
- [ ] Table of contents and navigation work.
- [ ] Relative links and anchor links are intact.
- [ ] Links to source/PRs/Jira are updated.
- [ ] Read/write permissions match groups.
- [ ] No secrets or sensitive data are accidentally exposed publicly.

Wikis may use specific markup syntax. When moving to Confluence or a Markdown repository, verify macros, tables, links, and formatting; a successful Git push does not guarantee identical rendering.

## 9. Migrate Distribution Files in Downloads

### 9.1. Distinguish Downloads from CI Artifacts

Repository Downloads on Bitbucket Cloud is a place to upload standalone files attached to a repository, such as installers, release archives, checksums, or release docs.

CI build artifacts are outputs generated by Jenkins, Bamboo, or Bitbucket Pipelines. They may reside in CI artifact storage rather than Downloads.

Bitbucket Pipelines step artifacts primarily pass files between steps and have a retention limit (current documentation describes a 14-day retention). Do not use them as long-term release storage if retention needs exceed that window.

Before migrating, locate where files are actually stored:

- Cloud Downloads → use Downloads REST API.
- Jenkins/Bamboo → use CI artifact API or export.
- S3/CDN/object storage → use storage provider tools.
- Data Center build links → check the CI server providing artifacts.
- PR attachments → handle per PR attachment migration limits; do not treat them as Downloads.

### 9.2. List Downloads via REST API

Bitbucket Cloud REST API 2.0 provides the endpoint:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/downloads
```

Example:

```bash
curl -fsS \
  --user "$BB_EMAIL:$BB_API_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/$WORKSPACE/$REPO/downloads" \
  | jq .
```

Responses may be paginated. Follow `next` until all pages are read; do not read only `values` from the first page.

Record filenames, sizes, download links, and checksums. If files share the same name across multiple sources, determine clearly which file is the official release.

### 9.3. Download Files from Downloads

```bash
curl -fsSL \
  --user "$BB_EMAIL:$BB_API_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/$WORKSPACE/$REPO/downloads/$FILENAME" \
  --output "$DEST_DIR/$FILENAME"
```

The API returns a redirect to the file content; use `-L` to follow redirects. For filenames with spaces or special characters, URL-encode or use the link returned by the API.

### 9.4. Upload Files to Downloads at Target

```bash
curl -fsS \
  --user "$BB_EMAIL:$BB_API_TOKEN" \
  -X POST \
  "https://api.bitbucket.org/2.0/repositories/$TARGET_WORKSPACE/$TARGET_REPO/downloads" \
  -F "files=@$DEST_FILE"
```

Upload uses `multipart/form-data`. The token needs appropriate repository write rights, e.g., scope `write:repository:bitbucket`; listing/downloading needs repository read rights such as `read:repository:bitbucket`.

**Warning:** Uploading a file with the same name as an existing artifact replaces the old file. Avoid generic names like `latest.zip` if multiple releases must be kept. Prefer names containing version/build numbers and a checksum manifest.

### 9.5. Upload via Bitbucket Pipelines

You can use `curl` in a pipeline step to upload release files:

```bash
UPLOAD_URL="https://api.bitbucket.org/2.0/repositories/$BITBUCKET_REPO_OWNER/$BITBUCKET_REPO_SLUG/downloads"

curl -fsS \
  --user "$ATLASSIAN_ACCOUNT_EMAIL:$ATLASSIAN_API_TOKEN" \
  -X POST "$UPLOAD_URL" \
  --form "files=@dist/application-2.4.1.zip"
```

Store email/token in secured repository/deployment variables. Never print tokens with `echo` or hardcode literals in `bitbucket-pipelines.yml`.

### 9.6. Verify Downloads

After upload:

1. List Downloads on the target.
2. Compare filenames and file counts.
3. Compare byte sizes.
4. Re-download files from the target.
5. Run `sha256sum` or `Get-FileHash`.
6. Test access using an account with Read permission.
7. Update links in release notes, READMEs, websites, and pipelines.
8. Verify no files were overwritten by colliding names.

If Downloads does not fit size, bandwidth, or distribution policies, keep files in object storage/CDN or a dedicated package registry and update reference links only.

## 10. Migrate Package Registries

### 10.1. Packages Are Not Git Repositories

A package version may comprise multiple files and metadata:

- Package name, namespace, version.
- Manifest or POM/package metadata.
- Binary artifact.
- Checksums and signatures.
- Dependency metadata.
- Distribution tags or container tags.
- Provenance, SBOM, and attestation.
- Access policy.

BCMA is not a package registry migration tool. If the source uses Nexus, Artifactory, Docker registry, or another registry, select that registry's export/replication tool or republish using the appropriate package manager.

If the organization retains the external registry after moving Bitbucket, moving binary packages may be unnecessary. In that case, update only credentials, CI variables, webhooks, and repository paths if changed.

### 10.2. Bitbucket Cloud Packages

Per current documentation, Bitbucket Cloud Packages supports registry types including:

- Container images.
- Apache Maven.
- npm.
- NuGet.
- PyPI.

The Packages feature requires a Standard or Premium plan. Packages are linked to a repository and inherit repository permissions. Private packages are the default; internal packages allow workspace members to read a package without read access to the source repository.

Permissions are typically assigned by repository role:

| Repository Role | Capabilities |
| --- | --- |
| Admin | Create packages and manage/delete packages |
| Write | Publish and manage versions per supported permissions |
| Read | Consume/pull/install packages |

Before publishing:

1. Check the plan and supported package types.
2. Create packages in the target workspace/repository.
3. Choose Private or Internal per policy.
4. Create API tokens with minimal required scopes.
5. Pass tokens via secret manager or secured variables.
6. Configure package managers to point to the target registry.
7. Publish each version and verify install/pull.

API tokens may require `read:package:bitbucket` and `write:package:bitbucket` corresponding to consume and publish actions. In Pipelines, `BITBUCKET_PACKAGES_USERNAME` and `BITBUCKET_PACKAGES_TOKEN` can be used per registry documentation.

### 10.3. Container Images

The Bitbucket Cloud container registry target uses hostname:

```text
crg.apkg.io
```

Example moving one tag:

```bash
docker pull registry-old.example.com/team/api:2.4.1

docker tag \
  registry-old.example.com/team/api:2.4.1 \
  crg.apkg.io/my-workspace/api:2.4.1

docker login crg.apkg.io

docker push crg.apkg.io/my-workspace/api:2.4.1
```

Repeat for each tag to preserve. Record digests before/after migration; do not compare tag names alone.

For multi-architecture images or OCI artifacts, use registry-aware tools like `skopeo`/`oras` only after verifying source and target compatibility. Bitbucket Cloud documentation notes the container registry does not yet have full OCI support; it enforces a 32 GB limit per layer and a 7-minute upload timeout. Therefore, test a representative image before bulk migration.

### 10.4. Maven Packages

The Bitbucket Cloud Maven registry uses endpoint:

```text
https://maven.apkg.io/<workspace-slug>
```

Create the Maven package first, configure credentials in `settings.xml` and `distributionManagement` in `pom.xml`, then publish:

```bash
mvn deploy
```

When transferring an already released artifact from an old registry, `mvn deploy:deploy-file` with its corresponding POM can publish each GAV/version. Ensure accuracy of:

- Group ID, artifact ID, version.
- `.pom` and dependency metadata.
- Sources/Javadoc artifacts if present.
- Signatures/checksums per organizational workflow.
- Snapshot metadata if snapshot releases are still required.

Do not republish a modified binary under the same coordinates/version if policy requires immutable releases.

### 10.5. npm Packages

The Bitbucket Cloud npm registry uses endpoint:

```text
https://npm.apkg.io/<workspace-slug>/
```

Create the target package, configure `.npmrc`/`publishConfig`, and authenticate with an API token. You can pull each version from the source registry as a tarball and publish to the destination:

```bash
npm pack @example/library@2.4.1 --registry="$SOURCE_NPM_REGISTRY"

npm publish example-library-2.4.1.tgz \
  --registry="https://npm.apkg.io/<workspace-slug>/"
```

Actual tarball filenames depend on package name/version. Repeat per version. Then inspect and recreate distribution tags:

```bash
npm dist-tag ls @example/library --registry="$SOURCE_NPM_REGISTRY"

npm dist-tag add @example/library@2.4.1 latest \
  --registry="https://npm.apkg.io/<workspace-slug>/"
```

Update `.npmrc`, scoped registries, and CI secrets. Never commit encoded tokens into repositories.

### 10.6. NuGet Packages

Bitbucket Cloud NuGet registry supports the NuGet CLI per current documentation. Create the package at the target and configure the source in `nuget.config`, then push the `.nupkg` file:

The registry endpoint takes the form `https://nuget.apkg.io/<workspace-slug>/index.json`; use the exact URL shown in your workspace's NuGet configuration instructions.

```bash
dotnet nuget push ./Example.Library.2.4.1.nupkg \
  --api-key "$BB_PACKAGES_TOKEN" \
  --source bitbucket
```

Preserve `.snupkg` symbol packages if workflows use them. Verify version, package metadata, dependencies, and restore on an agent with no stale cache.

### 10.7. PyPI Packages

The Bitbucket Cloud PyPI registry uses endpoint:

```text
https://pypi.apkg.io/<workspace-slug>
```

Create the package first, configure `.pypirc` with credentials, and publish distributions:

```bash
twine upload --repository bitbucket dist/*
```

Ensure `dist/` holds the proper source distribution (`.tar.gz`) and wheel (`.whl`) for each version. Test installation in a clean virtual environment pointing to the target index URL; do not let `pip` silently pull from public PyPI when a private package has not migrated yet.

### 10.8. Post-Migration Package Verification

- [ ] Package names/namespaces are accurate.
- [ ] All actively used versions are present.
- [ ] Container tags point to expected digests.
- [ ] Maven POMs and dependency metadata are accurate.
- [ ] npm dist-tags are restored.
- [ ] NuGet restore succeeds.
- [ ] PyPI installs cleanly in a fresh environment.
- [ ] Signatures/checksums/provenance are preserved or have a reissue plan.
- [ ] Private/Internal visibility is accurate.
- [ ] Consumers have Read; publishers have Write.
- [ ] Pipelines can publish/consume with new tokens.
- [ ] No build/deploy jobs still point unexpectedly to the old registry.

## 11. Update Pipelines and Consumers

Once data exists at the target, migration is still incomplete if pipelines and developer workstations keep accessing the old source.

Check and update:

- `bitbucket-pipelines.yml`, Jenkinsfiles, Bamboo Specs, and build scripts.
- Git submodule URLs and clone URLs.
- Git LFS endpoints.
- `.npmrc`, `.yarnrc.yml`, `settings.xml`, `gradle.properties`, `nuget.config`, `.pypirc`, `pip.conf`.
- Docker image names, Helm chart values, and Kubernetes manifests.
- Artifact download URLs in release scripts.
- Repository variables, deployment variables, and secured variables.
- Webhooks, access tokens, deploy keys, and service accounts.
- READMEs, wikis, runbooks, release notes, and links inside pull request templates.

Do not delete the source immediately after pushing. Keep the source read-only during the verification period per the cutover plan; revoke old credentials once all consumers are confirmed on the target.

## 12. Overall Cutover Process

### Phase A — Preparation

1. Finalize inventory and manifests.
2. Classify data per the table in section 2.
3. Choose the Data Center Migration or BCMA route.
4. Review the pre-migration report.
5. Prepare destination repositories, wikis, Downloads, and package registries.
6. Check quotas/plans, permissions, and token scopes.
7. Run a trial migration on a representative repository.

### Phase B — Data Seeding

1. Transfer Git repositories/PRs with the primary route tool.
2. Transfer LFS objects with the Git LFS client.
3. Clone/push wikis or migrate to the new documentation system.
4. Export/upload Downloads and build artifacts.
5. Republish package versions with package-specific clients.
6. Retain manifests/checksums and migration logs.

### Phase C — Freeze and Catch-Up

1. Announce write freeze at source.
2. Pause package/release publish pipelines if needed.
3. Confirm no further commits/tags or LFS objects arrive.
4. Run incremental transfers for data generated during seeding.
5. Reconcile final inventory.

### Phase D — Verification

1. Clone target from a clean workstation/agent.
2. Check out branches containing LFS.
3. Open wikis; check pages and files.
4. Download Downloads and verify checksums.
5. Install packages from target.
6. Run representative builds/tests/deployments.
7. Verify permissions and visibility.
8. Inspect logs, API errors, registry errors, and audit events.

### Phase E — Cutover

1. Update clone URLs, package endpoints, and artifact URLs.
2. Enable publish/consume pipelines at target.
3. Open user access by group.
4. Keep source read-only for the approved duration.
5. Monitor clone, LFS, download, and package restore errors.
6. Revoke old tokens/keys upon completion.
7. Archive manifests, checksums, warnings, sign-offs, and rollback evidence.

## 13. Verify Integrity and Usability

A successful migration must be verified at two levels:

**Storage level:** data exists at target and matches manifests/checksums.

**User level:** developers, reviewers, build agents, and deployments can consume data using new credentials and URLs.

| Data Type | Minimum Verification |
| --- | --- |
| Git | Branches, tags, commits, and clone/push |
| LFS | Pointers/OIDs, object counts, file hashes, multi-branch checkouts |
| Wiki | Page counts, commit history, images, TOC, links, and permissions |
| PR attachments | Open key attachments, verify cross-repository links |
| Downloads | File counts, filenames, sizes, checksums, download via Read user |
| Container | Tags, manifests/digests, pull from clean agent |
| Maven | GAV, POM, dependency resolution, and signatures |
| npm | Packages/versions, dist-tags, and `npm install` |
| NuGet | Packages/versions and `dotnet restore` |
| PyPI | Wheels/sdists and install in clean virtual environment |
| Pipeline | Build, publish, consume, and deploy with new tokens |

Do not test solely with an admin account. Use at least one Read-only account, one publisher, and one build agent to verify actual permissions.

## 14. Troubleshooting

| Symptom | Possible Cause | Investigation/Resolution |
| --- | --- | --- |
| Repository has pointers but LFS files fail to download | LFS objects not pushed | Run `git lfs fetch --all` on source clone and `git lfs push --all` to target |
| LFS returns 403 | Token/user lacks permission | Verify read/write rights on both source and target |
| LFS returns 404 | Object missing at target or wrong URL | Compare OIDs, endpoints, and LFS configs |
| Only default branch downloads LFS | Other branches not fetched/pushed | Check each branch/tag and use a full clone |
| Wiki clone succeeded but target is empty | Wiki repository not pushed | Check remote and `git push` |
| Wiki push returns 403 | Wiki disabled or user lacks permission | Check Cloud workspace type and wiki permissions |
| Wiki target changed unexpectedly | Ran mirror push onto remote with existing data | Stop, restore backup, and mirror only onto an empty target |
| Wiki page opens with broken images | Relative assets/links not moved | Check files inside wiki repo and link paths |
| Downloads API returns 401 | Wrong/expired token | Issue new token with read/write repository scopes |
| Downloads API returns 403 | Missing repository permissions | Grant minimal access to migration account |
| Downloads missing files | Read first page only | Follow `next` to process full pagination |
| Downloads file overwritten | Duplicate filename | Check manifest and use versioned/build-specific filenames |
| Downloads upload succeeded but checksum mismatches | Wrong file uploaded or file altered | Re-download from target, compare SHA-256 with manifest |
| Pipeline artifact disappeared | Artifact expired past retention | Move release assets to Downloads/object storage/package registry |
| Container push times out | Layer too large or upload exceeded timeout | Check registry limits, shrink layers/pick suitable registry |
| Container tag matches but digest differs | Manifest/image from different arch or build | Compare digests; do not rely solely on tags |
| Maven dependency fails to resolve | Bad POM/repository URL/credentials | Check `settings.xml`, GAV, and target registry |
| npm publish reports version already exists | Version already present at target | Compare checksums; avoid uncontrolled overwrites of released versions |
| NuGet restore 401/403 | `nuget.config` missing token or wrong source | Check source URL, API key, and Read permission |
| PyPI install pulls wrong public package | Index config does not prioritize target | Use explicit index URL, verify package name/version |
| Package visible but publish fails | Only Read/internal access | Grant Write to publisher and confirm package exists |
| BCMA finished but wiki/Downloads absent | Data outside BCMA scope | Run corresponding separate transfer steps |
| Data Center import shows warnings | User mismatch, conflicts, or unsupported data | Read import messages, fix mapping, and resolve each warning |

## 15. Security and Change Control

- Use a dedicated service account for migration.
- Grant only source read and target write for assets being transferred.
- Set token expiry; store in secret manager or secured variables.
- Never place tokens inside committed `.npmrc`, `.pypirc`, `settings.xml`, or `nuget.config`.
- Never upload artifacts containing secrets, private keys, or unauthorized personal data.
- Verify package visibility before publishing.
- Protect signed artifacts; if republishing is required, preserve signatures/provenance or generate new release evidence.
- Do not delete source LFS stores, wikis, or registries before finishing the restore/rollback window.
- Record operator, timestamp, source/target, command versions, manifests, warnings, and sign-offs.
- Post-cutover, rotate/revoke old tokens and inspect audit logs.

## 16. Hands-On Exercises

### Exercise A — Build an Inventory

Create a manifest for a sample repository containing:

- 3 branches.
- 2 tags.
- LFS objects on `main` and a release branch.
- Wiki with an attached image.
- 2 distribution files.
- One npm or Maven package.

Record source URLs, target URLs, sizes, versions, checksums, and accountable owners.

### Exercise B — Migrate LFS

1. Create a source repository with at least one LFS file.
2. Push LFS files on `main` and another branch.
3. Full-clone the repository on the migration host.
4. Run `git lfs fetch --all`.
5. Create an empty target repository or use a BCMA-migrated target.
6. Run `git lfs push --all target`.
7. Clone the target on a clean machine.
8. Check out every branch and verify files.

**Passing condition:** all required LFS files download cleanly with matching checksums.

### Exercise C — Migrate Wiki

1. Create a wiki with a Home page, a subpage, and an image.
2. Clone the wiki using the URL shown in Bitbucket.
3. Run `git fsck --full`.
4. Push to an empty target wiki.
5. Open the target and verify history, images, links, and TOC.

**Passing condition:** content and history are accessible; no critical links are broken.

### Exercise D — Migrate Downloads

1. Create two release files with different versions.
2. Record SHA-256 and sizes.
3. Use REST API to list Downloads.
4. Download to the migration host.
5. Upload to target Downloads.
6. Re-download using a Read account.
7. Compare checksums and filenames.

**Passing condition:** file counts, sizes, and SHA-256 match; old files are not overwritten.

### Exercise E — Migrate Packages

Choose one of npm, Maven, NuGet, or PyPI:

1. Create a package in the source registry.
2. Publish two versions.
3. Create the corresponding package in Bitbucket Cloud.
4. Publish each version via the package manager.
5. Point the client to the target.
6. Install the package in a clean environment.
7. Check permissions and token expiry.

**Passing condition:** consumer downloads the right versions from target without relying on caches or the old source registry.

### Exercise F — Cutover Rehearsal

Write a runbook containing:

- Freeze time and owner.
- Data Center Migration/BCMA job ID.
- LFS clone and fetch/push records.
- Wiki source/target URLs.
- Downloads manifest.
- Package version/digest manifest.
- Consumer URL changes.
- Validation evidence.
- Rollback trigger and approver.

Run a dry run in a test environment before applying to production.

## 17. Self-Assessment Questions

1. Why does `git clone` not automatically transfer LFS binaries?
2. What information does an LFS pointer contain?
3. What do `git lfs fetch --all` and `git lfs push --all` do?
4. Why must branches outside `main` be inspected?
5. Does the Data Center Migration tool transfer LFS objects?
6. When do you use the Data Center Migration REST API?
7. When should BCMA be used?
8. Why must the pre-migration report be reviewed?
9. Why is a wiki treated as a separate repository?
10. Can wikis be used in every type of Bitbucket Cloud workspace?
11. Why does `git push --mirror` require an empty target?
12. Are pull request attachments the same as repository Downloads?
13. What are the main operations of the Bitbucket Cloud Downloads API?
14. Why must pagination be handled when listing Downloads?
15. What happens if uploading an artifact with an existing filename?
16. How do pipeline artifacts differ from release Downloads?
17. Why should packages not be treated like Git attachments?
18. Which package types are listed in current Bitbucket Cloud documentation?
19. Why must POMs, package metadata, signatures, and digests be preserved?
20. Why should blob directories not be copied directly from one registry to another?
21. How do private and internal packages differ?
22. Which tokens are needed to publish and consume packages?
23. How do you verify a container tag has not been repointed to a different digest?
24. Why should installation be tested from a clean environment?
25. Which URLs must be updated in pipelines after cutover?
26. When can an external registry be retained instead of moving packages?
27. Why should the source not be deleted immediately when a migration job reports completion?
28. What evidence belongs in an acceptance record?

**Passing criteria:** Learners distinguish asset types; pick the right tool per route; migrate and verify LFS, wikis, Downloads, and packages; update consumers/pipelines; secure tokens; and complete a cutover/rollback runbook.

## 18. Production Acceptance Checklist

### Migration Route

- [ ] Clearly identified Data Center-to-Data Center vs. Data Center-to-Cloud.
- [ ] Used the proper Data Center Migration tool or BCMA.
- [ ] Saved pre-migration report, export/import jobs, and messages.
- [ ] Resolved or intentionally accepted warnings/errors.

### LFS and Wiki

- [ ] Full clone or clone matching required history scope.
- [ ] Fetched/pushed LFS objects.
- [ ] Verified branches/tags with LFS.
- [ ] Cloned/pushed wiki separately or migrated to a docs platform.
- [ ] Verified page history, images, links, and permissions.

### Downloads and Packages

- [ ] Downloads inventory includes all files and pagination.
- [ ] Re-downloaded files and verified matching checksums.
- [ ] No unintended filename collisions/overwrites.
- [ ] Moved CI artifacts out of short-retention storage if needed.
- [ ] Package names/versions/digests complete.
- [ ] Maven/npm/NuGet/PyPI/container pull/install succeeds.
- [ ] Package visibility and repository permissions accurate.

### Cutover and Security

- [ ] Pipelines and consumers point to target URLs.
- [ ] Secured variables/tokens updated.
- [ ] No tokens in Git/logs.
- [ ] Source kept read-only during rollback window.
- [ ] Checksum manifests, migration logs, and sign-offs saved.
- [ ] Old tokens revoked post-cutover.

## 19. Official References

- [Export and import projects and repositories — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/export-and-import-projects-and-repositories-957497834.html)
- [LFS Migration — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/lfs-migration-957497837.html)
- [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/)
- [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/)
- [Use the Bitbucket Cloud Migration Assistant to migrate](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [Create or edit a wiki page — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/)
- [Set up and use packages — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Working with the container registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-container-registry/)
- [Working with the Apache Maven registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-apache-maven-registry/)
- [Working with the npm registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-npm-registry/)
- [Working with the NuGet registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-nuget-registry/)
- [Working with the PyPI registry](https://support.atlassian.com/bitbucket-cloud/docs/working-with-the-pypi-registry/)
- [Bitbucket Cloud Downloads REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-downloads/)
- [Deploy build artifacts to Bitbucket Downloads](https://support.atlassian.com/bitbucket-cloud/docs/deploy-build-artifacts-to-bitbucket-downloads/)
- [Current limitations for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/)
- [Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)

**Key Takeaway:** Git, LFS, wikis, Downloads, CI artifacts, and package registries are separate data categories. Use Data Center Migration/BCMA for the repository metadata they support; use the Git LFS client for LFS binaries; clone/push wikis separately; use REST API for Cloud Downloads; and use package managers or registry vendor tools for packages. Sign off acceptance only when target data has accurate checksums/digests, proper permissions, and developers/build agents can download, install, build, or deploy from the target without unplanned dependencies on the old source.
