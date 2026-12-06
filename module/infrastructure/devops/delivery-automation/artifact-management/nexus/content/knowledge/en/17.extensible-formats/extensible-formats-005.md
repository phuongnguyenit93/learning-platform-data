# Setting Up Rust Cargo and Internal Crate Sources

## Lesson Objectives

Rust uses **Cargo** as its package management, build, and testing tool. When a project declares dependencies in `Cargo.toml`, Cargo must look up crate metadata, download archives, verify checksums, and resolve the dependency graph. In an enterprise, allowing every developer machine and CI runner to connect directly to crates.io makes package sources difficult to govern, fragments caches, and harms reproducibility during upstream outages.

Sonatype Nexus Repository supports the **Rust / Cargo** format with hosted, proxy, and group repositories. This lesson walks through setting up internal crate sources via Nexus: proxying crates.io, hosting organization-published crates, exposing a group read endpoint, configuring sparse registries, authenticating Cargo, publishing, and verifying from a consumer.

After this lesson, you will be able to:

- Understand how Cargo uses the registry index, `config.json`, and crate archives.
- Distinguish Cargo hosted, proxy, and group repositories in Nexus.
- Configure Cargo to use the **sparse protocol** with `sparse+https://.../` URLs.
- Replace the crates.io source with Nexus in builds, or declare an alternate registry for internal crates.
- Configure tokens via credential providers/`credentials.toml` or CI environment variables.
- Publish crates to hosted using `cargo publish --registry`.
- Verify a crate appears through the group and can be installed from an independent consumer.
- Diagnose 401/403/404 errors, `auth-required`, TLS issues, source replacement, lockfiles, and caches.
- Design CI with separate read-only/publish identities, pinned toolchains, and retained release evidence.

> **Version and limitations:** Built-in Cargo support in Nexus Repository starts in **3.73.0**; Sonatype specifies Cargo client **1.68+**. Nexus only supports the **sparse protocol** and does not support the Git index protocol. Native Cargo search is not yet supported. Component uploads are performed via `cargo publish`, not the Browse UI or REST upload. The `Restrict repository content to authenticated users` option for Cargo proxy/group is available from Nexus **3.75.0**. Verify version/edition before applying. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

## 1. How Does Cargo Fetch Crates from a Registry?

### 1.1. Components in the Dependency Flow

A Cargo registry is more than a directory of `.crate` files. Cargo needs:

1. **Index**: crate versions, checksums, dependencies, features, and yanked status.
2. **`config.json`**: archive download endpoint (`dl`), API endpoint, and authentication signal when present.
3. **Crate archive**: `.crate` file downloaded, checksum-verified, and extracted.
4. **Credentials**: token/`Authorization` header if the registry requires login.

