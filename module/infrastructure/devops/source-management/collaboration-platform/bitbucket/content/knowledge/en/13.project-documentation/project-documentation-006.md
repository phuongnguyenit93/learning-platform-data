# Managing Distributable Files in the Bitbucket Downloads Section

## Learning Objectives

After this lesson, learners will be able to:

1. Explain Bitbucket Cloud's **Downloads** area and distinguish uploaded files from repository source archives, Git LFS, Pipelines artifacts, and package registries.
2. Prepare distributable files with **versioned names**, platform details, **commit SHA**, checksums, and usage docs so recipients download the exact right build.
3. Locate Downloads in a repository, download files, verify integrity, and upload or delete only when permissions and service plan allow.
4. Use **Bitbucket REST API 2.0** to list, multipart-upload, fetch via redirect, and delete a specific artifact.
5. Design Bitbucket Pipelines to publish built files to Downloads, distinguishing publishing from temporary build or deployment artifacts.
6. Recognize security risks, **same-filename overwrites**, Free plan limits, size/quota constraints, and lifecycle governance.
7. Maintain a release record sufficient to trace **PR → commit → build → distributable file → usage or deployment**.

This lesson belongs to the **Project Documentation** chapter of the **COLLABORATION_BITBUCKET** module. Collaborating on Bitbucket involves more than Git repository code, branches, pull requests, and code reviews: teams also share test binaries, installation packages, release docs, and sample datasets for QA and operations. Paired with merge checks, Bitbucket Pipelines, webhooks, runners, and security policies, file distribution needs the same verifiability as a code change.

> **Scope:** Guidance targets **Bitbucket Cloud** and does not automatically match Bitbucket Data Center identically. Notably, Atlassian **restricted Downloads on Free workspaces starting May 29, 2025**. Never assume everyone sees the upload button or can use the API. Repository names, files, SHAs, pipelines, and outputs in this lesson are **hypothetical examples**; operate only in authorized environments.

## 1. What Is Downloads?

**Downloads** is a section of a **repository** that can host distributable files and download links. In supported workspaces and repositories, users with appropriate permissions can publish packaged files, for example:

- `checkout-cli-v1.4.2-linux-amd64.tar.gz`: CLI tool for QA.
- `checkout-cli-v1.4.2-windows-amd64.zip`: Windows build.
- `api-contract-v2.1.0.zip`: API release documentation bundle.
- `sample-fixtures-v1.3.0.zip`: **non-sensitive** dataset for testing.
- `checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256`: checksum to verify the download.

Uploads in Downloads **are not Git commits**. They do not live on branches, do not appear as modified Source files in pull requests, and have no commit history like `git log`. This is a critical distinction: uploading a new file **does not automatically trigger code review**.

### 1.1. File Storage Mechanisms Often Confused

| Mechanism | Primary use case | Git-versioned? | Key note |
| --- | --- | --- | --- |
| **Source (Git)** | Code, text docs, config files | Yes, via commits | Should not hold large release binaries. |
| **Source archive ZIP** | Fetch source at a branch/tag/SHA | Generated from Git snapshot | Not a file uploaded into Downloads. |
| **Repository Downloads** | Distribute binaries, ZIPs, packaged guides | **No**, for uploaded files | Use versioned names/checksums and a separate release record. |
| **Git LFS** | Large files tracked alongside Git | Git tracks pointers | Has its own storage policy/quota. |
| **Pipelines artifacts** | Output passed between steps or run output | Not automatically committed | Does not automatically appear in Downloads. |
| **Package/container registry** | Dependency packages, container images | Versioned by registry | Usually better suited for large-scale packages/deployments. |
| **Object storage/artifact repository** | Large files, broad distribution, retention governance | Platform-dependent | Can support immutability, signed URLs, and provenance. |

### 1.2. Distinguishing Source Archives from Uploaded Files

The Downloads page can include links to download a **ZIP of the repository's source code** at a given commit. Atlassian documentation clearly notes: the **List download artifacts** REST endpoint lists **only uploaded files**, not auto-generated source ZIP links.

Hypothetical URL examples:

```text
Source archive by commit:
https://bitbucket.org/acme-lab/checkout-api/get/<commit-sha>.zip

Team-uploaded file:
https://api.bitbucket.org/2.0/repositories/acme-lab/checkout-api/downloads/checkout-cli-v1.4.2-linux-amd64.tar.gz
```

If the list API returns empty while the Downloads page still shows source ZIP links, there is **no contradiction**. Clarify whether the user wants **source code** or a **compiled distribution package**.

### 1.3. Role of Downloads in a DevOps Workflow

```mermaid
flowchart TD
    A["Developer: source branch"] --> B["Pull request, code review,<br/>merge checks"]
    B --> C["Commit/tag finalized"]
    C --> D["Pipelines: test, build,<br/>scan, package"]
    D --> E["Attach version/SHA,<br/>checksum, and manifest"]
    E --> F["Publish to Downloads<br/>if supported"]
    F --> G["Re-download and verify SHA-256"]
    G --> H["Share permissioned link<br/>and log release record"]
    H --> I["Monitor, retain, or delete<br/>per policy"]
```

This diagram illustrates **a recommended organizational workflow**, not something Bitbucket completes automatically just by uploading a file.

## 2. Checking Plan, Permissions, and Limits Before Starting

### 2.1. Downloads on Bitbucket Cloud Free

