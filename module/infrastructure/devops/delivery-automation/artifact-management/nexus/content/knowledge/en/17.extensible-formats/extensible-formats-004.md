# Configuring Go Modules and Private Module Scope

> **Chapter:** Extensible Formats  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release pipeline; diving deep into hosted/proxy/group repositories, Maven, npm, Docker, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Understand module path, package path, version, and the role of `go.mod`/`go.sum`.
2. Design private module namespaces based on organizational domains and Go major version rules.
3. Create Go proxy, hosted, and group repositories in Nexus; distinguish module storage repositories from checksum sources.
4. Configure `GOPROXY`, `GOPRIVATE`, `GONOPROXY`, `GONOSUMDB`, `GOSUMDB`, and `GOAUTH` according to the topology.
5. Authenticate clients using `.netrc`, grant least-privilege read/publish permissions, and prevent leaking private module paths to public proxies/checksum databases.
6. Publish internal modules, restore dependencies, and test from a clean module cache in CI.
7. Diagnose module path/version errors, VCS tags, checksums, 401/403/404 responses, TLS issues, and proxy fallbacks.

## 1. How Do Go Modules Manage Dependencies?

A Go module is a collection of packages released, versioned, and distributed together. A module is identified by a **module path** declared in `go.mod`. A package path is formed by joining the module path with the subdirectory containing the package.

Example:

~~~text
Module path:  git.example.corp/platform/identity
Package path: git.example.corp/platform/identity/client
Package path: git.example.corp/platform/identity/token
~~~

A minimal module:

~~~go
module git.example.corp/platform/identity

go 1.23

require (
    golang.org/x/crypto v0.31.0
)
~~~

- `go.mod` declares the module path, Go version, and module-level dependency graph.
- `go.sum` stores checksums of module content and `go.mod` files verified by Go.
- A module can contain multiple packages; a package is not a separate module unless it has a `go.mod` in its subdirectory and is released as an independent module.
- The module path is the canonical identifier, typically tied to the VCS repository location or module proxy. Changing a module path affects consumer import paths.

