# Preventing Secrets, Authentication Configs, and Temporary Files from Entering Caches

In the `DEVSECOPS_PIPELINE_SECURITY` module, caching enables pipelines to reuse downloaded dependencies, compiler data, and regenerable intermediate results. Yet a cache is also a storage medium that outlives a single process or job. If cache paths cover the entire workspace, home directory, or temporary directories, the pipeline can inadvertently save SSH keys, tokens, kubeconfigs, registry configs, credential helpers, logs containing secrets, or temporary files created during the build.

Once a secret enters a cache, deleting the file in the current workspace does not remove the uploaded copy. Other jobs can restore the cache, artifacts can be downloaded, or the backend may retain the entry until expiration. If caches are shared across branches, repositories, or trust domains, a single leak expands the blast radius. Protecting caches must therefore start with selecting permitted data, isolating where credentials are written, and enforcing cache read/write permissions.

The core principle is **cache only explicitly identified paths that are regenerable and non-sensitive; everything else is excluded from storage by default**. Exclusion filters, cleanup, and secret scanning are supporting layers. They do not replace path allowlists, narrow secret scopes, and cache permission boundaries.

## 1. Treating caches as storage that persists beyond the job

A cache is not temporary process memory. Cache entries can be uploaded to a backend, kept under TTL/eviction policies, restored by other jobs, and copied across runners. Depending on the platform, entries may be archived and stored in object storage or a cache service.

A job can generate many types of data:

- Downloaded dependencies/packages and package manager caches.
- Compiler caches, build intermediates, and files generated for speed.
- Source checkouts, generated code, test reports, and logs.
- Authentication configurations created to access registries or services.
- Secret files, private keys, certificates, tokens, and agent sockets.
- Temporary files, crash dumps, shell histories, and diagnostic bundles.
- Application or tool state that may hold internal URLs, account info, or customer data.

Not all regenerable data is safe to cache. For instance, a package cache might hold registry access metadata or URLs with tokens if misconfigured; a home directory can hold credential helpers; a build directory can hold `.env` files copied from source. Inspect contents and tool behavior before adding any path to a cache.

### Distinguishing three data regions

| Region | Purpose | Handling |
|---|---|---|
| Cache | Reuse regenerable intermediate data | Path allowlist, content-accurate keys, trust scope, and integrity checks |
| Artifact | Transfer or store outputs needing traceability/release | Separate upload, digest, provenance, access policy, and retention |
| Temporary/workspace | Data during job execution | Narrow permissions, cleanup, and runner destruction when appropriate |

Never put secrets into caches on the excuse that they are "short-lived." If a job needs credentials to download packages, provide credentials strictly to that step and let the package manager store package data in a separate cache path. Authentication files must stay outside saved paths.

## 2. Identifying sensitive data that can enter caches

Secrets are not just values stored in a secret manager. Many tools write credentials to files, sockets, or metadata during authentication.

| Category | Common names/paths | Risk |
|---|---|---|
| SSH | `id_rsa`, `id_ed25519`, `known_hosts`, `.ssh/` | Private keys or connection configs may be exposed |
| Cloud credentials | `.aws/credentials`, `.config/gcloud/`, Azure profiles | Access keys, refresh tokens, service principals, or sessions |
| Kubernetes | `.kube/config`, token caches, exec plugin state | Cluster access credentials and internal contexts |
| Container registries | `.docker/config.json`, credential helper state | Tokens or auth configs to pull/push images |
| Package registries | `.npmrc`, `.pypirc`, `pip.conf`, `.config/NuGet/` | Publish/download tokens or registry URLs with credentials |
| Git | `.git-credentials`, credential helper stores, askpass files | Repository access tokens |
| Signing | GPG home, private keys, signing configs | Ability to sign artifacts or packages |
| Application | `.env`, `.env.local`, `secrets.json`, `appsettings.*` | Runtime secrets, connection strings, and keys |
| IaC | Terraform state, backend configs, sensitive plan files | Secrets, resource metadata, and infrastructure details |
| Runtime | Agent sockets, process dumps, shell histories | Access to credentials or in-memory data |
| Temporary | `*.tmp`, `*.pem`, `*.p12`, `*.key`, `*.token` | Copies of secrets created by scripts during the job |

Filenames are only hints. A normal configuration file can contain tokens; a file without a `.key` extension can still be a private key. Conversely, some files named `config` contain only non-sensitive settings. Classify by contents, creation origin, and the permissions the file grants.