Atlassian announced in 2025 that **Free** workspaces would no longer be able to use Downloads to upload and host supplementary files as before, with enforcement taking effect on **May 29, 2025**. Therefore:

1. Open **Workspace settings → Plan details** or the corresponding plan view.
2. Identify whether the workspace is **Free**, **Standard**, or **Premium**.
3. If Free, **do not assume Downloads is accessible/writable**; pick an authorized paid environment or an alternative artifact repository per team policy.
4. Never switch to the REST API, another account, or a fork to bypass plan limits.
5. Whenever a workspace changes plans, re-verify visibility of existing files and upload behavior in the live environment.

This is a prime example of why release documentation should state **product scope and usage preconditions**, not just describe where a UI button sits.

### 2.2. Different Size Limits

Atlassian's documentation on repository and file size limits notes:

| Limit type | Published figure to watch | Do not confuse with |
| --- | --- | --- |
| **Single file upload** | No larger than **1 GB/file** per referenced limits page | Source archive download limit. |
| **Source archive ZIP download** | **2 GB** threshold for auto-generated archives | Binaries uploaded to Downloads. |
| **Git repository size** | Separate Git repo size policies apply | Downloads storage or Git LFS. |
| **Git LFS** | Storage/billing per service plan | Files uploaded to Downloads. |

Limits and enforcement can change by plan. Uploads near the threshold may fail due to timeouts. For large binaries or high download volume, use dedicated storage/distribution services rather than treating Downloads as a CDN or sole backup store.

### 2.3. Repository Permissions and API Scopes

| Action | Requirement |
| --- | --- |
| View/download file in a private repository | Repo Read permission and valid authentication. |
| Upload to Downloads | Repo Write permission and token with write scope when using API. |
| Delete file | Write permission plus **deletion authorization** per retention policy. |
| Configure tokens/CI or grant permissions | Appropriate administrator, not any file reader. |

Bitbucket Cloud REST API specifies these scopes:

- **List/download:** OAuth/Connect `repository`; Atlassian API token `read:repository:bitbucket`.
- **Upload/delete:** OAuth/Connect `repository:write`; Atlassian API token `write:repository:bitbucket`.

Write scope does not always automatically grant read scope for scoped API tokens. Account permissions, token scopes, and plan limits must all align. Holding a private file URL **never grants permission** to view code or download files.

## 3. Designing Filenames and Release Metadata

A name like `release.zip` tells users nothing about which build it is. **Immutable versioned naming** is vital because the Downloads REST API explicitly warns: **uploading a duplicate filename replaces the existing file**, without creating a new Git-style revision.

### 3.1. Naming Formula

```text
<product>-<version>-<platform>-<arch>.<extension>
```

Examples:

```text
checkout-cli-v1.4.2-linux-amd64.tar.gz
checkout-cli-v1.4.2-windows-amd64.zip
checkout-cli-v1.4.2-darwin-arm64.tar.gz
checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
checkout-cli-v1.4.2-manifest.json
checkout-cli-v1.4.2-release-notes.md
```

Atlassian advises safe filename characters consist of **alphanumerics**, `-`, `_`, and `.`; some special characters may be stripped or normalized on upload. Avoid spaces, `/`, `?`, `#`, or unpredictable shell characters.

If no formal semantic version exists yet, use:

```text
checkout-cli-build-213-a13f4c9-linux-amd64.tar.gz
```

**Never use `latest.zip` as the sole canonical artifact.** If a "latest" alias exists, track clearly which versioned artifact it points to; never break release reproducibility with mutable filenames.

### 3.2. Same-Name Overwrite Risk

```text
T1: upload checkout-cli-v1.4.2-linux-amd64.tar.gz (checksum AAA...)
T2: upload same name with different content        (checksum BBB...)
```

After T2, the URL looks identical while the bytes have changed. This creates no Git commit to `git checkout` back to the old file. QA and operators can unknowingly run two different binaries under the same version name.

**Recommended rule:** Never re-upload under a published release's filename. If a bug is found, cut `v1.4.3` or a new build ID, document the replacement reason, and publish a new checksum.

### 3.3. Manifest and Release Record

| Field | Hypothetical example | Purpose |
| --- | --- | --- |
| Product/version | `checkout-cli / v1.4.2` | Logical release. |
| Platform/arch | `linux/amd64` | Compatibility. |
| Repository | `acme-lab/checkout-api` | Source origin. |
| Commit SHA | Full built SHA | Revision identification. |
| Git tag | `v1.4.2` | Release marker if tags are used. |
| Pipeline run | Run link/ID | Verifies test/build job produced the file. |
| Artifact filename | Versioned name | Links to Downloads. |
| SHA-256 | 64-character hex hash | Detects byte mismatches. |
| Publisher/owner | Release maintainer or CI identity | Accountable contact. |
| Published timestamp | UTC | Release audit trail. |
| Test/scan | Specific run results | Quality verification scope. |
| Retention | Policy and retention window | Lifecycle management. |

Illustrative JSON manifest:

```json
{
  "product": "checkout-cli",
  "version": "v1.4.2",
  "repository": "acme-lab/checkout-api",
  "commit": "<FULL_SHA_FROM_PIPELINE>",
  "pipeline_run": "<LINK_TO_REAL_RUN>",
  "file": "checkout-cli-v1.4.2-linux-amd64.tar.gz",
  "sha256": "<REAL_SHA256_HASH>",
  "status": "example-only"
}
```