The `go` command downloads modules via the **module proxy protocol** or directly from VCS. The proxy protocol uses resources such as `.info`, `.mod`, `.zip`, and `@v/list`; Nexus Go repositories implement this protocol to centralize module downloads and storage. Refer to [Go Modules Reference](https://go.dev/ref/mod).

## 2. Defining Internal Module Scope

Before creating repositories, align on the organization's namespace. Examples:

| Scope | Sample Module Path | Owner |
| --- | --- | --- |
| Shared platform | `git.example.corp/platform/<module>` | Platform team |
| Payment services | `git.example.corp/payments/<module>` | Payments team |
| Developer tools | `git.example.corp/devtools/<module>` | Developer productivity |
| Product-specific private modules | `git.example.corp/products/<product>/<module>` | Product team |

Prefer a domain owned by the organization with controlled DNS/VCS. Avoid short module paths like `common`, `utils`, or `internal/lib`: such paths collide easily and do not describe a canonical module location.

### 2.1. What Is Private Scope?

A prefix like `git.example.corp` can be treated as a private namespace. Go variables used to classify and control how modules are fetched:

- `GOPRIVATE`: declares module path prefixes treated as private.
- `GONOPROXY`: specifies module path prefixes that must be downloaded directly from VCS, bypassing module proxies.
- `GONOSUMDB`: specifies module path prefixes not queried against the public checksum database.
- `GOPROXY`: ordered list of module proxies.
- `GOSUMDB`: checksum database used to verify modules.
- `GOAUTH`: mechanism providing HTTP authentication for certain Go command requests; supported configuration depends on the Go version.

**Pitfall to avoid:** `GOPRIVATE` serves as the default value for both `GONOPROXY` and `GONOSUMDB`. If private modules are distributed via Nexus, setting `GOPRIVATE` without considering `GONOPROXY` can cause Go to bypass Nexus and hit VCS directly. Go documentation explains this behavior under Privacy: [Private modules](https://go.dev/ref/mod#private-modules).

### 2.2. Major Version Rules

Per Go module path rules:

- Versions `v0.x` and `v1.x` typically use a module path without a major suffix.
- From major `v2` onward, the module path must append `/v2`, `/v3`, etc. at the end of the module path.
- Git tags and module versions must be consistent, e.g., `v1.4.2` for a module without `/v2`, or `v2.0.0` for a module path ending in `/v2`.

Example:

~~~go
// go.mod for v1
module git.example.corp/platform/identity

// go.mod for v2
module git.example.corp/platform/identity/v2
~~~

Do not just change the Git tag to `v2.0.0` while forgetting to update the module path in `go.mod`. Consumers importing `/v2` must receive a module declaring that exact module path. Refer to [Module paths](https://go.dev/ref/mod#module-paths).

## 3. Go Repositories in Nexus

Nexus supports three Go repository types:

| Example Repository | Format/Type | Role |
| --- | --- | --- |
| `go-proxy` | Go + proxy | Proxy/cache modules from upstreams like `https://proxy.golang.org` |
| `go-hosted` | Go + hosted | Store internal modules, publish module ZIPs |
| `go-group` | Go + group | Consolidate hosted/proxy into a single URL for clients |

A Go proxy repository stores module contents but **does not store checksum database data**. If you want to cache checksum data, Sonatype instructs creating an additional Raw proxy pointing to `https://sum.golang.org`; this is a separate repository with appropriate settings, including disabling Strict Content Type Validation per current documentation. Refer to [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html).

**Go hosted repositories were introduced by Sonatype in Nexus Repository 3.93.0 for self-hosted deployments.** If the instance is older or the edition/deployment has different restrictions, verify feature availability before designing internal publishing. Refer to [Go Repositories](https://help.sonatype.com/en/go-repositories.html).

### 3.1. Creating Go Proxy

In the Nexus UI, create a repository with:

1. **Format:** Go.
2. **Type:** Proxy.
3. **Name:** e.g., `go-proxy`.
4. **Remote storage URL:** `https://proxy.golang.org`.
5. Choose a blob store and configure proxy/cache per operational standards.
6. Verify outbound TLS, DNS, firewall, and upstream access.

Proxy centralizes public module downloads. Clients do not need direct connectivity to `proxy.golang.org` if `GOPROXY` points exclusively to Nexus.

### 3.2. Creating Go Hosted

On Nexus versions supporting Go hosted:

1. Create repository **Go → Hosted**.
2. Set a name like `go-hosted`.
3. Choose a blob store.
4. Configure separate read and publish permissions.
5. Grant upload rights only to controlled service accounts.
6. Note that the hosted endpoint accepts module archives via the Nexus-published API.

Go hosted stores internal modules for consumers to retrieve via the proxy protocol. Nexus's publishing method is uploading module archives via REST endpoint; do not assume `go mod publish` exists as a standard Go CLI command.

### 3.3. Creating Go Group

Create **Go → Group**, e.g., `go-group`, then add members in the desired order:

~~~text
go-group
  ├── go-hosted
  └── go-proxy
~~~

A single group URL gives clients unified access to private and public modules. Member order and resolution of colliding paths must be tested with test packages; never use the same module path for private packages and public packages without common ownership.

### 3.4. Checksum Database Considerations

Go uses two conceptually separate systems:

| Component | Purpose | Default Source |
| --- | --- | --- |
| Module proxy | Provides `.info`, `.mod`, `.zip` | `proxy.golang.org` |
| Checksum database | Publishes public checksum proofs | `sum.golang.org` |

Go proxy in Nexus does not automatically cache the checksum database. If the organization needs to control checksum traffic, a Raw proxy for `sum.golang.org` can be used per Sonatype docs. If not caching the checksum database, configure `GONOSUMDB` appropriately for private module scope; **do not disable checksum verification globally just to handle one private module**.

## 4. Choosing a GOPROXY Topology for Private Modules

There are three common deployment patterns.

### 4.1. Single Nexus Group Serving Both Public and Private Modules

This is the most centralized pattern:

~~~text
GOPROXY=https://nexus.example.corp/repository/go-group
GONOSUMDB=git.example.corp
~~~

The Go command queries only the Nexus group for module contents. Nexus contains hosted for private modules and proxy for public modules. Internal modules still go through Nexus, so **do not set `GONOPROXY` to match the private namespace** in this model. You can keep `GOPRIVATE` if the organization needs private path classification, but you must explicitly set `GONOPROXY=none` to avoid bypassing the proxy; or set only `GONOSUMDB` if other `GOPRIVATE` semantics are unnecessary.

Example:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-group
go env -w GOPRIVATE=git.example.corp
go env -w GONOPROXY=none
go env -w GONOSUMDB=git.example.corp
~~~

`GONOSUMDB` prevents querying the public checksum database for private module paths, avoiding leakage of internal paths. `go.sum` still records local checksums to verify consistency per Go rules.

### 4.2. Nexus Proxy for Public Modules Only, Private Modules Direct from VCS

If not hosting private modules in Nexus, you can use:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-proxy
go env -w GOPRIVATE=git.example.corp
~~~

In this model, `GOPRIVATE` makes Go bypass public proxies and checksum databases for private module paths; Go fetches modules directly from VCS per its repository discovery rules. Developers/CI must have Git credentials and repository read access. Use this model when there is an operational reason for Go to access VCS directly.

### 4.3. Separate Private Proxy and Public Proxy Fallback

You can configure a private proxy first, then fall back to public:

~~~text
GOPROXY=https://nexus.example.corp/repository/go-private,https://nexus.example.corp/repository/go-proxy
GONOSUMDB=git.example.corp
~~~

With a comma, Go only falls back to the next entry when the proxy returns `404 Not Found` or `410 Gone`. If the private proxy returns `401`, `403`, `5xx`, or a network error, requests usually stop. If using a pipe `|`, Go can fall back after any error; this can mask auth/network errors and leak module paths to subsequent sources. Only use a pipe after carefully evaluating privacy/fallback policy. Refer to [GOPROXY environment variable](https://go.dev/ref/mod#environment-variables).

**Recommendation:** if controlling private module paths is needed, using one trusted Nexus group serving all modules is simpler. When public fallback is enabled, understand that module paths are sent to subsequent proxies in order.

## 5. Configuring GOPROXY and Privacy Variables

Inspect current configuration:

~~~bash
go version
go env GOPROXY GOPRIVATE GONOPROXY GONOSUMDB GOSUMDB GOAUTH GOMODCACHE
~~~

Sample configuration for a Nexus group serving private modules:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-group
go env -w GOPRIVATE=git.example.corp
go env -w GONOPROXY=none
go env -w GONOSUMDB=git.example.corp
~~~

Variable names and values must be replaced with real domains/repositories. In CI, set environment variables in the job rather than persisting to user config with `go env -w`.

`GOPRIVATE` uses Go glob patterns, not general shell wildcards. Example prefixes must be tested against actual module paths. Avoid `GOPRIVATE=*` in environments with public modules unless intentionally changing privacy behavior globally.

### 5.1. Do Not Confuse GOPRIVATE with GONOPROXY

| Variable | Effect | When to Use |
| --- | --- | --- |
| `GOPROXY` | List of module proxies | Specify Nexus endpoint |
| `GOPRIVATE` | Marks private paths; defaults `GONOPROXY` and `GONOSUMDB` | Classify private namespaces |
| `GONOPROXY` | Bypass proxy for matching paths and fetch directly from VCS | When private modules are not served by proxy |
| `GONOSUMDB` | Skip public checksum database lookup for matching paths | Private modules not in sum.golang.org |
| `GOSUMDB` | Select checksum database | When using default or checksum mirror |

In the **Nexus group serving private modules** model, it is critical not to let `GONOPROXY` inherit private values and bypass Nexus. Use `GONOPROXY=none` or an equivalent tested configuration.

### 5.2. Fallback Separators

`GOPROXY` supports comma-separated or pipe-separated lists:

- `proxyA,proxyB`: fall back after `404` or `410`.
- `proxyA|proxyB`: fall back after any error, including non-HTTP errors like timeouts.
- `direct`: fetch directly from VCS.
- `off`: do not download modules from any source.

In systems with private modules, broad fallback can send internal module paths to public proxies. Do not add `,direct` or `|` out of habit if policy mandates all requests go through Nexus. Refer to [Go module proxy behavior](https://go.dev/ref/mod#environment-variables).

## 6. Authenticating Go Clients with Nexus via netrc

Sonatype instructs storing credentials in:

- Linux/macOS: `~/.netrc`.
- Windows: `%HOME%\_netrc`.

Example content:

~~~text
machine nexus.example.corp
login <NEXUS_USERNAME_OR_USER_TOKEN_NAME>
password <NEXUS_PASSWORD_OR_USER_TOKEN_CODE>
~~~

The machine name is the Nexus host, excluding the `https://` scheme or repository path. On Linux/macOS, restrict file permissions:

~~~bash
chmod 600 ~/.netrc
go env -w GOAUTH=netrc
~~~

`GOAUTH=netrc` tells the Go command to use credentials from netrc in Go versions supporting this mechanism. Verify `go version` and toolchain Go documentation before standardizing; do not assume this variable exists in very old Go versions. Sonatype describes this setup in [Configure Go with Nexus](https://help.sonatype.com/en/configure-go-with-nexus.html).

### 6.1. Using Tokens and Service Accounts

- Create dedicated service accounts for build/download or publish.
- Download credentials only need read access to the Go group.
- Upload credentials only need publish permission on Go hosted.
- Never use admin accounts for Go commands in CI.
- Store tokens in a secret manager, rotate, and revoke per procedure.
- Never print `.netrc`, URLs with user/password, or debug logs containing credentials to pipeline output.

If Nexus enables anonymous read on the Go group, read authentication can be omitted. Never enable anonymous write for publish convenience.

## 7. Configuring the Checksum Database and Protecting Module Paths

`go.sum` and the checksum database are related but not identical:

- `go.sum` retains checksums recorded by the project to verify subsequent downloads.
- `sum.golang.org` is the public checksum database, verifying checksum/module history for public modules.
- `GONOSUMDB` excludes specified paths from public checksum database lookups.
- A Raw proxy in Nexus can be used to cache checksum database content if configured per Sonatype docs.

Example when using a dedicated Raw proxy for the checksum database:

~~~bash
go env -w GOSUMDB="sum.golang.org https://nexus.example.corp/repository/raw-sumdb"
~~~

Replace the illustrative URL with the Raw proxy configured for `https://sum.golang.org`; verify the exact syntax and URL guided by Sonatype for your Go/Nexus versions. Standard Go proxies **do not** automatically cache the checksum database. Refer to [Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html).

If not caching the checksum database, only configure `GONOSUMDB` for appropriate private module prefixes. Do not set `GOSUMDB=off` globally as a workaround; doing so removes a layer of checksum verification for public modules.

### 7.1. Why Not Send Private Modules to Public Proxies?

Module paths can contain hostnames, organization names, repository names, or internal product structures. If Go tries a public proxy/checksum service for that path, module naming details can be disclosed even if the subsequent download fails.

Point `GOPROXY` to a trusted Nexus, configure `GONOSUMDB` for private namespaces, and adjust `GONOPROXY` per topology. In tightly controlled organizations, firewall/egress policies should block runners from accessing public proxies directly so misconfigurations are caught early.

## 8. Setting Up an Internal Module

Example creating a new module:

~~~bash
mkdir identity
cd identity
go mod init git.example.corp/platform/identity
~~~

Structure:

~~~text
identity/
  go.mod
  go.sum
  client/
    client.go
  token/
    token.go
~~~

Example package:

~~~go
package client

func Name() string {
    return "identity-client"
}
~~~

Verify module:

~~~bash
go mod tidy
go test ./...
go list -m
go list ./...
~~~

Commit `go.mod`, `go.sum`, source, and tag versions per Git workflow. Go VCS discovery typically relies on module path/VCS or the proxy protocol. When using Nexus hosted, consumers fetch published ZIPs from hosted/group; consumers do not necessarily need read access to the Git repository if Nexus provides the full module.

### 8.1. Versions and Tags

Go uses versions following semantic versioning rules. Examples:

~~~text
v1.4.0
v1.4.1
v1.5.0
~~~

VCS tags must match the intended module version. For modules in a repository subdirectory, tags may require a directory prefix per Go rules. For major versions v2 and above, the module path requires the `/v2` suffix and `v2.x.y` tags.

Do not use branch names like `main` as stable dependencies in releases. CI/consumers should pin specific versions and approved release commits/tags.

## 9. Publishing Internal Modules to Go Hosted

Nexus Go hosted accepts module archives via REST API per Sonatype instructions. The module ZIP must contain a top-level directory named `<MODULE_PATH>@<VERSION>/` containing the module contents. A ZIP with loose files at the root may not match the format Nexus expects. Refer to [Go CLI Usage](https://help.sonatype.com/en/go-cli-usage.html).

Example module:

~~~text
Module path: git.example.corp/platform/identity
Version:     v1.4.0
Archive root:
git.example.corp/platform/identity@v1.4.0/
~~~

Create archive on Linux/macOS:

~~~bash
MODULE_PATH=git.example.corp/platform/identity
VERSION=v1.4.0
ARCHIVE_ROOT="$MODULE_PATH@$VERSION"

mkdir -p "$ARCHIVE_ROOT"
cp go.mod go.sum "$ARCHIVE_ROOT/"
cp -r client token "$ARCHIVE_ROOT/"

zip -r "identity-$VERSION.zip" "$ARCHIVE_ROOT"
~~~

Ensure the ZIP contains the exact module source and `go.mod`. Do not include binaries, secrets, `.git` metadata, or temporary build files unnecessarily.

Upload to hosted via REST API:

~~~bash
curl --fail --show-error \
  -u "<NEXUS_USER>:<NEXUS_PASSWORD_OR_TOKEN>" \
  -X PUT \
  "https://nexus.example.corp/repository/go-hosted/$VERSION.zip" \
  --upload-file "identity-$VERSION.zip"
~~~

The URL follows the Sonatype documentation sample; substitute actual host/repository/user. Uploading requires Nexus Go hosted (supported from Nexus Repository 3.93.0 self-hosted per current docs) and publish permissions. Use secret injection for credentials; avoid putting passwords in shell history, process arguments, or logs. For token-based environments, confirm how tokens are passed as supported by your Nexus instance.

After uploading, verify the module via the group:

~~~bash
GOPROXY=https://nexus.example.corp/repository/go-group \
  go list -m -versions git.example.corp/platform/identity
~~~

Output must list the published version if module path/version and group members are accurate. You can fetch specifically:

~~~bash
go get git.example.corp/platform/identity@v1.4.0
~~~

### 9.1. Publishing with CI

A publish pipeline should:

1. Check out a protected Git tag.
2. Run `go test ./...`, `go vet ./...`, and validate module path/version.
3. Build a ZIP with the exact `module@version/` structure.
4. Compute the archive SHA-256 and record build ID/commit SHA.
5. Upload to Go hosted using dedicated publish credentials.
6. Fetch/resolve the version via Go group from a clean workspace/cache.
7. Write a release manifest containing module path, version, commit, checksum, and pipeline run.

The Go module proxy has no unified standard publish command like some package manager CLIs; for Nexus, use REST upload per current guidance.

## 10. Restoring Dependencies via Nexus

With a group topology serving public and private modules:

~~~bash
go env -w GOPROXY=https://nexus.example.corp/repository/go-group
go env -w GOPRIVATE=git.example.corp
go env -w GONOPROXY=none
go env -w GONOSUMDB=git.example.corp

go get git.example.corp/platform/identity@v1.4.0
go mod tidy
go test ./...
~~~

If only using public modules, you can point `GOPROXY` to a Nexus Go proxy without needing `GOPRIVATE`. If hosting private modules, configure namespaces and checksum policies as shown in earlier sections.

### 10.1. Verifying the Download Source

Run:

~~~bash
go env GOPROXY GOPRIVATE GONOPROXY GONOSUMDB GOSUMDB GOAUTH
go list -m -json all
go mod download -json git.example.corp/platform/identity@v1.4.0
~~~

Observe logs/proxy access logs and requests to Nexus. When tracing in a lab, `go mod download -x` can be used; debug output may contain private URLs/module paths, so store it only in controlled log areas and sanitize before sharing.

Verify `go.sum` after resolution. Never delete checksum lines to bypass errors; if a checksum changes for the same module version, stop and verify the artifact/source before updating lock data.

## 11. Testing from a Clean Module Cache

Go stores modules in the module cache, typically under `GOMODCACHE` (defaulting inside `$GOPATH/pkg/mod`). A developer's machine may already cache an old module, making builds succeed even when Nexus or hosted lacks the new version.

Create a temporary cache:

~~~bash
TEMP_MODCACHE="$(mktemp -d)"
GOMODCACHE="$TEMP_MODCACHE" \
GOPROXY="https://nexus.example.corp/repository/go-group" \
GONOSUMDB="git.example.corp" \
GONOPROXY=none \
go mod download -json git.example.corp/platform/identity@v1.4.0
~~~

Use a clean consumer checkout rather than relying on stale `vendor/` or developer module caches. Verify:

- The resolve command actually calls the Nexus group.
- Module path/version matches the request.
- Go fetches `.info`, `.mod`, and `.zip` via the module proxy.
- `go.sum` is preserved and checksum validation succeeds.
- Private paths are not queried against public proxies/checksum databases.
- The CI account has read permission; publish permission is not needed to build consumers.

### 11.1. Offline Testing After Cache Warm-up

After downloading succeeds, test building offline in a lab environment:

~~~bash
GOPROXY=off go test ./...
~~~

Success only proves required modules are already in the cache/vendor under the test conditions. It does not prove Nexus is ready for fresh downloads. To confirm Nexus serves artifacts, run an online pass with a fresh module cache.

## 12. Security and Access Control

| Identity | Required Permissions | Should Not Grant |
| --- | --- | --- |
| Developer | Read `go-group`; read VCS if developing | Nexus Admin |
| CI build/test | Read `go-group`; read-only credentials if needed | Publish/delete |
| CI publisher | Upload module ZIP to `go-hosted` | Admin or delete repository |
| Nexus operator | Manage proxy/hosted/group, privileges, blob store, backups | Sharing with build jobs |

Recommended controls:

- Use HTTPS and trusted CA certificates; never set `GOINSECURE` or switch to HTTP to bypass TLS errors.
- Keep `.netrc` in secure locations with minimal file permissions on Unix, rotating/revoking credentials.
- Use private domain namespaces and review module paths for collisions with public modules.
- Restrict runner network egress to ensure dependencies route through Nexus per policy.
- Retain `go.mod`, `go.sum`, Git tags, commit SHAs, and archive checksums.
- Maintain retention and backups for Go hosted; module proxy caches do not replace organization-owned private releases.

The Go checksum database verifies public checksums by design; private modules are not in the public sumdb, so privacy must be configured accurately. Do not disable `GOSUMDB` globally when you only need to skip lookups for private namespaces.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Investigation |
| --- | --- | --- |
| `404` for private module via group | Module not published, wrong path/version, or group missing hosted member | Check hosted ZIP, `go.mod`, group members, and URL |
| `401 Unauthorized` | Wrong host/user/password in `.netrc` or `GOAUTH` unsupported by client | Check `go version`, netrc host, and auth logs |
| `403 Forbidden` | User authenticated but lacks read/upload privilege | Separate group read and hosted write permissions |
| Go hits Git directly instead of Nexus | `GOPRIVATE` pulls in `GONOPROXY` | Check `go env`; set `GONOPROXY=none` if group serves private |
| Private path appears at public proxy | `GOPROXY` fallback or wrong `GONOPROXY`/`GONOSUMDB` | Check proxy list and privacy patterns; restrict egress |
| `invalid version` or module path mismatch | Wrong module directive, major suffix, or tag | Compare `go.mod`, module path, VCS tag, and version |
| `module declares its path as ...` | Module fetched from a path different from its `module` directive | Align import path, module directive, and dependency |
| `missing go.sum entry` | Dependency/checksum not recorded or module graph changed | Run `go mod tidy` under control and review diff |
| Checksum mismatch | Content for the same version is inconsistent, corrupt archive, or altered source | Stop, verify checksum/provenance; do not skip sumdb |
| `x509: certificate signed by unknown authority` | Go runner does not trust Nexus CA | Install CA into the proper environment trust store |
| Timeout/5xx | Nexus, upstream, reverse proxy, or network failure | Check access logs, remote storage health, and timestamps |
| Module ZIP rejected/not found | Archive root not `module@version/` or wrong upload path | Check ZIP structure and REST endpoint |
| Works on dev machine, fails in CI | Different Go version, env, netrc, module cache, or VCS access | Record `go env`, toolchain, and test with a clean cache |
| New version does not appear | Not uploaded, group lacks hosted, or stale cache/client state | Check hosted first, then group and a fresh cache |

### 13.1. Investigation Workflow

1. Record `go version` and `go env GOPROXY GOPRIVATE GONOPROXY GONOSUMDB GOSUMDB GOAUTH`.
2. Identify the module path and version being fetched; check the `module` directive in `go.mod`.
3. Verify the module exists in hosted/group or proxy upstream.
4. Check whether requests actually traverse Nexus; inspect auth and privileges.
5. Check whether privacy patterns and fallbacks send private paths to public services.
6. Inspect `go.sum`, checksum database/Raw proxy, and module ZIP structure.
7. Repeat from a fresh module cache, saving logs with sensitive URLs/private paths redacted.

Do not fix checksums by deleting `go.sum`, do not enable `GOINSECURE` globally, do not grant admin permissions, and do not add `direct` as a default fallback when policy requires all modules to pass through Nexus.

## 14. Hands-On Exercise: Publishing and Consuming a Private Module

**Scenario:** The company has Nexus Go proxy `go-proxy`, hosted `go-hosted`, and group `go-group`. The internal namespace is `git.example.corp/platform`.

### Task A — Designing the Namespace

1. Choose module path `git.example.corp/platform/identity`.
2. Determine whether the module requires a `/v2` major version suffix yet.
3. Document VCS repository, owner, tag policy, and read permissions.
4. Classify public/private dependencies and choose corresponding checksum policies.

### Task B — Configuring Nexus and Go Client

1. Create a Go proxy pointing to `https://proxy.golang.org`.
2. If the Nexus version supports Go hosted, create `go-hosted`; create `go-group` containing hosted and proxy.
3. Create read-only and publisher service accounts.
4. Configure `.netrc`, `GOAUTH=netrc`, `GOPROXY`, and `GONOSUMDB`; if private modules are served via group, control `GONOPROXY`.
5. Verify CA/TLS and ensure runners cannot call public proxies directly if required by policy.

### Task C — Publishing and Verifying

1. Create a module with `go mod init`.
2. Run `go mod tidy`, `go test ./...`, and review `go.mod`/`go.sum`.
3. Tag `v1.0.0`; create a ZIP containing top-level directory `git.example.corp/platform/identity@v1.0.0/`.
4. Upload the ZIP to Go hosted using the REST API and publisher credentials.
5. Use `go list -m -versions` through the group to verify the version.
6. Create a clean consumer checkout and fresh module cache, fetch the version from Nexus, and run tests.
7. Save the archive SHA-256, Git commit, tag, and CI job ID.

### Acceptance Report Template

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Go toolchain | `go version` and OS/architecture |
| Module namespace | Module path and owner |
| Repository | Go hosted/proxy/group and member order |
| GOPROXY | Endpoint used |
| Privacy variables | `GOPRIVATE`, `GONOPROXY`, `GONOSUMDB` |
| Authentication | GOAUTH/netrc; do not store credentials |
| Checksum | GOSUMDB, Raw proxy if used, go.sum |
| Publish | ZIP path, REST response, module version |
| Verification | Clean cache, `go mod download`, tests |
| Provenance | Git ref, commit SHA, archive SHA-256, CI run |

### Self-Assessment Questions

1. How does a module path differ from a package path?
2. Why should a module path tie to an organization's canonical domain/VCS?
3. What must change in a v2 module path compared to v1?
4. What are the responsibilities of Nexus Go proxy, hosted, and group?
5. Why doesn't a Go proxy repository automatically mean the checksum database is cached?
6. If `GOPRIVATE` causes Go to bypass Nexus, which variable must be checked?
7. How does `GONOSUMDB` differ from `GONOPROXY`?
8. Why can `GOPROXY` fallback leak private module paths?
9. Which host must `.netrc` declare as `machine`, and how should the file be protected?
10. What top-level directory structure must a ZIP published to Go hosted have?
11. Why shouldn't `go.sum` be deleted to resolve a checksum mismatch?
12. How do you prove a clean CI runner downloaded a module via the Nexus group?

## 15. Key Takeaways

- **Module path is the canonical identifier** of a module; name it after an organization-controlled domain/namespace and follow the `/v2` and higher suffix rules when releasing corresponding major versions.
- Nexus offers **Go proxy** to cache public modules, **Go hosted** to store internal modules (self-hosted from Nexus Repository 3.93.0 per current docs), and **Go group** to aggregate multiple repositories.
- When private modules are served via a Nexus group, point `GOPROXY` to the group and control `GONOPROXY`; do not let `GOPRIVATE` accidentally bypass Nexus.
- Use `GONOSUMDB` for appropriate private namespaces, maintain `go.sum`, and only alter `GOSUMDB` when a clear checksum database/Raw proxy design exists.
- Configure `GOAUTH=netrc` and `.netrc` per Go/Nexus version; keep credentials secure and separate read and publish permissions.
- Publish to Go hosted with a properly structured `module@version/` ZIP via REST API; consumers download through the group using the standard Go CLI.
- Test from a clean module cache, and retain Git tags/commits, archive checksums, and CI evidence to ensure traceability and reproducibility.

## References

- [Sonatype — Go Repositories](https://help.sonatype.com/en/go-repositories.html)
- [Sonatype — Create a Go Repository](https://help.sonatype.com/en/create-a-go-repository.html)
- [Sonatype — Configure Go with Nexus](https://help.sonatype.com/en/configure-go-with-nexus.html)
- [Sonatype — Go CLI Usage](https://help.sonatype.com/en/go-cli-usage.html)
- [The Go Programming Language — Go Modules Reference](https://go.dev/ref/mod)