### Indirect sensitive data

Logs, cache metadata, command histories, and diagnostic bundles can contain URLs with tokens, request headers, usernames, internal hostnames, paths, query strings, or `env` command outputs. Do not look only for familiar secret key strings; check any data that aids access to or reconnaissance of internal systems.

## 3. Using path allowlists rather than broad caching with exclusions

The safest design lists exact directories permitted for caching. Never cache the entire workspace, `$HOME`, `%USERPROFILE%`, runner directory, or `/tmp` and then attempt to exclude sensitive files.

For example, to speed up npm, cache a specific package download directory like `~/.npm/_cacache` rather than `~/.config`, all of home, or `.npmrc`. For Python package downloads, cache the defined pip cache directory rather than all of `~/.cache` if other tools write there. For compilers, cache the exact compiler cache directory rather than the whole build tree.

Path selection process:

1. Identify the exact tool producing reusable data.
2. Verify the tool's default and configurable paths.
3. Inspect actual contents after a clean run and after an authenticated run.
4. Add only the required path to cache configuration.
5. Check whether the path contains symlinks, config files, tokens, or unexpected files.
6. Test cache restore/save and inspect archive/backend metadata.
7. Re-review when upgrading tool versions, as directory layouts can change.

### Why denylists are usually insufficient

Denylists based on filenames or patterns can miss new files, hidden files, arbitrarily named files, or credentials inside subdirectories. A toolchain change can introduce a new auth directory before exclusion rules are updated. Allowlists narrow the stored surface, making verification far simpler.

If a platform only supports include/exclude patterns, prefer narrow include paths. Use excludes as a supplemental layer, never the primary boundary. Verify pattern semantics on the platform; wildcards `*`, `**`, relative paths, and symlinks can behave differently across tools.

## 4. Placing credentials outside cache paths

Design directories so caches and credentials have independent lifecycles. Example:

```text
workspace/
  src/                         # source checkout; do not cache entire tree
  build/                       # output/intermediates; selectively cache if needed
runner-temp/
  auth/                         # temporary credentials; never cache, clean after step
  diagnostics/                  # logs; never cache by default
cache-root/
  npm-download/                 # allowlisted cache
  compiler/                     # separate allowlisted cache
```

Never place credential files inside package cache or compiler cache directories merely for convenience. If a tool expects a config file in home, configure a variable pointing to a separate temporary file and keep it outside cache paths.

Example with npm:

```bash
set -euo pipefail
set +x
umask 077

auth_dir="$(mktemp -d "${RUNNER_TEMP:?}/npm-auth.XXXXXX")"
cleanup() {
  local rc=$?
  trap - EXIT
  rm -rf -- "$auth_dir" || {
    printf '%s\n' 'Could not remove temporary npm auth directory' >&2
    if (( rc == 0 )); then rc=1; fi
  }
  exit "$rc"
}
trap cleanup EXIT

auth_file="$auth_dir/npmrc"
printf '//registry.example.internal/:_authToken=%s\n' "$NPM_READ_TOKEN" > "$auth_file"
chmod 600 "$auth_file"
unset NPM_READ_TOKEN

npm ci --userconfig "$auth_file"
```

In cache configuration, include only `~/.npm` or a verified package cache path. Never include `$auth_dir`, `$RUNNER_TEMP`, or the workspace in the cache. Tokens should grant read access only to needed packages and be injected strictly into the dependency install step. Registry URLs must be statically configured; never take registry URLs from untrusted inputs.

`trap` assists cleanup on normal shell exits or handled exit paths. It does not guarantee execution on host power loss or forced process kills; ephemeral runners and host-level cleanup remain necessary.

## 5. Restricting package manager caches

Package managers generally separate downloaded package caches from auth configs, though storage layouts vary across tools, versions, and plugins. Verify actual directory layouts.