**Never publish placeholders verbatim** as real data. Self-authored metadata **does not equal a digital signature**. For higher supply-chain assurance, use signatures/attestations or an artifact repository with provenance per organizational policy.

## 4. Preparing Files and Checking Integrity

### 4.1. Pre-Upload Steps

1. Identify source repository, commit/tag, and reviewed PR.
2. Use artifacts only from controlled builds—never ship random binaries compiled on a personal machine as official releases.
3. Run required checks: tests, dependency scans, secret scans, license checks.
4. Inspect archive contents and exclude `.env`, private keys, customer data, and sensitive logs.
5. Apply clear version/platform names; check existing Downloads to avoid overwriting.
6. Generate checksums and a manifest tied to the SHA/build.
7. Document usage/extraction steps, OS limits, and support contacts.
8. Obtain release approval if required by the organization.

### 4.2. Computing SHA-256

On Linux or Git Bash:

```bash
sha256sum checkout-cli-v1.4.2-linux-amd64.tar.gz \
  > checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256

sha256sum -c checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
```

On macOS you can use `shasum -a 256`; `sha256sum` is not preinstalled on all macOS versions. On Windows PowerShell:

```powershell
Get-FileHash -LiteralPath ".\checkout-cli-v1.4.2-windows-amd64.zip" -Algorithm SHA256
```

Compare the downloaded file's hash against a hash published through a **trusted channel**. If an attacker swaps both the binary and the checksum together, the hashes can still "match"; SHA-256 detects byte corruption/tampering relative to a known-good hash, not publisher identity or signatures by itself.

### 4.3. Sample Distribution README

```markdown
# Checkout CLI v1.4.2

- Purpose: validate order CSV data in test environments.
- Platform: Linux x86-64.
- Repository: acme-lab/checkout-api; commit: [real SHA].
- File: checkout-cli-v1.4.2-linux-amd64.tar.gz
- Checksum: checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
- Build: [real pipeline run link].
- Usage: extract, run --help, use non-sensitive sample data.
- Limitations: do not use in production without approval.
- Owner: Checkout team; report bugs via Jira/project support.
```

This is a template to customize for real releases, not a verified release artifact.

## 5. Managing Files via the Bitbucket Cloud UI

### 5.1. Finding and Downloading Files

1. Log into Bitbucket and open the target **workspace and repository**.
2. Select **Downloads** in repository navigation if permitted by UI/service plan.
3. Distinguish **source ZIP** from **uploaded files**.
4. Verify filename, version, size, and file type before downloading.
5. Download into a safe directory; never open/execute unverified binaries.
6. Download the matching checksum file (if provided) and compare SHA-256.
7. Cross-check release notes, commit SHA, and pipeline run; never trust the filename alone.

If Downloads is missing, check **Free plan and permissions** before asking "who deleted the files."

### 5.2. Manual Upload When UI Supports It

In an authorized sandbox or repository:

1. Confirm repository **Write** permission and that the plan supports Downloads.
2. Open Downloads; locate **Add files/Upload** or equivalent action.
3. Check the existing list; **never upload a filename matching an already-published release**.
4. Select the packaged file and verify its checksum.
5. Confirm upload in the UI and verify the file appears with the exact name.
6. Download a fresh copy and compare its hash against the pre-upload file.
7. Update the release record with version, SHA, publisher, and timestamp.

Menu labels can vary across versions. Missing Add files usually indicates **missing permissions or plan limits**, not Bitbucket blocking specific file types.

### 5.3. Sharing with Proper Permissions

Example artifact download endpoint:

```text
https://api.bitbucket.org/2.0/repositories/acme-lab/checkout-api/downloads/checkout-cli-v1.4.2-linux-amd64.tar.gz
```

Private repositories still require valid authentication. Never paste temporary credentialed redirect URLs into public tickets, never share API tokens, and never flip an entire repository to public just to share one binary. For broad external distribution, use an approved artifact repository or properly permissioned distribution channel.

## 6. Downloads REST API: List, Upload, Download, and Delete

Bitbucket Cloud REST API 2.0 provides four operations:

| Action | Method | Relative path | Typical success response |
| --- | --- | --- | --- |
| List uploaded artifacts | `GET` | `/repositories/{workspace}/{repo_slug}/downloads` | `200 OK`, paginated JSON. |
| Upload artifact | `POST` | `/repositories/{workspace}/{repo_slug}/downloads` | `201 Created`, `files` form field. |
| Download a file | `GET` | `/repositories/{workspace}/{repo_slug}/downloads/{filename}` | `302` redirect to file contents. |
| Delete a file | `DELETE` | `/repositories/{workspace}/{repo_slug}/downloads/{filename}` | `204 No Content`. |

The examples below use **Bash/Git Bash**, hypothetical repository `acme-lab/checkout-api`, and a token environment variable **loaded from a valid secret source**. Never copy real tokens into guides or shell history.

### 6.1. Preparing URL and Authentication Method

```bash
export DOWNLOADS_API="https://api.bitbucket.org/2.0/repositories/acme-lab/checkout-api/downloads"
# BITBUCKET_ACCESS_TOKEN must be a valid Bearer access token with required scopes.
```

With a **Bearer-capable repository/workspace access token**, requests can use the header:

```bash
curl -fsSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}"
```

With **scoped Atlassian API tokens**, Atlassian guidance uses **Basic auth with account email + token**; do not assume every token type accepts Bearer. Authentication style and scopes must match the exact token type issued by your organization. All `curl` commands below are syntax references only, not meant to be executed verbatim here.

### 6.2. Listing Uploaded Files

```bash
curl -fsSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}"
```

The response is **paginated** JSON. Follow the `next` field if present to fetch remaining pages; the first page may not list all files. **Auto-generated source archive ZIPs do not appear in this list**.

If `jq` is installed:

```bash
curl -fsSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}" |
  jq '.values[] | {name, size, created_on}'
```

Displayed fields depend on the live API schema/response; in automation, validate payload structure before accessing nested fields.

### 6.3. Multipart Upload

When the filename does not yet exist and the actor is authorized:

```bash
test -f "checkout-cli-v1.4.2-linux-amd64.tar.gz"

curl -fsS -X POST \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -F "files=@checkout-cli-v1.4.2-linux-amd64.tar.gz" \
  "${DOWNLOADS_API}"
```

Upload the accompanying checksum:

```bash
curl -fsS -X POST \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -F "files=@checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256" \
  "${DOWNLOADS_API}"
```

The API accepts **multipart/form-data** with one or more `files` fields. **Duplicate filenames replace the existing file**: do not blindly "retry" a POST against a release repository without checking whether the file already exists.

### 6.4. Downloading a File and Verifying Hash

```bash
curl -fSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -o "checkout-cli-v1.4.2-linux-amd64.tar.gz" \
  "${DOWNLOADS_API}/checkout-cli-v1.4.2-linux-amd64.tar.gz"

curl -fSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -o "checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256" \
  "${DOWNLOADS_API}/checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256"

sha256sum -c "checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256"
```

`-L` follows the HTTP **302 redirect** to the file payload; `-f` tells curl to fail on HTTP error responses rather than silently saving an HTML error page as a binary. Always verify actual file size/hash after download.

### 6.5. Deleting an Approved Artifact

**DELETE has real consequences**: use only on sandbox files or files approved for deletion by the release owner; never run against other repositories.

```bash
# ILLUSTRATIVE ONLY — replace with a sandbox filename approved for deletion.
curl -fsS -X DELETE \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}/checkout-cli-demo-obsolete.zip"
```

On success, the API returns `204 No Content`. Deleting a Downloads file **is not `git rm`**, nor does it recall copies users already downloaded. Never bulk-delete without checking retention, release notes, and backups.

### 6.6. PowerShell and Token Handling

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. Use `curl.exe` if running curl syntax from examples; environment variables use `$env:BITBUCKET_ACCESS_TOKEN` rather than `${BITBUCKET_ACCESS_TOKEN}`. Never place tokens in URLs or `echo` tokens to console output.

To use an **Atlassian API token** as shown in Pipelines upload docs, you can pass `--user "${ATLASSIAN_ACCOUNT_EMAIL}:${ATLASSIAN_API_TOKEN}"` inside a secured CI environment. That flag can expose secrets in process lists or debug logs; prefer organization-approved secret mechanisms/pipes, minimize shell logging, and never enable `set -x`.

## 7. Verifying Distributable Files After Operations

After uploading via UI or API, perform these checks:

1. List the right workspace/repo and confirm the filename appears in Downloads.
2. Verify the filename had no special characters altered.
3. Download a fresh copy from the Downloads endpoint instead of reading only the author's local build.
4. Compare SHA-256 between the approved original file and the downloaded file.
5. Test opening/extracting in a safe environment; save logs containing no sensitive data.
6. Verify release metadata: commit SHA, pipeline run, owner, timestamp.
7. Update the README/release record so recipients know how to fetch the version.

**A successful upload message does not mean the file was tested.** Conversely, a matching checksum does not prove the pipeline that built it ran the required tests.

## 8. Automating Publishing from Bitbucket Pipelines

### 8.1. Why Is a Dedicated Publish Step Needed?

In Bitbucket Pipelines, `artifacts:` is used to pass outputs between build steps or retain a run's outputs. **This does not automatically place those files into repository Downloads.**

Example:

```yaml
pipelines:
  default:
    - step:
        name: Build test package
        script:
          - mkdir -p dist
          - echo "demo artifact" > dist/demo.txt
        artifacts:
          - dist/**
```

This example produces a **Pipelines artifact**, with no POST to Downloads. To publish `dist/demo.txt` to Downloads, you need an **upload pipe or dedicated REST API call** with appropriate repository write permissions.

### 8.2. Configuring Tokens and Secret Variables

Atlassian documentation describes creating a **scoped Atlassian API token** and adding these variables to **Pipelines repository variables** or the right deployment scope:

```text
ATLASSIAN_ACCOUNT_EMAIL = email of the account authorized to publish artifacts
ATLASSIAN_API_TOKEN     = token with write scope, marked as a secured variable
```

Rules:

1. Token must have `write:repository:bitbucket` and write permission on the **target repo**.
2. Never hardcode tokens in `bitbucket-pipelines.yml`.
3. Avoid printing tokens in output, PR comments, test reports, or debug logs.
4. Assign ownership for creating, rotating, revoking tokens, and handling leaks.
5. When running on self-hosted runners, restrict network, identity, and secret access.
6. Never expose release credentials to untrusted branches or forked PRs disallowed by policy.