With a sparse registry, Cargo fetches `config.json` and individual index entries over HTTP(S) rather than cloning the entire Git index. Nexus supports sparse; registry URLs must include the `sparse+` prefix and a trailing slash. (Sonatype: https://help.sonatype.com/en/rust-cargo.html; Cargo Book: https://doc.rust-lang.org/cargo/reference/registry-index.html)

~~~mermaid
sequenceDiagram
    participant App as Cargo project
    participant Nexus as Nexus Cargo group
    participant Proxy as Cargo proxy
    participant Upstream as crates.io
    App->>Nexus: GET sparse index /config.json
    Nexus-->>App: config.json (dl/api/auth signal)
    App->>Nexus: GET index entry
    Nexus->>Proxy: Resolve metadata
    Proxy->>Upstream: Fetch on cache miss/stale
    Upstream-->>Proxy: Index metadata
    Proxy-->>Nexus: Metadata
    Nexus-->>App: Crate metadata + checksum
    App->>Nexus: GET crate archive
    Nexus-->>App: .crate archive
    App->>App: Verify checksum, resolve, and build
~~~

The diagram illustrates the logical flow; actual requests may be served from Nexus hosted/proxy cache, and request counts vary with Cargo's cache.

### 1.2. Index, Config, and Archive Differ

| Component | Contents | Common Failure Symptoms |
|---|---|---|
| Sparse index | Version, dependencies, checksum, yanked status | Version not found or stale metadata |
| `config.json` | Download endpoint, API, and auth signal | Credential provider or download URL error |
| `.crate` archive | Packaged source archive | HTTP 404/403, checksum mismatch |
| `Cargo.lock` | Version, source registry, checksum | Non-reproducible build |
| Cargo cache | Index entries and crate archives on client machine | Old machine passes, fresh runner fails |

Do not conclude "Nexus does not have the crate" from a single resolution failure. Identify whether the index, config, or archive request failed.

## 2. Cargo Repository Model in Nexus

Nexus supports three Cargo repository types:

| Type | Purpose | Behavior |
|---|---|---|
| **Cargo hosted** | Store organization-published crates | Accepts uploads; serves as release target |
| **Cargo proxy** | Cache crates from upstream crates.io | Serves cached content or fetches from upstream |
| **Cargo group** | Aggregate hosted/proxy into a read endpoint | Provides a unified URL for consumers |

~~~mermaid
flowchart LR
    Publisher["Protected CI: cargo publish"] -->|"Publish URL/API"| Hosted["cargo-internal (hosted)"]
    Hosted --> Group["cargo-public (group)"]
    Proxy["cargo-crates-io-proxy (proxy)"] -->|"Remote: sparse index"| Crates["index.crates.io"]
    Proxy --> Group
    Dev["Developer / CI consumer"] -->|"Sparse index + archive"| Group
~~~

### 2.1. Creating Cargo Hosted

In the Nexus UI:

1. Open **Settings → Repositories**.
2. Select **Create Repository**.
3. Select format **Cargo**, type **Hosted**.
4. Set a name, e.g., `cargo-internal`.
5. Choose a Blob Store and repository policies.
6. Save the repository, then configure publisher and consumer roles/privileges.

Nexus does not support uploading Cargo components through the Browse UI or REST API per format documentation. **Use `cargo publish`** to publish crates. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

### 2.2. Creating Cargo Proxy

Create format Cargo, type Proxy. The crates.io sparse index remote URL is:

~~~text
https://index.crates.io/
~~~

**Keep the trailing slash** in the Remote URL per Sonatype instructions. The internal proxy URL might be:

~~~text
https://nexus.example.org/repository/cargo-crates-io-proxy/
~~~

Do not set the remote URL to the Git index `https://github.com/rust-lang/crates.io-index`; Nexus Cargo only supports sparse. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

### 2.3. Creating Cargo Group

Create a repository with format Cargo, type Group, e.g., `cargo-public`. Add members within the approved scope:

- `cargo-internal` if consumers of this group are authorized to read internal crates.
- `cargo-crates-io-proxy` to read public crates via crates.io.

Member order affects how the group resolves colliding crate names. Design clear internal crate namespaces and only include private hosted repositories in groups exposed to authorized consumers. Do not include private crates in a public group with broad read access.

### 2.4. Read and Publish Endpoints

Assuming hostname `nexus.example.org`:

| Task | Illustrative Registry URL | Used By |
|---|---|---|
| Read from group | `sparse+https://nexus.example.org/repository/cargo-public/` | Cargo dependency resolution |
| Read proxy directly | `sparse+https://nexus.example.org/repository/cargo-crates-io-proxy/` | Proxy testing |
| Publish hosted | `sparse+https://nexus.example.org/repository/cargo-internal/` | `cargo publish --registry` |
| Upstream proxy remote | `https://index.crates.io/` | Nexus proxy |

Read URLs are sparse index endpoints with a trailing slash. Do not append `/index` or `.git`. Cargo reads the API endpoint from `config.json` returned by the registry.

## 3. Version Requirements and Limitations

| Feature | Sonatype Statement | Implication |
|---|---|---|
| Built-in Cargo format | Available from Nexus 3.73.0 | Older Nexus needs alternatives; do not assume community plugin compatibility |
| Cargo client | 1.68+ | Pin and test toolchain |
| Sparse protocol | Supported | Use `sparse+https://` |
| Git index protocol | Not supported | Do not configure Git registries |
| Hosted/proxy/group | Supported | Separate uploads and aggregated reads |
| Component upload | `cargo publish` | Do not upload `.crate` via UI/REST |
| Native Cargo search | Not supported | Do not use `cargo search` as a smoke test |
| Yank/unyank | Endpoints supported | Use carefully as it can break unpinned consumer builds |

Built-in Nexus Cargo **is incompatible with and cannot directly migrate data** from the community Cargo plugin per Sonatype documentation. If migrating from the community plugin, evaluate an independent migration plan; do not assume simply changing URLs is enough.

Source: [Sonatype — Rust / Cargo Repositories](https://help.sonatype.com/en/rust-cargo.html).

## 4. Configuring Cargo to Use a Nexus Group

Cargo reads `config.toml` in the workspace, parent directories, or Cargo home. User-level config typically resides at:

- Linux/macOS: `~/.cargo/config.toml`
- Windows: `%USERPROFILE%\\.cargo\\config.toml`

Never commit tokens into project config. Non-sensitive internal registry URLs may be committed if project policy allows; credentials must be supplied separately.

### 4.1. Declaring an Alternate Registry and Replacing crates.io

~~~toml
[registries]
nexus = { index = "sparse+https://nexus.example.org/repository/cargo-public/" }

[source.crates-io]
replace-with = "nexus"
~~~

`[registries.nexus]` names the registry and sparse index URL. `[source.crates-io]` replaces the default crates.io source with the managed registry so dependencies declared against crates.io route through Nexus.

This approach fits when the organization wants to **mirror crates.io** through Nexus. Git dependencies, path dependencies, or other registries do not automatically route through Nexus; inventory them separately.

### 4.2. Only Selected Crates Using the Internal Registry

If only internal crates belong to a private registry:

~~~toml
[registries]
nexus-internal = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }
~~~

In `Cargo.toml`:

~~~toml
[dependencies]
serde = "1"
acme-telemetry = { version = "0.8", registry = "nexus-internal" }
~~~

`serde` continues using crates.io (or its replacement source), while `acme-telemetry` uses the alternate Nexus registry.

### 4.3. Two Models Not to Mix Up

| Goal | Configuration |
|---|---|
| All crates.io crates via Nexus proxy/group | `[source.crates-io] replace-with = "nexus"` |
| Only internal crates use private registry | `registry = "nexus-internal"` in dependency |
| Publish internal crate to hosted | `cargo publish --registry nexus-internal` |
| Read from group, publish to hosted separately | Two registry names: `nexus-read` and `nexus-publish` |

Cargo source replacement is designed for mirrors whose contents match the original source. It is not a mechanism for substituting custom code under the same crate name.

### 4.4. Separating Read and Write Registries

~~~toml
[registries]
nexus-read = { index = "sparse+https://nexus.example.org/repository/cargo-public/" }
nexus-publish = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }

[source.crates-io]
replace-with = "nexus-read"

[registry]
global-credential-providers = ["cargo:token"]
~~~

- Dependencies from crates.io are read via `nexus-read` (group).
- Internal crates are published using `--registry nexus-publish`.
- The two aliases can use distinct credentials/roles.
- If the group allows anonymous reads, a read token is unnecessary; if auth is required, issue a read-only token.

## 5. Authenticating Cargo with Nexus

### 5.1. Cargo Credential Providers

Modern Cargo uses **credential providers** to retrieve tokens when a registry requires auth. The Cargo Book recommends configuring providers in `$CARGO_HOME/config.toml`. The `cargo:token` provider reads tokens from credentials files or environment variables, though credentials files store tokens in plain text. OS-specific providers include `cargo:wincred`, `cargo:macos-keychain`, or `cargo:libsecret`. (Cargo Book: https://doc.rust-lang.org/cargo/reference/registry-authentication.html)

~~~toml
[registry]
global-credential-providers = ["cargo:token"]
~~~

On developer workstations, consider OS-native providers with `cargo:token` as fallback. On ephemeral CI runners, use a secret store and inject tokens only in jobs that require them.

### 5.2. Nexus Service Account Tokens: Basic or Bearer

Sonatype documents that Cargo supports **Basic** or **Bearer** with service account tokens. Cargo sends the stored token string verbatim in the `Authorization` header, so the token value must include the scheme.

Bearer example:

~~~toml
[registries.nexus-publish]
token = "Bearer sat.<SERVICE_ACCOUNT_TOKEN>"
~~~

Basic example, where the part after `Basic` is Base64 of `account:sat.<value>`:

~~~toml
[registries.nexus-publish]
token = "Basic <BASE64_OF_ACCOUNT_COLON_SERVICE_TOKEN>"
~~~

These are placeholders. Choose the scheme supported by your Nexus instance; do not send raw tokens without a scheme if the server requires one. (Sonatype: https://help.sonatype.com/en/service-account-tokens.html)

### 5.3. credentials.toml

Cargo can read tokens from a credentials file keyed by registry name:

~~~toml
[registries.nexus-publish]
token = "Bearer sat.<SERVICE_ACCOUNT_TOKEN>"
~~~

The file usually resides at `$CARGO_HOME/credentials.toml`, e.g., `~/.cargo/credentials.toml` or `%USERPROFILE%\\.cargo\\credentials.toml`. Restrict file permissions and never commit it to repositories.

You can use the interactive command:

~~~bash
cargo login --registry nexus-publish
~~~

When prompted, enter the exact formatted value Nexus expects, e.g., `Bearer sat.<value>` or `Basic <base64>`. Never pass tokens as CLI arguments because shell history/process lists may record them.

### 5.4. Environment Variables for CI

For registry alias `nexus-publish`, Cargo supports the variable:

~~~text
CARGO_REGISTRIES_NEXUS_PUBLISH_TOKEN
~~~

Shell example, value fetched from a secret store:

~~~bash
export CARGO_REGISTRIES_NEXUS_PUBLISH_TOKEN="$NEXUS_CARGO_PUBLISH_TOKEN"
cargo publish --registry nexus-publish
~~~

Cargo must have a credential provider such as `cargo:token` enabled; otherwise `*_TOKEN` variables may be ignored. Never echo the variable or enable shell tracing after injecting secrets.

### 5.5. Least-Privilege Permissions

| Identity | Nexus Permissions | Used In Step |
|---|---|---|
| Developer read | Read required group/proxy | Build/test |
| PR CI read | Read dependencies | Branch/PR CI |
| Release publisher | Add/publish to specific hosted | Protected release job |
| Consumer smoke | Read group/hosted | Post-publish crate verification |
| Nexus admin | Administer repositories/security | Create repos, roles, auth policies |

Never grant publish permissions to fork PRs or untrusted code. Never use an admin token as a default Cargo token.

## 6. Notes on auth-required and Anonymous Access

Cargo inspects the `auth-required` field in `config.json` to decide whether a registry requires a credential provider. Having anonymous access enabled globally in Nexus while restricting a specific Cargo repository can make Cargo behave unexpectedly.

Nexus provides the **Restrict repository content to authenticated users** option for Cargo proxy/group. Sonatype notes this feature as new in **3.75.0**; when enabled, Nexus sets `auth-required` in the `/config.json` response and overrides the global anonymous access setting for that signal. (Sonatype: https://help.sonatype.com/en/configurable-repository-fields.html)

Before changing anonymous/auth policies:

1. Identify the exact Cargo endpoint used: hosted, proxy, or group.
2. Inspect the `config.json` returned for that endpoint.
3. Confirm clients do or do not have credentials as designed.
4. After toggling the option, test with a fresh `CARGO_HOME` to avoid stale cached config.
5. Never enable anonymous read on a group containing private hosted repositories just to silence credential provider errors.

### 6.1. Cargo Caching config.json

Cargo caches registry indexes in `$CARGO_HOME/registry/index/`. Sonatype documents cases where an old cached `config.json` retains `auth-required: true` after admins disable the authenticated restriction. Cargo may keep demanding a credential provider despite server changes.

If you confirm this scenario, test using a fresh Cargo home. In controlled environments, you can delete/update that specific registry's cached `config.json` or give test runners a fresh `CARGO_HOME`. Do not wipe the entire Cargo home on shared developer/runner hosts without assessing impact. (Sonatype Support: https://support.sonatype.com/hc/en-us/articles/40361731066387-Troubleshooting-authenticated-registries-require-a-credential-provider-error-for-Cargo-Repositories)

## 7. Creating an Internal Crate and Declaring Metadata

Suppose the Platform team creates crate `acme-telemetry` version `0.8.0`:

~~~text
acme-telemetry/
├── Cargo.toml
├── README.md
├── LICENSE
└── src/
    └── lib.rs
~~~

`Cargo.toml`:

~~~toml
[package]
name = "acme-telemetry"
version = "0.8.0"
edition = "2021"
description = "Internal telemetry helpers for Acme services"
license = "MIT"
readme = "README.md"
repository = "https://git.example.org/platform/acme-telemetry"

[dependencies]
serde = { version = "1", features = ["derive"] }
~~~

`src/lib.rs`:

~~~rust
use serde::Serialize;

#[derive(Debug, Serialize)]
pub struct Metric {
    pub name: String,
    pub value: u64,
}

pub fn metric(name: impl Into<String>, value: u64) -> Metric {
    Metric {
        name: name.into(),
        value,
    }
}
~~~

Fields to review:

- `name`: crate identifier; the registry package name need not match the import module name.
- `version`: follows semantic versioning; never reuse a version for different content.
- `edition`: Rust edition; define MSRV and test on the matching toolchain.
- `description`, `license`, `readme`, `repository`: metadata for consumers and governance.
- `dependencies`: required runtime/build dependencies.

Registry crate names share a flat namespace. Organizational prefixes like `acme-` help avoid collisions with public packages. Verify owner, license, and name before release.

## 8. Publishing Crates to Nexus Hosted

### 8.1. Choosing the Registry Name

~~~toml
[registries]
nexus-publish = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }

[registry]
global-credential-providers = ["cargo:token"]
~~~

Cargo credentials need a matching `[registries.nexus-publish]` entry. `cargo publish` reads the API endpoint from `config.json` and requires credentials with hosted publish permission.

### 8.2. Pre-Publish Checks

~~~bash
cargo fmt --check
cargo test --all-targets
cargo package --list
cargo package
~~~

- `cargo fmt --check`: verifies formatting.
- `cargo test --all-targets`: runs tests across configured targets.
- `cargo package --list`: lists files included in the archive.
- `cargo package`: builds and validates the package archive locally.

Inspect the file list so secrets, local files, build outputs, or unintended data are excluded from the crate. With workspace/path dependencies, watch for warnings and ensure the crate can be consumed independently.

### 8.3. Publishing to a Specific Registry

In a protected release job:

~~~bash
cargo publish --registry nexus-publish
~~~

Pass `--registry` explicitly to avoid accidentally publishing to crates.io or a default registry. If `package.publish` is set in `Cargo.toml`, ensure the registry name is permitted by policy. Successful publish must be confirmed via read-back, not solely by exit code.

Nexus supports Cargo uploads via `cargo publish`; do not upload `.crate` files via the Browse UI or custom archive API calls. (Sonatype: https://help.sonatype.com/en/rust-cargo.html)

### 8.4. Do Not Overwrite Releases

Treat `name + version` as the release identity. If version `0.8.0` was published with bad packaging:

1. Check which crate and hash exist in hosted.
2. Block promotion if inside a release gate.
3. Fix the source, bump the version (e.g., `0.8.1`), test, and repackage.
4. Publish the new version.
5. Update consumer dependencies and lockfiles.
6. Record the link between the flawed release and its replacement.

Do not modify blob stores/databases directly and never reuse a version for different contents. If a severely broken release must be yanked, evaluate the impact on consumers without locked dependencies.

## 9. Consumers Reading Crates via Nexus Group

### 9.1. Consumer Project

An independent Rust application can declare:

~~~toml
[package]
name = "billing-service"
version = "0.1.0"
edition = "2021"

[dependencies]
acme-telemetry = { version = "0.8", registry = "nexus-internal" }
~~~

`nexus-internal` is the registry alias for reading internal crates in `.cargo/config.toml`. If replacing crates.io with the Nexus group, crates.io dependencies can keep their standard declarations.

### 9.2. Reading Group, Publishing Hosted

~~~toml
[registries]
nexus-internal = { index = "sparse+https://nexus.example.org/repository/cargo-public/" }
nexus-publish = { index = "sparse+https://nexus.example.org/repository/cargo-internal/" }

[registry]
global-credential-providers = ["cargo:token"]
~~~

Consumers resolve from the `cargo-public` group. Publishers upload to `cargo-internal` hosted. Read and publish identities use separate tokens/roles.

When internal crates are declared under the `nexus-internal` alias, `Cargo.lock` records that source. When changing registry URLs or aliases, review `Cargo.lock` diffs carefully; avoid implicit source rewrites during releases.

### 9.3. Running from an Isolated Cargo Home

To verify on a clean runner, set an isolated `CARGO_HOME`:

~~~bash
export CARGO_HOME="$(mktemp -d)"
cargo --version
rustc --version
cargo fetch --locked
cargo test --locked
~~~

A fresh Cargo home has no index/archive cache from previous developers or jobs. However, default config and credentials also live under Cargo home; the pipeline must generate a secret-free config and inject the read-only token afterward. Otherwise, a `registry not configured` error simply reflects missing config in the clean environment.

To verify a crate is installable:

1. Check out a clean consumer commit.
2. Use a clean Cargo home.
3. Configure the exact Nexus sparse group.
4. Provide a read-only token if the group requires auth.
5. Run `cargo fetch --locked` and `cargo test --locked`.
6. Inspect logs/network to confirm index/archives come through Nexus.

### 9.4. Cargo.lock and Reproducibility

`Cargo.lock` records versions, source registries, and checksums for registry packages. For binary applications, commit the lockfile so CI uses the exact dependency graph. For library crates, decide whether to commit the lockfile per project policy.

~~~bash
cargo metadata --locked --format-version 1
cargo tree --locked
cargo fetch --locked
~~~

- `--locked` enforces the existing lockfile and errors if changes are needed.
- `cargo metadata` outputs the dependency graph.
- `cargo tree` displays the package tree.
- `cargo fetch` downloads dependencies without replacing `cargo test`/build.

Do not delete `Cargo.lock` to "fix" registry errors in CI; doing so can pick different versions/sources and break reproducibility.

## 10. Source Replacement and Dependency Confusion

### 10.1. A crates.io Mirror Must Reflect the Same Source

When using:

~~~toml
[source.crates-io]
replace-with = "nexus-read"
~~~

Cargo treats Nexus as a mirror of crates.io. Source replacement is intended for mirrors containing packages equivalent to the original source; it is not a mechanism to override public crate names with custom code.

If an internal crate shares a name with a public package, do not place hosted and public proxy in the same group and rely on member order. Use an internal naming prefix or a separate alternate registry; keep private crates in a separate hosted repository and restrict access via a dedicated group.

### 10.2. Choosing a Model by Requirement

| Requirement | Design |
|---|---|
| Mirror/cache all of crates.io | Proxy + group; source replacement |
| Internal crates for selected teams | Separate hosted + alternate registry |
| Use both crates.io and internal crates | Multiple registry aliases; dependencies specify registry |
| Block direct crates.io access | Source replacement + network egress controls |
| Internal publish, group read | Two aliases and separate read/write identities |

Source replacement does not govern all build traffic. Git dependencies, path dependencies, build scripts, and non-Cargo tools can still make independent network connections. Policies requiring all dependencies to go through Nexus must inventory these sources and enforce egress controls in CI.

## 11. Yank/Unyank and Release Management

Nexus Cargo supports **yank** and **unyank** endpoints per Sonatype documentation. Use yank cautiously as it can break builds for consumers without pinned/locked dependencies. Never treat yank as a routine artifact deletion or rollback mechanism.

When yanking is necessary:

- Document a clear reason: critical bug, leaked secret, license/security incident, or wrong release.
- Notify owners/consumers and determine impact scope.
- Record version, source commit, checksum, and ticket.
- Build a replacement under a new version.
- Run consumer verification after updating dependencies.
- Only unyank with owner approval.

Native `cargo search` is not supported by Nexus. Use index metadata, repository UI, or another package catalog; do not use `cargo search` as a pass/fail criterion for Nexus Cargo repositories.

## 12. CI/CD and Release Evidence

### 12.1. Producer Pipeline

~~~mermaid
flowchart TD
    Tag["Protected tag / approved commit"] --> Toolchain["Pin Rust toolchain"]
    Toolchain --> Fmt["cargo fmt --check"]
    Fmt --> Test["cargo test --all-targets"]
    Test --> Package["cargo package + inspect"]
    Package --> Scan["Policy/security/license checks"]
    Scan --> Gate{"Release gate?"}
    Gate -->|No| Stop["Stop publish"]
    Gate -->|Yes| Publish["cargo publish --registry nexus-publish"]
    Publish --> Verify["Read back via Nexus group"]
    Verify --> Consumer["Independent cargo fetch/test"]
    Consumer --> Record["Save release evidence"]
~~~

### 12.2. Separating Credentials by Job

- PR builds: read-only token only if private dependencies require it; fork PRs receive no publish tokens.
- Main branch: test/package/scan; do not publish without passing the release gate.
- Protected tag: provide publisher token for the designated Cargo hosted repo.
- Consumer smoke: read-only token on the group, isolated Cargo home.
- Platform admin: create hosted/proxy/group, users/roles, and auth policies; never use in routine builds.

Cargo build scripts and procedural macros execute code during compilation. Never expose publish secrets during compile/test of untrusted code; supply publish tokens only in the final protected publish step.

### 12.3. Sample Release Job

~~~bash
set -euo pipefail

cargo --version
rustc --version
cargo fmt --check
cargo test --all-targets
cargo package --list
cargo package

# Token from secret store, granted only to protected release jobs.
test -n "$CARGO_REGISTRIES_NEXUS_PUBLISH_TOKEN"

cargo publish --registry nexus-publish
~~~

The script illustrates Bash. Windows CI requires equivalent PowerShell syntax. Never enable `set -x` after injecting secrets. `cargo package` validates the archive locally; only `cargo publish` sends the crate to hosted.

### 12.4. Retaining Release Evidence

Record crate name/version, registry/hosted URL, Git commit/tag, CI job ID, approver, `rustc`/`cargo` versions, target triples, build flags, test/package/scan results, archive checksum, upload timestamp, identity ID (never the token), read-back URL, `Cargo.lock` hash, and consumer test results.

## 13. Troubleshooting Common Issues

| Symptom | Possible Cause | Investigation |
|---|---|---|
| Registry Git protocol unsupported | URL does not use sparse or incompatible Nexus | Use `sparse+https` and verify Nexus >= 3.73 |
| HTTP 401 | Missing/wrong token, missing Basic/Bearer scheme, or secret not injected | Check provider, alias, credentials, and auth header |
| HTTP 403 on publish | Identity lacks hosted write permission | Check target hosted repo and write privileges |
| HTTP 403 on fetch | Insufficient read privilege on group/proxy/hosted | Test the exact endpoint with a read-only identity |
| `authenticated registries require a credential-provider` | Registry signals `auth-required` but Cargo lacks provider or has stale cached config | Configure `cargo:token`; inspect `config.json`/Cargo home |
| HTTP 404 index entry | Wrong URL, crate/version unpublished, group missing member | Check crate name, sparse index path, hosted/group |
| HTTP 404 `.crate` archive | Wrong `dl` URL, missing asset, or proxy response issue | Read `config.json`, check download URL and logs |
| Checksum mismatch | Index/archive out of sync, cache/storage/upstream issue | Stop build, compare checksums, and verify artifact |
| Old machine passes, clean CI fails | Local Cargo cache/config/credentials masking issue | Use isolated `CARGO_HOME` and read credentials |
| `cargo publish` targets wrong registry | Missing `--registry`, `registry.default`, or wrong alias | Explicitly pass `nexus-publish`; verify target |
| Internal crate missing via group | Hosted not a member, wrong group URL/permissions | Check hosted, member list, and roles |
| `cargo search` fails | Nexus does not support native Cargo search | Use index metadata/consumer fetch |
| Proxy fails to fetch public crate | Remote URL missing trailing slash, DNS/TLS/rate limit | Set `https://index.crates.io/` and inspect outbound logs |
| Yank breaks builds | Consumer did not lock version or picked yanked version | Restore dependency/unyank upon approval or bump version |

### 13.1. 401 and 403

- **401** usually relates to authentication: missing/wrong token, registry alias mismatch in credentials, missing Basic/Bearer scheme, or credential provider not enabled.
- **403** indicates the identity was recognized but lacks permissions: read group, publish hosted, yank, or unyank.

Never use an admin token to fix either. Test endpoints and privileges using the job's intended identity.

### 13.2. Sparse Index 404

The Cargo sparse protocol requires index entries matching registry path rules. Do not construct URLs by guesswork. Use Cargo logs/HTTP access logs to inspect `config.json`, index entry, and `.crate` URLs. If a private crate is unpublished, 404 is expected; if hosted has the package but group does not, check membership and read privileges.

### 13.3. Credential Provider and auth-required

When Nexus sends `auth-required: true`, Cargo needs a credential provider. If the repository option changes while Cargo caches an old `config.json`, a runner may keep failing. Use a fresh `CARGO_HOME` to confirm server-side changes before clearing user caches.

### 13.4. TLS and Internal CAs

Use HTTPS and a valid CA chain. If Nexus uses an internal CA, install the CA into the runner/OS trust store per policy. Never disable TLS verification or switch to HTTP to bypass certificate errors. Cargo must protect tokens sent over HTTPS.

## 14. Practice Exercises

### Exercise 1 — Setting Up a Group Read Registry

The organization has:

- `cargo-crates-io-proxy`: proxy to `https://index.crates.io/`
- `cargo-internal`: hosted for internal crates.
- `cargo-public`: group containing both repositories.

Requirements:

1. Create `.cargo/config.toml` with a sparse registry alias and `crates.io` source replacement.
2. Use a clean Cargo home on the runner.
3. Fetch a public crate and verify requests route through Nexus.
4. Fetch an internal crate if present in the group.
5. Run `cargo test --locked`.

**Guidance:** Use `sparse+https` with a trailing slash; `replace-with` applies to the `crates-io` source; configure read identity; do not use Git protocol.

### Exercise 2 — Publishing an Internal Crate

Create crate `acme-telemetry` version `0.8.0`:

1. Verify `Cargo.toml`, license, README, and dependencies.
2. Run fmt/test/package.
3. Configure a `nexus-publish` alias pointing to hosted.
4. Provision a publisher token in protected CI.
5. Run `cargo publish --registry nexus-publish`.
6. Verify the crate via hosted and group.

**Expected outcome:** Published only via hosted, read-back via group, versions never overwritten, commit/hash/job ID saved.

### Exercise 3 — Fixing Credential Provider Errors

Nexus returns `auth-required` and Cargo reports `authenticated registries require a credential-provider`. Identify `global-credential-providers` config, credentials registry name, token scheme, and how a fresh `CARGO_HOME` rules out stale cached `config.json`.

### Exercise 4 — Analyzing Source Replacement

A project uses `replace-with = nexus-read`, yet internal crate `acme-telemetry` cannot be found. Explain why `crates.io` source replacement does not automatically turn internal hosted into an alternate registry. Propose declaring `nexus-internal` and setting `registry = nexus-internal` on the dependency, or an appropriate group.

### Exercise 5 — Secure CI Plan

Design three jobs: PR test (read-only), release publish (hosted write), and consumer smoke (group read). Detail how to pin the Rust toolchain, prevent passing tokens to fork PRs, store `Cargo.lock`/hashes, and handle publish timeouts/existing versions.

## 15. Acceptance Checklist

- [ ] Nexus supports Cargo (>= 3.73.0 per docs) and Cargo client is compatible.
- [ ] Confirmed sparse-only; no Git index configured.
- [ ] Hosted/proxy/group match format; proxy remote URL is `https://index.crates.io/` with trailing slash.
- [ ] Group member order and private crate visibility match policy.
- [ ] Cargo config uses `sparse+https` and exact endpoints.
- [ ] Explicitly chose `crates-io` source replacement or alternate registry.
- [ ] Cargo credentials use the proper Basic/Bearer scheme; credential provider enabled when required by registry.
- [ ] Tokens stored in credential store/secret store, never committed or printed in logs.
- [ ] `auth-required` in `config.json` matches anonymous/auth policy; tested with clean Cargo home.
- [ ] Publisher only writes to hosted; consumers only read from group.
- [ ] Crate passes fmt/test/package prior to `cargo publish`.
- [ ] Uploads use only `cargo publish --registry`, not UI/REST component uploads.
- [ ] Read-back via group succeeds; consumer runs `cargo fetch --locked` and tests.
- [ ] `Cargo.lock`, crate version, toolchain, and checksum saved as release evidence.
- [ ] Native `cargo search` is not used as a Nexus support criterion.
- [ ] Yank/unyank follows approval and consumer impact assessment.
- [ ] TLS/CA valid; runbook exists for 401/403/404, checksum mismatch, and `auth-required`.

## Official References

1. [Sonatype — Rust / Cargo Repositories](https://help.sonatype.com/en/rust-cargo.html): Cargo hosted/proxy/group, sparse-only, upload, auth, and limits.
2. [Sonatype — Service Account Tokens](https://help.sonatype.com/en/service-account-tokens.html): Basic/Bearer token formats for Cargo.
3. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Restrict repository content to authenticated users and `auth-required`.
4. [Sonatype Support — Cargo credential-provider error](https://support.sonatype.com/hc/en-us/articles/40361731066387-Troubleshooting-authenticated-registries-require-a-credential-provider-error-for-Cargo-Repositories): cached `config.json` and credential-provider errors.
5. [The Cargo Book — Configuration](https://doc.rust-lang.org/cargo/reference/config.html): registry aliases, source replacement, and credential configuration.
6. [The Cargo Book — Registry Authentication](https://doc.rust-lang.org/cargo/reference/registry-authentication.html): credential providers and token handling.
7. [The Cargo Book — Registries](https://doc.rust-lang.org/cargo/reference/registries.html): alternate registries and source replacement.
8. [The Cargo Book — Registry Index](https://doc.rust-lang.org/cargo/reference/registry-index.html): registry index, sparse protocol, and index format.
9. [The Cargo Book — Publishing](https://doc.rust-lang.org/cargo/reference/publishing.html): package validation and `cargo publish` workflow.