| Tool | Candidate cache paths | Paths/configs to exclude from cache |
|---|---|---|
| npm | `~/.npm/_cacache` or configured cache root | `.npmrc`, full home, env tokens, or temporary auth files |
| pnpm | Defined store path | `.npmrc`, `.config`, credential helpers, and full workspace |
| Yarn | Package cache per Yarn version | `.yarnrc.yml` if holding tokens, `.npmrc`, auth files |
| pip | Verified download/wheel cache | `pip.conf` with credentials, `.netrc`, full home |
| Poetry | Defined package cache | `auth.toml`, token configs, or credential keyrings |
| Maven | Verified repository cache | `settings.xml` with server passwords/tokens, full `~/.m2` if configs present |
| Gradle | Defined dependency/cache directory | `gradle.properties` with credentials, sensitive init scripts, full home |
| NuGet | Verified package cache | NuGet config with source credentials and credential provider state |
| Cargo | Verified registry/git download cache | Credential files/tokens and configs with auth info |

Example paths can vary across OS, version, and configuration. Inspect using the tool's config commands inside the runner image and inspect the archive before enabling caching.

### Separating configs and credentials from package stores

When a package manager supports options like `--config`, `--userconfig`, `PIP_CONFIG_FILE`, Maven `-s/--settings`, or NuGet credential provider settings, use the official interface to point to a separate temporary file. Never assume an environment variable exists or shares identical semantics across versions; verify documentation for the tool version in use.

If a credential provider writes tokens into the home directory or keyring, configure a dedicated job home/cache and exclude that path from caching. A safe package cache does not imply its parent directory is safe.

## 6. Protecting cloud, registry, and Git authentication files

Many CLIs create default config files in home. Caching all of home or `$HOME/.config` can capture these files without obvious signs.

### Cloud CLIs

- Prefer OIDC/workload identities and short-lived sessions over long-lived access keys.
- Set per-job config/cache directories if the CLI can store refresh tokens or account state.
- Never cache `.aws`, `.config/gcloud`, `.azure`, profiles, or token caches.
- Never place credential helpers or metadata responses into artifacts/caches.
- Revoke sessions if a runner is suspected of storing credentials out of scope.

### Docker/container registries

- Point `DOCKER_CONFIG` to a dedicated temporary directory when logging in.
- Cache only selected layer/build caches; never cache `config.json` or credential helper state.
- Separate pull-only credentials from push credentials.
- Never copy `.docker/config.json` into Docker build contexts or image layers.
- Clean up the config directory once pull/push finishes.

Example:

```bash
set -euo pipefail
set +x
umask 077

docker_auth_dir="$(mktemp -d "${RUNNER_TEMP:?}/docker-auth.XXXXXX")"
cleanup() {
  local rc=$?
  trap - EXIT
  docker logout registry.example.internal >/dev/null 2>&1 || true
  rm -rf -- "$docker_auth_dir" || {
    printf '%s\n' 'Could not remove temporary Docker config' >&2
    if (( rc == 0 )); then rc=1; fi
  }
  exit "$rc"
}
trap cleanup EXIT
export DOCKER_CONFIG="$docker_auth_dir"

printf '%s' "$REGISTRY_PASSWORD" | docker login registry.example.internal \
  --username "$REGISTRY_USER" --password-stdin
unset REGISTRY_PASSWORD

docker pull registry.example.internal/base/build@sha256:<IMAGE_DIGEST>
```

Illustrative example; use short-lived tokens, exact registries, and verified digests. `docker logout` and cleanup are best-effort; they do not replace destroying a runner if the host is compromised. Never store `DOCKER_CONFIG` inside a cache path.

### Git credentials

Never use plaintext credential stores in workspaces or home directories on shared runners. Use platform-managed credential helpers, short-lived tokens, or read-only checkout actions. If an askpass file must be created, place it in runner temp with restricted permissions and clean it up right after checkout. Never cache `.git-credentials`, askpass scripts, or token-bearing config files.

## 7. Protecting SSH, TLS, and signing material

Private keys and certificates can be generated or decrypted while a job runs. These files must never reside in cache paths, artifact paths, or Docker contexts.

- SSH private keys: create files in an isolated temp directory with mode `0600`; never save all of `.ssh`.
- `known_hosts`: not a private key, yet can reveal internal network details; manage as sensitive config and avoid sharing unnecessarily.
- TLS private keys/P12s: place outside workspaces/caches, restrict read permissions, and delete after use.
- GPG home/keyrings: create a dedicated `GNUPGHOME`; never cache keyrings, agent sockets, or private keys.
- KMS/HSM: prefer remote signing so private keys never appear on runners.
- SSH agent sockets: socket paths and process state must never be archived into caches.