### 8.3. Atlassian Upload Pipe

Atlassian provides **`atlassian/bitbucket-upload-file`** for Pipelines. Illustrative example using Go and a custom pipeline (triggered per release procedure):

```yaml
image: golang:1.25.0

pipelines:
  custom:
    publish-checkout-cli:
      - step:
          name: Build and publish demo CLI
          script:
            - go test ./...
            - go build -o checkout-cli-v1.4.2-linux-amd64 ./cmd/checkout-cli
            - sha256sum checkout-cli-v1.4.2-linux-amd64 > checkout-cli-v1.4.2-linux-amd64.sha256
            - pipe: atlassian/bitbucket-upload-file:0.7.5
              variables:
                ATLASSIAN_ACCOUNT_EMAIL: $ATLASSIAN_ACCOUNT_EMAIL
                ATLASSIAN_API_TOKEN: $ATLASSIAN_API_TOKEN
                FILENAME: "checkout-cli-v1.4.2-linux-amd64"
            - pipe: atlassian/bitbucket-upload-file:0.7.5
              variables:
                ATLASSIAN_ACCOUNT_EMAIL: $ATLASSIAN_ACCOUNT_EMAIL
                ATLASSIAN_API_TOKEN: $ATLASSIAN_API_TOKEN
                FILENAME: "checkout-cli-v1.4.2-linux-amd64.sha256"
```

**Sample assumptions:** The repository contains a Go application at `./cmd/checkout-cli`, the build environment is properly configured, Pipelines is enabled, and the token has the right permissions. Pipe version `0.7.5` appeared in the referenced docs; when implementing, verify the currently supported version and pin a tested version. The binary is built on Linux; target OS/CPU compatibility and runtime dependencies must undergo separate QA.

Point for special care: **the sample hardcodes a fixed version filename for clarity**. Never rerun against real Downloads with the same release name `v1.4.2` if the file already exists. Each new build must have a distinct version/filename approved by the release owner.

### 8.4. Using `curl` from Pipelines

If a team does not use the pipe, Atlassian also documents multipart POST in build scripts. Example for a CI step with secured variables and curl:

```bash
UPLOAD_URL="https://api.bitbucket.org/2.0/repositories/${BITBUCKET_REPO_OWNER}/${BITBUCKET_REPO_SLUG}/downloads"

curl -fsS -X POST \
  --user "${ATLASSIAN_ACCOUNT_EMAIL}:${ATLASSIAN_API_TOKEN}" \
  --form "files=@checkout-cli-v1.4.2-linux-amd64" \
  "$UPLOAD_URL"
```

This uses **Basic auth with email + Atlassian API token** per the official example. Protect secret variables and avoid `set -x`; credentials can appear in process arguments in some environments. For stronger security guarantees, use the official pipe or an organization-controlled auth mechanism.

`BITBUCKET_REPO_OWNER` and `BITBUCKET_REPO_SLUG` are provided by Pipelines for the repository running the build in supported flows. If uploading to **another repo**, replace the URL with the target workspace/repository and grant explicit permissions; never assume a source token can write to the destination.

### 8.5. Pre-Publish Control Gates

| Gate | Evidence to verify |
| --- | --- |
| **Source** | Approved commit SHA/tag and branch, PR diff reviewed. |
| **Build** | Toolchain/version, pipeline run, logs, and mandatory tests/scans. |
| **Artifact** | Exact version name, target architecture, expected packaged contents. |
| **Secrets** | No tokens/PII inside files; CI variables secured. |
| **Overwrite protection** | Filename does not already exist in Downloads; release cannot run twice. |
| **Checksum** | Hash computed from the published artifact with a trusted hash record. |
| **Approval** | Release owner/rollout policy authorized release. |
| **Post-upload** | Re-downloaded file and verified hash before sharing links. |

If automation simply runs `GET list` then `POST`, a **race condition** remains possible if two pipelines upload the same filename concurrently. Strong immutability requires locking/coordination or an artifact registry supporting immutable tags/artifacts.

### 8.6. Uploading Does Not Equal Deploying

A file appearing in Downloads only means it sits on a distribution channel. It has **not yet been installed** on staging, production, or client machines. Real deployment requires dedicated jobs, environment permissions, explicit artifact selection, smoke test/health check results, and a release record. When webhooks trigger downstream steps after upload, consumers must verify events, enforce idempotency, and bind tightly to target environments.

## 9. Security, Access Control, and Supply Chain

### 9.1. Private Repositories Are Not Public Sharing Channels

For private repos:

- Recipients need valid **Read** permission; knowing a URL does not grant download rights.
- Never share someone else's token/SSH key/password to "unlock a link."
- Never turn a repository public just to distribute a single binary.
- Never paste temporary credentialed redirect URLs into public tickets.
- When distributing to partners or external parties, use an organization-approved distribution repository with proper access policies.

### 9.2. Inspecting Archive and Binary Contents

Before uploading, check:

1. Are there `.env` files, private keys, access tokens, or certs containing private key material?
2. Are there database dumps, logs with customer details, or unapproved internal data?
3. Are there dependencies/licenses forbidding redistribution?
4. Was the artifact built from the exact reviewed commit, free of out-of-band injected files?
5. Is there malware, vulnerable dependencies, or a binary swapped after scanning?
6. Are SBOMs, signatures, or provenance required to verify the publisher?

A ZIP file named like documentation can still contain secrets. **Never check only filename or file size.**

### 9.3. Write Access Can Replace Files Without a Commit

Because Downloads files sit outside Git history and **same-name uploads overwrite files**, an account with Downloads write access can alter distributed artifacts without opening a PR. Therefore:

- Restrict accounts/tokens holding publish permissions.
- Require approval/reconciliation before uploading official releases.
- Record release metadata, checksums, and job/actor identity.
- Monitor unexpected modifications to published files.
- Treat unauthorized overwrites as **supply-chain** risks, not simple UI mistakes.
- Use signatures, artifact attestations, or immutable registries when security requirements demand them.

### 9.4. Runners and Webhooks

If using **self-hosted runners**, audit runner network, filesystem, and credential permissions. A build job on a runner holding production rights should not use release tokens for arbitrary PRs. Webhook consumers must also verify sender authenticity, handle retries/idempotency, and never trust an event solely because it carries a valid-looking version/filename.

## 10. File Lifecycle and Retention Management

Downloads is not a full release-governance system. Teams should maintain minimal lifecycle states:

```mermaid
flowchart LR
    A["Prepared<br/>build + checksum"] --> B["Reviewed<br/>tests + approval"]
    B --> C["Published<br/>Downloads"]
    C --> D["Verified<br/>hash + smoke test"]
    D --> E["Distributed<br/>release record"]
    E --> F{"Still needed?"}
    F -- "Yes" --> G["Retained<br/>per policy"]
    G --> F
    F -- "No" --> H["Approve deletion and backup"]
    H --> I["Delete + log audit"]
```

### 10.1. Sample Retention Policy

| Artifact group | Recommended management |
| --- | --- |
| Temporary pre-review builds | Use Pipeline artifacts; do not publish to official Downloads. |
| Supported releases | Keep link/version/hash, assigned owner, and consumer list. |
| End-of-life releases | Announce deprecation and check consumers before deleting. |
| Security-impacted artifacts | Halt distribution, notify Security, rotate leaked secrets, preserve incident evidence. |
| QA sample data | Verify zero PII/restricted licenses; apply version and expiration dates. |
| Audit/rollback copies | Store in a registry guaranteeing retention per policy; never rely solely on a Downloads link. |

**Do not assume Atlassian retains files indefinitely or provides an undo button for old versions.** Retention periods and backups must follow organizational rules, plan terms, and live configuration.

### 10.2. Before Deleting a File

1. Identify exact workspace, repo, filename, **and checksum**.
2. Check whether READMEs, Jira, PRs, release notes, deployment systems, or customers reference that URL.
3. Confirm replacement artifacts and backup locations if policy requires archiving.
4. Obtain release owner approval and log the reason.
5. Delete the **exact filename** via authorized UI/API.
6. Verify the link is no longer accessible and update release documentation.
7. Notify affected consumers and record the action.

Deleting from Downloads does not recall copies already downloaded, nor does it replace token revocation or deployment rollback.

## 11. Case Study: Releasing the Checkout Testing Tool

### 11.1. Scenario

The Checkout team manages private repo `acme-lab/checkout-api`. QA needs to run `checkout-cli` `v1.4.2` on Linux x86-64 to validate orders without touching real production data. The service uses PR reviews and Bitbucket Pipelines.

**Release requirements:**

- File has clear version and platform.
- Includes SHA-256 and usage docs.
- Traces back to source code, commit/tag, and pipeline run.
- Contains no secrets or personal data.
- Does not overwrite `v1.4.1` currently used by another team.
- QA verifies the downloaded file before executing.

### 11.2. Recommended File Set

```text
checkout-cli-v1.4.2-linux-amd64.tar.gz
checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
checkout-cli-v1.4.2-manifest.json
checkout-cli-v1.4.2-release-notes.md
```

### 11.3. Execution Flow

1. Developer completes PR fixing the tool, reviewers verify diff/tests, and merge checks pass.
2. Release owner picks the official SHA/tag and sets version `v1.4.2`.
3. Pipeline builds, scans, packages, and computes the checksum from the actual release file.
4. Verify the version filename is not already published and verify the upload step's token scopes.
5. Once approved, upload the file bundle to Downloads in the right repo.
6. Download a fresh copy, verify the checksum, and smoke-test in a sandbox.
7. Update Jira/release notes with the link, SHA, run ID, checksum, and QA result.
8. Track consumers and release lifecycle.

### 11.4. Incident: v1.4.2 Overwrite

Another pipeline uploads a test binary with the exact same name `checkout-cli-v1.4.2-linux-amd64.tar.gz`. The URL stays the same, but the hash changes. The team must:

- **Halt sharing** the link so QA stops downloading an unverified binary.
- Compare checksums of the approved build vs. the live file; trace which run/identity executed the POST.
- Check whether the file holds secrets or unauthorized changes.
- Notify release owner/Security as appropriate; never edit the manifest to match the bad binary.
- Publish a **new build with a new name/version** after tests and approval, keeping audit history intact.
- Tighten token permissions and add duplicate-filename guards.

**Lesson:** Downloads is convenient but does not enforce immutability itself. The evidence chain of version/SHA/hash/release record matters far more than a static-looking URL.