Do not rely on `rm` or `shred` as a guarantee of complete physical erasure on SSDs, snapshots, or copy-on-write filesystems. Minimize copies, use short-lived credentials, encrypted temporary storage, and ephemeral runners. If a private key is suspected of entering a cache, rotate/revoke the key; deleting the cache alone is insufficient.

## 8. Terraform and infrastructure state data

Terraform and IaC tools have several directories/files easily mistaken for caches:

- `.terraform/` contains downloaded providers/plugins, yet also holds backend/module metadata and environment-specific data.
- `.terraform.lock.hcl` is a dependency lockfile, typically committed to lock provider selection/checksums.
- `terraform.tfstate`, state backups, and plan files can hold secrets or sensitive values.
- Backend configs and CLI configs can contain endpoints, credentials, or access details.
- Plugin caches can be separated if explicitly configured and contain only verified provider binaries.

Never cache all of `.terraform/` or IaC workspaces by default. Never place state, state backups, plan files, credentials, or backend configs into public caches/artifacts. To cache provider plugins, use a dedicated plugin cache directory keyed by OS/arch/provider version; verify checksums against the lockfile and registry origin. State must live in a backend with appropriate access control, encryption, locking, and auditing, not in a CI cache.

## 9. Temporary files, logs, and diagnostic data

Temporary files can hold sensitive contents even if they exist for only seconds—for example, scripts decrypting secrets into PEMs, CLIs writing refresh tokens, tests creating database dumps, or tools producing crash dumps.

Principles:

- Use per-job/step runner temp with minimal permissions.
- Never cache `/tmp`, `%TEMP%`, `RUNNER_TEMP`, or general diagnostics directories.
- Place credential files in dedicated, randomly named subdirectories with verified cleanup.
- Never put secrets on command lines, shell traces, debug logs, or test snapshots.
- Disable `set -x`/verbose mode when handling secrets; never print `env`, `set`, `printenv`, or auth files.
- Control crash dumps, core dumps, swap, and diagnostic bundles per policy.
- Never upload full log/debug bundles without inspecting contents.
- Avoid leaving background processes holding files or sockets after the step completes.

### Cleanup is not the sole control

Cleanup shortens exposure windows, yet cache actions can upload in a post-job phase, scripts can copy files elsewhere, and other processes can read files before deletion. Therefore, design path allowlists so secret files cannot land in caches in the first place. Cleanup handles temporary copies and reduces residual risk; it does not replace path isolation.

## 10. Safe cache configuration in GitHub Actions

Declare specific paths. Avoid caching `.` or `~` or full workspaces/homes. Pin cache actions to verified full commit SHAs.

Example caching an npm download store:

```yaml
steps:
  - uses: actions/checkout@<FULL_COMMIT_SHA>

  - name: Restore npm package cache
    uses: actions/cache/restore@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm/_cacache
      key: npm-v2-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}

  - name: Install dependencies
    env:
      NPM_READ_TOKEN: ${{ secrets.NPM_READ_TOKEN }}
    run: ./ci/install-with-temporary-npm-auth.sh

  - name: Save npm package cache
    if: success()
    uses: actions/cache/save@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm/_cacache
      key: npm-v2-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}
```

The example uses a specific cache path and separates restore and save. The install script must create a temporary `.npmrc` outside `~/.npm/_cacache`, remove the auth file before the job ends, and keep shell tracing off. Replace every SHA placeholder with reviewed commits. Verify the actual package cache path of the npm version in the runner image; if the package manager stores sensitive metadata there, adjust configuration or avoid caching that path.

### Configurations to avoid

```yaml
# Do not use: scope too broad, easily captures credentials and temporary files.
- uses: actions/cache@<FULL_COMMIT_SHA>
  with:
    path: .
    key: workspace-${{ github.sha }}

# Do not use: entire home can contain cloud, Git, Docker, and package credentials.
- uses: actions/cache@<FULL_COMMIT_SHA>
  with:
    path: ~
    key: home-${{ runner.os }}
```

These examples solely illustrate hazardous configurations. Do not rely on `.gitignore` or secret masking to make broad paths safe; cache actions save files matching declared paths, including hidden files when patterns match them.

## 11. Safe cache configuration in GitLab CI

GitLab CI typically declares cache paths relative to the project directory. Pick specific subdirectories, and avoid `cache:untracked` or workspace-wide patterns if the repository can generate credential files.

Example:

```yaml
variables:
  npm_config_cache: "$CI_PROJECT_DIR/.cache/npm"

install_and_test:
  image: node:22
  cache:
    key:
      files:
        - package-lock.json
      prefix: "npm-v2-$CI_RUNNER_EXECUTABLE_ARCH"
    paths:
      - .cache/npm/
    policy: pull-push
  script:
    - ./ci/install-with-temporary-auth.sh
    - npm test
```

`install-with-temporary-auth.sh` must place `.npmrc` outside `.cache/npm`, restrict permissions, and clean up. If `.cache/npm` could hold URLs or credentials written by the registry/client, do not cache it without inspection. For untrusted jobs, separate keys/scopes and policies; prevent those jobs from writing caches restored by trusted release jobs. Configure `policy: pull` for reader-only jobs and `policy: push` for authorized writers where appropriate.

Do not enable `cache:untracked: true` on repositories where temporary files or credentials are generated inside the workspace. Verify semantics for your GitLab version, runner executor, and cache backend; path/pattern packaging behavior can vary across versions.

## 12. Jenkins and self-managed runners

Jenkins often uses workspaces, stash/archive, and plugin caches. Workspaces or home directories on long-lived agents can persist across builds. Do not treat `cleanWs()` or workspace deletion as sufficient if plugin caches or home directories still retain credentials.

Recommendations:

- Use ephemeral agents or dedicated agents per trust domain.
- Cache only specific package/compiler directories; never cache `$JENKINS_HOME`, `$HOME`, or entire workspaces.
- Use Credentials Binding or built-in secret stores; limit how long credentials are injected.
- Never stash/archive `.env`, credential files, keyrings, state, or uninspected diagnostics.
- Clean workspaces and temporary directories in `post { always { ... } }` or equivalent, while maintaining path allowlists.
- Never share volume caches between PR jobs and release jobs unless writer/reader permissions are isolated.
- Track plugin caches, shared libraries, and agent images as part of the supply chain.

Example Jenkins declarative pipeline saving only a defined package cache directory:

```groovy
pipeline {
  agent { label 'ephemeral-linux' }
  stages {
    stage('Install and test') {
      steps {
        sh '''#!/usr/bin/env bash
          set -euo pipefail
          set +x
          export npm_config_cache="$WORKSPACE/.cache/npm"
          ./ci/install-with-temporary-auth.sh
          npm test
        '''
      }
    }
  }
  post {
    always {
      cleanWs(deleteDirs: true, notFailBuild: true)
    }
  }
}
```

This is an illustrative example; `cleanWs` requires appropriate plugins/config, and workspace cleanup does not automatically manage remote caches. If a cache plugin is used, declare explicit paths and define writers/readers. The install script must clean up its own auth file in an isolated temporary directory; do not create or delete an `.npmrc` inside the workspace if that file may be tracked by source control.

## 13. Container builds and cache mounts

Docker build contexts and layer caches can store credential files if a Dockerfile copies them into the image. Removing a file in a later layer does not remove contents from earlier layers.

Avoid doing this:

```dockerfile
COPY .npmrc /root/.npmrc
RUN npm ci
RUN rm -f /root/.npmrc
```

Use BuildKit secret mounts to pass auth files only to the exact build step:

```dockerfile
# syntax=docker/dockerfile:1.7
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
COPY . .
```

Build command:

```bash
docker build \
  --secret id=npmrc,src="$NPMRC_FILE" \
  -t payments-api:build .
```

Secret mounts are excluded from image layers by BuildKit, yet dependency install scripts can still read or copy secrets into outputs/logs. Use credentials only with trusted sources/dependencies and narrow-scope tokens. Never put auth files in the build context; `.dockerignore` is a supplemental layer, not a replacement for secret mounts.

### Cache mounts and sensitive data

BuildKit cache mounts like `/root/.npm` or `/root/.cache` can persist across builds in the builder cache. Mount only verified package download directories. Never mount the entire home directory or directories holding configs/auth. Partition cache namespaces by trust domain and builder; untrusted jobs must never write caches consumed by release builds.

## 14. Secret scanning before uploading caches

Secret scanning can catch some tokens/private keys placed inside cache paths, yet cannot prove a cache is clean. Scanners can miss custom secrets, binary files, nested archives, or encoded tokens.

A pre-upload check workflow should:

1. List exact files and directories to be cached.
2. Check hidden files, symlinks, large files, and out-of-root paths.
3. Scan for secrets using organization-appropriate rules.
4. Check authentication config files and credential paths against an inventory.
5. Inspect the archive/cache manifest after packaging if the platform supports it.
6. Block upload when secrets or non-allowlisted files are detected.
7. Record scan metadata without secret values.

### Do not rely on log masking

CI may mask certain secret values in logs, yet masking does not stop files from being uploaded to a cache. It can also miss encoded, truncated, transformed, or differently named values. Caches are binary/packaged data, requiring independent content and path scanning.

### Checking files before caching

Shell example to enforce a path allowlist and detect certain sensitive file types:

```bash
set -euo pipefail

cache_root="$WORKSPACE/.cache/npm"
test -d "$cache_root"

if find "$cache_root" -type l -print -quit | grep -q .; then
  printf '%s\n' 'Symlink found in cache path; refusing upload' >&2
  exit 1
fi

if find "$cache_root" -type f \( \
  -name '*.pem' -o -name '*.key' -o -name '*.p12' -o \
  -name '.npmrc' -o -name '.env' -o -name 'credentials' \
\) -print -quit | grep -q .; then
  printf '%s\n' 'Sensitive filename found in cache path; refusing upload' >&2
  exit 1
fi
```

This is only a sample name/path check, not a complete secret scanner. Replace `cache_root` with the actual path, verify symlink policy, add content scanning, and check against allowlists. If the scanner flags anything suspect, fail closed and investigate; never print file contents to logs.

## 15. Symlinks, path traversal, and archive safety

Cache archives can contain symlinks, hardlinks, or unusual paths. A file in a cache can point outside the expected directory; a restore job can overwrite files if the extraction tool fails to validate paths. This is especially dangerous when caches are shared across trust domains.

Controls:

- Do not cache symlinks in directories that might hold credentials or point outside root.
- Check canonical paths and confirm every file sits within the allowlisted cache root.
- Never allow untrusted jobs to craft arbitrary archives for privileged jobs to extract.
- Use up-to-date cache/archive tools with path traversal protections.
- Never restore caches into directories containing executables/configs automatically run by privileged jobs unless the writer shares the same trust domain.
- Check ownership, modes, and ACLs after restore.
- Never use wildcard paths that can expand into home or parent directories unexpectedly.

Treat caches as untrusted input unless writer, backend, scope, and contents are verified. A cache entry with a matching key can still hold malicious files if the writer controls the contents.

## 16. Keeping cache keys and metadata secret-free

Never place secrets or tokens in cache keys, cache names, restore prefixes, labels, or metadata. Even hashing low-entropy secrets directly can permit offline guessing; keys also routinely appear in logs and CI interfaces.

Cache keys should derive from non-sensitive data affecting cache contents, such as:

- Lockfile digest.
- OS/architecture/toolchain version.
- Cache schema version.
- Project identifier and non-sensitive trust namespace.
- Build configuration digest approved for metadata visibility.

Never add registry passwords, URLs with query tokens, secret credential IDs, or `.env` contents to keys. If tenant isolation is required, use non-sensitive identifiers or backend-managed namespaces.

## 17. Isolating cache backends and access permissions

Even when paths are clean, cache backends need access control. An untrusted job can write forged data to a namespace read by another job; a user with cache read access can download credential files if a cache was ever contaminated.

Controls:

- Separate cache namespaces by repository/project and trust domain.
- Only approved jobs/identities have write permissions to trusted caches.
- PR/fork jobs must not write caches restored by release/publish/deploy.
- Restrict cache download and cache backend administration permissions.
- Enable encryption at rest/in transit per platform capability, without treating encryption as a substitute for access control.
- Use appropriate TTL/retention and purge when secrets or poisoning are found.
- Audit writers, readers, keys, scopes, timestamps, and policy decisions.
- Never share caches across tenants or organizations without explicit authentication boundaries.

Cache encryption protects data at rest or in transit, yet authorized restore jobs still receive plaintext data. Once a secret enters a cache, any principal with read access to that entry gains potential access to that secret.

## 18. Controlling runners and workspaces after every job

Reused runners can retain auth files, token caches, shell histories, processes, sockets, or data from prior jobs. Workspace cleanup does not necessarily clear home, temp directories, Docker layer caches, or remote caches.