## 12. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Downloads menu missing | Free plan restriction, UI update, or wrong repo | Check Plan details, permissions, and current docs. |
| Add files button missing | Plan or write permission disallows upload | Check policy; never bypass with another token. |
| API `GET /downloads` returns 403 | Missing Read permission or read scope | Verify repo access and `read:repository:bitbucket`. |
| Upload returns 401 | Wrong/expired token, mismatched Basic/Bearer auth | Check token type, email, expiry; never send tokens to support. |
| Upload returns 403 | Missing Write permission, write scope, or unsupported plan | Check `write:repository:bitbucket` and plan limits. |
| POST returns 400/406 | Invalid form field, file, or request | Use multipart `files=@...`; inspect sanitized HTTP response. |
| API list empty despite source ZIPs | API lists uploaded files only | Distinguish archive links from Downloads artifacts. |
| Uploaded filename changed | Special characters normalized | Use ASCII alphanumerics/`-`/`_`/`.` and verify result. |
| Old file changed despite same URL | Duplicate filename replaced | Stop using, compare hashes, log incident, bump version. |
| GET returns 302 redirect | API redirects to file storage URL | Pass `curl -L`. |
| Downloaded an HTML error page | Ignored HTTP status, auth/redirect failed | Use `-fL`, inspect content and SHA. |
| GET returns 404 | Wrong workspace/slug/name or file deleted | List the right repo, compare filenames, check release records. |
| Large file upload fails | Exceeded published limit, timeout, or network error | Check limits, adjust workflow, or use a dedicated artifact store. |
| `curl` behaves oddly in PowerShell | PowerShell alias for `Invoke-WebRequest` | Use `curl.exe` or native PowerShell cmdlets. |
| Downloaded hash mismatches | Wrong version, overwritten file, or transfer corruption | Halt execution and investigate source. |
| File exists in Pipelines artifacts but not Downloads | Publish step missing | Add upload pipe/REST step per policy. |
| Pipe reports missing file | Wrong path or artifact not passed across steps | Check build script and `artifacts:` declaration. |
| External partner cannot open private repo link | Recipient lacks permissions | Use approved distribution channel; never share tokens. |
| Unknown which commit built binary | Missing metadata/release record | Capture SHA, pipeline run, and checksum going forward. |

### 12.1. Fast Diagnostic Sequence

1. Right workspace/repository and filename?
2. Does the workspace support Downloads on its **current plan**?
3. Does the identity/token hold the needed read or write permissions?
4. Is the target an uploaded artifact or an auto-generated source ZIP?
5. Did the pipeline run an upload step or only save `artifacts:`?
6. Does the POST form use `files`, and does the file exist at runtime?
7. Does GET follow redirects; what are the HTTP status and actual file size?
8. Does the checksum match the approved source?
9. If still failing, send errors **stripped of secrets/PII** to administrators or Atlassian Support.

Do not repeatedly POST the same filename while troubleshooting, as you may **overwrite a file currently in use by others**.

## 13. Hands-On Exercise: Distributing a Checksummed Demo Package

**Scenario:** Sandbox workspace `devops-lab` has repository `downloads-practice`. If the workspace is barred from using Downloads (e.g., Free plan), learners still perform preparation, draft commands, and simulate outputs **without attempting to bypass limits**.

### Part A — Preparation

1. Create a non-sensitive demo text file.
2. Package it into `demo-guide-v0.1.0.zip`.
3. Write a README stating purpose, version, extraction steps, and owner.
4. Compute `demo-guide-v0.1.0.zip.sha256` from the file's bytes.
5. If using a source repo, record the real commit SHA; if simulating, label it **simulated** rather than fabricating a SHA.

### Part B — Inspect the UI

1. Open the right repo, verify workspace plan and Downloads section.
2. Distinguish auto-generated source archive ZIPs from user-uploaded files.
3. With Write permission and instructor approval, upload the demo ZIP and checksum; otherwise, document the restriction clearly.
4. Download a fresh copy, compute its hash, and compare with the pre-upload copy.
5. Record filename and stable link in a release record.

### Part C — REST API

1. Explain which scope is required to list/get vs. POST/delete.
2. Draft `GET /downloads`, inspect JSON, and explain pagination handling.
3. Draft `POST` multipart `files=@demo-guide-v0.1.0.zip`.
4. Draft `GET` following `-L` redirect, HTTP error detection, and SHA verification.
5. Run `DELETE` only if the instructor grants permission to delete a file **created by this lab itself**.

### Part D — Overwrite Analysis

Suppose another pipeline uploads different contents under the exact same name `demo-guide-v0.1.0.zip`:

- What happens to the existing file?
- Why does the old URL no longer guarantee identical contents?
- Whom must be notified and which hash must be checked?
- Why should the new build receive a different version?
- How can permissions and approval gates be improved?

Do not cause a real overwrite incident in a shared repository.

### Part E — Automation and Operations

1. Identify which step in the Pipelines sample creates the file vs. uploads it.
2. Explain why `artifacts:` does not automatically publish to Downloads.
3. Identify where tokens live and the implications of using self-hosted runners.
4. List control gates required before official publication.
5. Identify alternatives when Downloads is unsuitable: package registries, object storage, or organization-approved release services.

### Acceptance Criteria

| Criterion | Indicator of completion |
| --- | --- |
| Mechanism distinction | Distinguishes Source ZIP, Downloads, Git LFS, Pipelines artifacts, and registries. |
| Plan awareness | Does not assume Free includes Downloads; does not bypass limits. |
| Naming hygiene | Files are versioned, avoiding duplicate release names. |
| Provenance | Captures SHA, pipeline run, and owner, or marks simulated clearly. |
| Integrity | Produces SHA-256 and verifies downloaded file. |
| REST API | Understands list/upload/download/delete, scopes, and redirects. |
| Security | Zero exposed tokens, personal data, or unverified binaries. |
| Lifecycle | Defines retention, revocation, and overwrite incident handling. |

## 14. Handoff Checklist for QA and Recipients

- [ ] Verified exact repository and release file?
- [ ] Name clearly indicates version, platform, architecture, and extension?
- [ ] SHA-256 checksum provided alongside a trusted hash verification channel?
- [ ] Installation/run guide and usage limits included?
- [ ] Source commit/tag, PR, and pipeline run recorded?
- [ ] Real CI/test/scan results verified on the matching revision?
- [ ] File re-downloaded from Downloads and hash verified?
- [ ] Free of secrets, PII, or non-redistributable licensed content?
- [ ] Recipients have valid access without sharing credentials?
- [ ] Support contact, bug-reporting channel, and recall procedure defined?
- [ ] Did not overwrite an already-published release filename?

If any critical criterion is unmet, do not release based on the assumption "the upload succeeded so it's good to go."

## 15. Self-Check Questions

**1. How does Downloads differ from Source?**  
Source tracks code/files via Git commits; files uploaded to Downloads sit outside Git history and require separate versioning/checksums.

**2. Why does GET Downloads list exclude auto-generated repository ZIPs?**  
Because the endpoint lists only user-uploaded files, not generated source archive links.

**3. What happens if you upload a file with a duplicate filename?**  
The existing file in Downloads is **replaced**; no new Git revision is created for that file.

**4. Why shouldn't `latest.zip` be the sole release file?**  
Because the name and URL stay unchanged while contents change, undermining traceability and reproduction of tested builds.

**5. Do Pipelines `artifacts:` automatically push files to Downloads?**  
No. A separate publish step using an upload pipe or API call is required.

**6. What method and field does the upload API require?**  
`POST /repositories/{workspace}/{repo_slug}/downloads` with a multipart form field `files=@file`.

**7. Why does downloading a file with curl need `-L`?**  
Because the API may return a `302` redirect to the file contents.

**8. How do API token read and write permissions differ?**  
With Atlassian scoped API tokens, list/get requires `read:repository:bitbucket`, while upload/delete requires `write:repository:bitbucket` along with appropriate repository permissions.

**9. Can Free workspaces always upload to Downloads?**  
No. Atlassian restricted the feature starting in 2025; check the current workspace plan.

**10. Does SHA-256 by itself prove the publisher's identity?**  
No. Hashing checks byte integrity; proving publisher origin requires a trusted hash channel or digital signatures/attestations.

**11. Does a successful upload mean production is updated?**  
No. Downloads is a file distribution area; deployment and runtime verification require separate evidence.

**12. When externals cannot download from a private repo, should you make the repo public?**  
Never just to fix a download error. Use an approved distribution channel or grant proper permissions.

**13. Does deleting a file from Downloads erase all downloaded copies?**  
No. Users may still keep local copies, so a separate recall and notification workflow is needed.

## References

1. [Bitbucket Cloud REST API — Downloads](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-downloads/) — List, multipart upload, download redirect, delete, scopes, and filename replacement behavior.
2. [Deploy build artifacts to Bitbucket Downloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deploy-build-artifacts-to-bitbucket-downloads/) — Scoped API tokens, Pipeline variables, Atlassian upload pipe, curl.
3. [Download a file from the Downloads section — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/download-a-file-from-the-downloads-section-of-a-repository/) — Downloading uploaded files via API.
4. [How to download repositories using the API — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-download-repositories-using-the-api/) — Distinguishing source ZIPs from uploaded files.
5. [What characters are allowed in filenames in Downloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/what-characters-are-allowed-in-the-filename-when-uploading-to-downloads-section/) — Safe characters for filenames.
6. [What are the repository and file size limits? — Atlassian Documentation](https://confluence.atlassian.com/bbkb/what-are-the-repository-and-file-size-limits-1167700604.html) — File/upload/ZIP and repository size limits.
7. [Important changes coming to Bitbucket Cloud's free plan — Atlassian Blog](https://www.atlassian.com/blog/bitbucket/important-changes-coming-to-bitbucket-clouds-free-plan) — Downloads restrictions on Free workspaces starting in 2025.
8. [Storage policy for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) — LFS storage policy, contrasted with Downloads.

## Summary

Bitbucket Cloud Downloads can distribute binaries and packaged files tied to a repository, but **uploaded files are not Git-versioned** and **same-name uploads overwrite older files**. Before using it, check your **service plan** (especially Free restrictions), access permissions, and size limits. A trustworthy release requires **versioned** names, **commit SHA**, **pipeline run**, **checksum**, usage docs, an owner, and a retention/deletion plan. The REST API provides list, upload, download, and delete operations; Pipelines must publish explicitly because build artifacts do not automatically show up in Downloads. When strong provenance, high-volume distribution, or strict retention/immutability is required, choose a dedicated artifact registry. Proper lifecycle and evidence-chain governance helps teams use Bitbucket for safe, traceable DevOps collaboration, testing, and releases.