- Prefer ephemeral runners for jobs handling secrets or untrusted source.
- Use separate OS accounts and home directories per trust domain.
- Remove credential/config/temp paths in `finally`/`trap` and runner cleanup hooks.
- Stop background processes and agent sockets; never leave credential-using processes running after step completion.
- Never mount credential directories into untrusted containers.
- Delete or regenerate local caches if the prior job belonged to a different trust domain.
- Destroy VMs/volumes per policy when a job may have exposed credentials.
- Check snapshots, backups, swap, and disk persistence on self-managed runners.

On Windows runners, use isolated temp directories and restrictive ACLs; `Remove-Item` is only logical cleanup and does not prove data is unrecoverable. On Linux, `umask 077` and tight file permissions limit access during use, yet do not prevent another process under the same user from reading the file.

## 19. Responding when secrets are detected in caches

If credentials are found in a cache, treat it as a potential leak incident. Deleting the entry does not revoke copies already restored or downloaded.

1. **Block write source:** pause jobs/workflows that could keep saving sensitive files.
2. **Scope the incident:** cache keys, scopes, branches/projects, backends, storage duration, and restoring jobs.
3. **Isolate entries:** revoke access and purge related caches via platform API/procedures.
4. **Revoke credentials:** rotate/revoke exposed tokens, private keys, certificates, or sessions; prioritize credentials with write/publish/deploy permissions.
5. **Investigate copies:** inspect related artifacts, logs, runner local caches, snapshots, and workspaces.
6. **Assess behavior:** review access logs, registry/cloud APIs, and activity after potential exposure.
7. **Rebuild clean runners:** destroy runners/volumes that may hold data and provision from verified images.
8. **Fix policy:** switch to path allowlists, narrow secret scopes, update scanners, and add tests.
9. **Audit:** record timestamps, scope, owner, rotated credentials, and decision to reopen the pipeline.

Do not simply change the cache key to avoid reading the old entry. A new key neither deletes old copies nor revokes exposed credentials. Purge entries, handle credentials, and identify readers that could have downloaded the data.

## 20. Testing before enabling caches or changing paths

Testing must cover secret-present cases and abnormal exit paths. Use dummy credentials, never production keys, for testing.

| Scenario | Expected result |
|---|---|
| Cache path contains only approved package store | Upload succeeds |
| Secret file created outside cache root | Does not appear in cache archive |
| `.npmrc`/`.pypirc` created in home | Path not in cache; scanner still detects if accidentally added |
| `.env` or private key placed in cache root | Upload blocked and secret contents not printed |
| Hidden file or new subfile added | Allowlist does not auto-expand; check detects change |
| Symlink points outside cache root | Upload blocked or symlink handled per safe policy |
| Cleanup step fails | Job/runner flagged for handling; not arbitrarily reused |
| Cache action saves at post-job | Only allowlisted path uploaded; credentials stayed outside path |
| PR job writes cache | Writes only to untrusted namespace per policy |
| Release job restores cache | Does not read entries written by PR/fork jobs |
| Cache archive tampered | Integrity/policy check detects or rejects data |
| Cache backend unreachable | Build continues uncached if policy permits; paths not broadened |
| Reused runner | No credentials/workspace from prior job |
| Secret appears in logs/metadata | Logs blocked or redacted; incident opened for rotation |

### Testing actual archives

If the platform allows downloading cache archives in a test environment, inspect file lists and contents with a secret scanner in a sandbox. Never transfer suspect archives to personal machines or public logs. If the backend disallows inspecting archives, use dummy test markers and verify via controlled reader jobs alongside path allowlists and audit logs.

## 21. Auditing and metrics

To prove caches hold no sensitive data, retain policy metadata and check results:

- Repository/project, workflow run ID, job ID, and trust domain.
- Cache key/schema version, path allowlist version, and cache backend scope.
- Writer/reader identity, save/restore timestamps, and outcome.
- Scanned path list or manifest in a form compliant with data policy.
- Secret scan, file policy, and symlink/path validation results.
- Cleanup result, runner identity, and reuse/destruction status.
- Purge events, credential rotations, and incident references.

Never log secret values, auth file contents, or token-bearing URLs. Blocked file types and rule IDs may be logged without exposing sensitive values in audits.

Useful metrics:

- Percentage of cache paths inside approved allowlists.
- Percentage of cache jobs running secret scan/path validation.
- Count of auth files, secrets, or symlinks detected in cache candidates.
- Number of cache namespaces whose writers and readers belong to the same trust domain.
- Number of runners shared between untrusted jobs and jobs holding secrets.
- Time from secret detection to cache purge and credential rotation.
- Percentage of cache entries with owner, retention, and schema version.
- Count of caches invalidated due to path/config changes.

Never target zero alerts by disabling scanners or loosening patterns. A high cache hit rate is meaningless if achieved by caching all of home or the workspace.

## 22. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Caching entire workspace (`.`) | May store `.env`, keys, configs, and logs | Cache specific intermediate directories |
| Caching entire home (`~`) | May store cloud/Git/Docker/package credentials | Use dedicated cache paths and isolate configs |
| Relying solely on `.gitignore` | Ignored files can still sit inside cache paths | Path allowlists and independent scanning |
| Relying solely on secret masking | Files/archives remain unprotected | Scan paths and contents before upload |
| Placing `.npmrc` beside package cache | Tokens can enter the archive | Temporary configs outside cache root |
| Caching all of `.terraform/` | May contain backend metadata or sensitive data | Cache provider plugins separately; never cache state/plans |
| Cleaning up after upload | Cache already contains credential copy | Path isolation prior to upload; purge and rotate on exposure |
| Caching Docker config | Registry tokens can be restored | Temporary `DOCKER_CONFIG` outside cache paths |
| Caching `/tmp` or `RUNNER_TEMP` | Temporary files and diagnostics get saved | Never cache temp roots; clean per job |
| Sharing PR and release caches | Trusted readers can receive PR-written files | Separate trust namespaces and writer/reader permissions |
| Deleting files while keeping cache entry | Backend copy still exists | Purge entry and rotate credentials |
| Trusting encryption at rest alone | Authorized readers still decrypt cache | Access control, scoping, and secret exclusion |

## 23. Checklist to keep sensitive data out of caches

- [ ] Cache paths form a narrow allowlist with clear owners and purposes.
- [ ] Entire workspaces, homes, temp roots, runner roots, or general diagnostics are never cached.
- [ ] Package caches are inspected to verify no auth/config/tokens are stored.
- [ ] `.npmrc`, `.pypirc`, `pip.conf`, Maven settings, Docker configs, and cloud profiles remain outside caches.
- [ ] SSH/TLS/GPG private keys, kubeconfigs, `.env`, state, and sensitive plans stay out of cache paths.
- [ ] Secrets are injected in exact steps using temporary files with restricted permissions/ACLs.
- [ ] Temporary/auth directories are cleaned up; runners are ephemeral when handling sensitive data.
- [ ] Hidden files, symlinks, path traversal, and wildcards are checked.
- [ ] Secret scanning and file policies run before upload; detections fail closed.
- [ ] Cache keys/metadata contain no secrets or tokens, even in easily guessed hashed form.
- [ ] Cache backends separate repositories/trust domains and restrict writers/readers.
- [ ] Untrusted jobs do not write caches that trusted release jobs restore.
- [ ] Caches are not used in place of artifacts, provenance, scan results, or approvals.
- [ ] Tests exist for upload, restore, post-job save, cleanup failure, and runner reuse.
- [ ] Procedures exist for cache purge, credential rotation, reader investigation, and runner destruction during incidents.

## 24. Self-assessment questions

1. Do current cache paths include the workspace, home, or temporary directories?
2. Where does the package manager store credentials, and does that path fall inside the cache root?
3. Do cloud, Docker, Git, or Kubernetes tools write tokens/configs to home?
4. Where are secret files created, and could wildcard cache paths sweep them up?
5. If cleanup fails or cache saving runs post-job, do secrets still reside in uploaded paths?
6. Can you prove cache archives contain only approved paths?
7. Which jobs have permission to write caches, and which have permission to read those entries?
8. Do secret scanners check hidden files, binaries, archives, and custom configuration files?
9. If a token is found in a cache, can you identify readers and rotate/revoke credentials?
10. Are runners reused after jobs holding secrets, and how are local data/caches handled?

Preventing secrets, authentication configs, and temporary files from entering caches must start by strictly narrowing permitted data. When credentials sit outside cache paths, cache backends separate writers/readers by trust domain, scanners inspect before upload, and runners follow appropriate lifecycles, caches will keep accelerating builds without becoming uncontrolled credential stores.
