# Evaluating Conan, Conda, Composer, and RubyGems by Ecosystem

> **Chapter:** Extensible Formats
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Evaluating package models, metadata, clients, Nexus compatibility, security, and CI/CD for Conan, Conda, Composer, and RubyGems.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Describe the package models and distribution workflows of all four ecosystems.
2. Distinguish package identity, metadata, dependency resolution, and platform variants.
3. Evaluate Nexus native format support for the exact version, edition, and repository types.
4. Select hosted/proxy/group or dedicated services suited to each client.
5. Design publishing, consumption, caching, authentication, integrity, and backups.
6. Build PoCs and decision matrices grounded in end-to-end testing.

## 2. Four Ecosystems Solving Four Different Problems

Conan, Conda, Composer, and RubyGems all manage dependencies, yet they do not share protocols or artifact units.

| Ecosystem | Primary Objects | Package Identity | Metadata/Resolve | Client |
| --- | --- | --- | --- | --- |
| **Conan** | C/C++ recipes and binary packages | Recipe reference, revision, package ID/revision | Recipe, settings, options, compiler/architecture | conan CLI |
| **Conda** | Python, native libraries, data science environments | Name, version, build string, platform/subdir | Channel, repodata, and package metadata | conda, mamba, micromamba |
| **Composer** | PHP libraries/applications | vendor/package and version constraints | composer.json, repository metadata, dist/source, lockfile | composer CLI |
| **RubyGems** | Ruby libraries/gems | Gem name, version, platform | Gem specification, index/compact index, gem archive | gem, bundle |

### 2.1. Characteristics to Note

- **Conan:** The same recipe/version can yield multiple binaries for GCC/Clang/MSVC, Linux/Windows, x86_64/ARM64, Debug/Release, and different options. Storing only the recipe does not satisfy consumers needing binaries.
- **Conda:** Channels have platform subdirectories and metadata for the solver to locate packages. Storing package files without updating repodata can leave clients unable to find them.
- **Composer:** Clients read repository metadata and download dist archives or VCS sources. `composer.lock` locks resolved versions/references.
- **RubyGems:** Clients require gem payloads alongside specifications/index and compatible APIs. An HTTP endpoint serving static files is not automatically a gem server.

**Implication:** Do not assume Nexus supports full hosted/proxy/group for a format just because it supports Maven/npm/Docker. Verify native formats and each repository type in the deployed version/edition.

## 3. Native Formats vs. Generic File Storage

| Support Level | Meaning | Required Evidence |
| --- | --- | --- |
| **Native hosted** | Nexus understands the format and publishes/consumes via protocol | Repository format/type, successful client publish and download |
| **Native proxy** | Nexus understands requests and caches metadata/content from remote | Remote URL, cache behavior, and upstream test |
| **Native group** | Nexus aggregates repositories of the same format | Member config, resolution test, metadata behavior |
| **Generic/raw hosted** | Stores files by path without understanding package semantics | File upload/download; metadata managed by an external system |
| **External package service** | Dedicated service provides the protocol | API contract, auth, consistency, cache, and owner |

Generic/raw hosted does not automatically generate package indexes, dependency solvers, revision APIs, upload protocols, or metadata refreshes. If using generic storage, define who generates metadata, who updates indexes, and which clients consume packages.

### 3.1. Nexus Verification Framework

For each ecosystem, check:
1. Is the native format supported in the current Nexus version?
2. Are hosted, proxy, and group available? Are there edition/license limits?
3. Which client versions are compatible? What are the endpoint/authentication schemes?
4. How are metadata/indexes/repodata generated and cached?
5. Does publishing automatically create revision/version metadata?
6. Are appropriate RBAC, routing, immutability, and cleanup available?
7. Does backup/restore include both payloads and metadata?
8. Does Sonatype support cover the planned format/plugin/API?

Do not label a generic repository as Conan hosted or RubyGems proxy if it does not implement the corresponding protocol.

## 4. Conan: Recipes, Revisions, and Binary Compatibility

Conan manages C/C++ dependencies using recipes and binary packages. General reference format:

```text
name/version@user/channel
zlib/1.3.1
company-compression/2.4.0@acme/stable
```

- **Recipe:** describes how to fetch sources, build, package, and declare dependencies.
- **Recipe revision (RREV):** identifies a revision of the recipe.
- **Package ID:** binary variant determined by settings/options/dependency configuration.
- **Package revision (PREV):** identifies a revision of a binary package.

A project may require an exact recipe while no binary exists for the current compiler/profile. Conan may need to build from source or download a compatible binary.

### 4.1. Profiles Affect Outcomes

Profiles describe build/host environments:

```ini
[settings]
os=Linux
arch=x86_64
compiler=gcc
compiler.version=13
compiler.libcxx=libstdc++11
build_type=Release
```

Illustrative example; valid values depend on Conan version/toolchain. Linux/GCC and Windows/MSVC runners may need different binaries for the exact same package name/version.

### 4.2. Remotes and Client Workflow

General commands for Conan 2:

```bash
conan --version
conan remote list
conan remote add company-conan https://conan.example.internal
conan remote login company-conan "$CONAN_USER" -p "$CONAN_TOKEN"
conan install . -pr:h=profiles/linux-gcc13 -pr:b=default
conan upload "company-compression/2.4.0@acme/stable" --remote=company-conan --all
```

Upload/auth syntax and options vary across Conan 2.x; verify your actual CLI version. Never leave tokens in history or logs. The remote must support recipe/revision and binary package semantics for resolution/upload to work.

### 4.3. Nexus and Conan

If a Nexus version/edition lacks native Conan format support, raw hosted can store exports/archives, but does not automatically provide:
- Conan remote API and authentication flows;
- Recipe revisions, package IDs, and package revisions;
- Binary lookups by profile/settings/options;
- Publish semantics compatible with Conan upload commands;
- Metadata for clients to resolve dependency graphs.

In that case, evaluate a Conan 2-compatible server/repository service or a platform with native support. Nexus generic can retain supplementary release bundles/exports, while consumers require a true Conan remote.

### 4.4. Conan PoC Criteria

| Criterion | Test |
| --- | --- |
| Recipe/RREV | Publish two recipe revisions and resolve the right revision |
| Package ID/PREV | Publish Linux/Windows binaries, pull by profile |
| Remote auth | Read identity cannot upload |
| Search/list | Search reference, version, and revision |
| Binary cache | Compare warm cache vs. cold cache |
| Immutability | Test re-uploading a release reference |
| Backup/restore | Restore and install using a clean client |

**Assessment:** Conan suits C/C++ workflows requiring binary management per compiler/platform. Only choose Nexus as the primary remote when full native format/protocol support is confirmed.

## 5. Conda: Channels, Subdirs, and Repodata

Conda packages are typically archives with name, version, build string, dependencies, and platform. Channel structure:

```text
acme-channel/
├── linux-64/
├── linux-aarch64/
├── osx-64/
├── osx-arm64/
├── win-64/
└── noarch/
```

Channel metadata, such as `repodata.json` or formats matching the Conda version, describes packages for the solver. Packages may be `.conda` or legacy `.tar.bz2` archives.

**A channel is not merely a directory of files.** Uploading packages without updating the index can prevent the solver from finding them or cause it to pick the wrong package.

### 5.1. Channel Priority and Platforms

The Conda solver evaluates package name/version/build, dependencies, platform/subdir, channel priority, and environment constraints. Example:

```yaml
channels:
  - https://conda.example.internal/conda-forge/
  - https://conda.example.internal/acme/
channel_priority: strict
dependencies:
  - python=3.12
  - numpy
  - zlib
```

Strict channel priority carries Conda-specific semantics, which are not equivalent to Nexus group member order. Clients may select different packages when channel order or subdirs change.

### 5.2. Build and Publish

Example `conda-build`:

```bash
conda --version
conda info
conda config --show channels
conda build recipe/
conda build recipe/ --output
```

Publishing packages requires a channel server supporting uploads and metadata refreshes. Upload tools depend on the server. Upload tools built for Anaconda Cloud are not generic commands for arbitrary Nexus endpoints. For self-hosted channels, use the API/client published by the channel server.

### 5.3. Nexus and Conda

If Nexus lacks a native Conda repository, generic hosted storing `.conda` or `repodata.json` does not automatically guarantee:
- Uploads update metadata and subdir indexes;
- Repodata patching/package removal works;
- Proxy caches keep metadata/packages synchronized;
- Client auth and upload APIs match Conda tooling;
- Channel priority and solver behavior are preserved.

You can use a dedicated channel server or Conda channel management service. Nexus generic/raw can store environment snapshots or release bundles, but cannot replace a channel server if a dedicated metadata/API layer is missing.

### 5.4. Conda PoC Criteria

| Criterion | Test |
| --- | --- |
| Channel/subdir | Resolve on Linux-64, Win-64, and noarch |
| Repodata generation | Upload then query index |
| Metadata refresh | Add new version, verify with clean client |
| Channel priority | Same package in two channels |
| Integrity | Package hash matches metadata |
| Publish | CI uploads via service identity |
| Retention | Cleanup does not corrupt index |
| Offline | Resolve from internal channel when upstream is down |

**Assessment:** Conda requires a channel server that understands platform layouts and metadata. Raw file storage only suits bundles/backups when client workflows are managed separately.

## 6. Composer: PHP Packages, Repository Metadata, and Lockfiles

Composer manages PHP packages named as:

```text
vendor/package
acme/http-client
symfony/console
```

`composer.json` describes the package, version/source, PHP/extension requirements, and dependencies. `composer.lock` records resolved versions/references for reproducible installs.

Package sources can be Packagist, Composer repositories, VCS, artifact archives, or path repositories.

### 6.1. Metadata, Dist, and Source

Composer repositories typically serve metadata such as packages/provider files or metadata following the Composer schema. Metadata points to dist archives or VCS sources along with dependencies/version constraints.

Example:

```json
{
  "repositories": [
    {
      "type": "composer",
      "url": "https://composer.example.internal/"
    }
  ],
  "require": {
    "acme/http-client": "^3.2"
  }
}
```

Composer enforces repository priority and canonical repository rules. A canonical repository can stop same-named packages from falling through to lower-priority repositories when absent from the canonical source, depending on version/configuration. Test this to defend against dependency confusion.

### 6.2. Client Workflow

```bash
composer --version
composer validate
composer update --no-interaction
composer install --no-interaction --prefer-dist
```

- `composer update` re-resolves constraints and usually modifies the lockfile.
- `composer install` uses the lockfile to install locked versions.
- `composer validate` checks metadata structure.
- `--prefer-dist` prefers archives when provided by the repository; it does not guarantee every package has a dist.

In release/production CI, commit the lockfile and run `install` instead of re-resolving unlocked constraints.

### 6.3. Nexus and Composer

If Nexus lacks native Composer format support, generic hosted can store ZIPs/tarballs but does not automatically generate Composer metadata, does not turn Git repositories into Composer repositories, and clients still require compatible metadata endpoints and dist URLs. Auth and metadata/archive caching must remain consistent.

You can use a private Composer repository service, a metadata generator like Satis, or a dedicated service. Nexus generic/raw can store archives, provided you define who generates metadata, operates the endpoint, and updates the package index.

### 6.4. Composer PoC Criteria

| Criterion | Test |
| --- | --- |
| Metadata | Composer reads packages/provider metadata |
| Canonical/priority | Internal packages do not fall back to public against policy |
| Dist archive | Archive URL downloads via read identity |
| VCS source | Source cloning works if permitted by policy |
| Lockfile | Install uses exact locked versions/references |
| Auth | Tokens do not leak into logs |
| Cache | New metadata is not stale |
| Publish | Release package and update metadata |
| Backup | Restore metadata and dist together with intact references |

**Assessment:** Composer suits PHP projects requiring private package repositories and lockfile reproducibility. Storing archives in Nexus alone does not build a full Composer registry.

## 7. RubyGems: Gems, Specifications, and Indexes

RubyGems distributes libraries/applications as `.gem` files. Metadata contains name, version, platform, dependencies, and Ruby/RubyGems requirements.

```text
acme-logging-2.4.1.gem
rails-7.x.gem
nokogiri-<version>-<platform>.gem
```

Bundler uses `Gemfile` and `Gemfile.lock` to resolve the dependency graph. Projects can point to RubyGems.org or a private gem server.

### 7.1. Gem Server Protocol

RubyGems clients require protocol endpoints/indexes, not just `.gem` files. A gem server provides gem payloads, specifications/compact indexes, upload/push APIs, dependency metadata, and authentication.

Example Gemfile:

```ruby
source "https://gems.example.internal" do
  gem "acme-logging", "~> 2.4"
end
```

With multiple sources, Bundler performs source scoping and warns about dependencies pulled from multiple sources. Declare sources explicitly so internal gems do not fall back to RubyGems.org against policy.

### 7.2. Build, Publish, and Install

```bash
ruby --version
gem --version
bundle --version
gem build acme-logging.gemspec
gem install acme-logging --source https://gems.example.internal
gem push acme-logging-2.4.1.gem --host https://gems.example.internal
```

`gem push` only works if the server supports the RubyGems upload API and server-compatible credentials. A Nexus Raw hosted URL does not automatically act as a RubyGems push endpoint. Production Bundler workflows typically run `bundle install` against `Gemfile.lock`.

### 7.3. Nexus and RubyGems

If Nexus lacks a native RubyGems repository, generic hosted can store `.gem` files but does not provide gem indexes/specifications or push APIs. Consider a RubyGems-compatible private gem server; Nexus generic/raw stores archives only when the architecture calls for it.

If using an adapter, specify paths/package naming/release manifests, who generates and refreshes indexes, who handles upload/auth APIs, lockfiles/integrity, caching, cleanup, and backups.

### 7.4. RubyGems PoC Criteria

| Criterion | Test |
| --- | --- |
| Gem download | `gem install` fetches the exact package |
| Specification/index | Remote list and Bundler resolve versions |
| Upload API | `gem push` publishes to the private source |
| Auth | Separate read/push tokens |
| Platform variants | Correct platform gem resolved |
| Lockfile | `bundle install` is reproducible |
| Source isolation | Internal gems do not fall back to public |
| Integrity | `.gem` hash matches release record |
| Metadata refresh | New versions appear |
| Restore | Restore index alongside payloads |

**Assessment:** RubyGems requires a private gem server with compatible indexes and upload APIs. Plain file hosting does not satisfy the full protocol.

## 8. Comprehensive Comparison

| Criterion | Conan | Conda | Composer | RubyGems |
| --- | --- | --- | --- | --- |
| Units to preserve | Recipe + binary revisions | Archive + channel metadata/subdir | Metadata + dist/source | Gem + specs/index/API |
| Platform sensitivity | Very high | High | Depends on PHP/extensions | Has platform gems |
| Critical metadata | RREV, package ID, PREV | Repodata/channel index | packages/provider metadata | Specs/compact index |
| Reproducibility | Profile, recipe/revisions | Environment lock/spec and build string | composer.lock | Gemfile.lock |
| Publish | Conan remote API | Channel server/upload tooling | Composer repository publisher | RubyGems push API |
| Raw fallback | Bundle/export | Channel snapshot/archive | ZIP/dist archive | Gem archive |

### 8.1. Decision Matrix with Nexus

This is a verification framework, not a feature guarantee across every Nexus version/edition:

| Ecosystem | Native Capability to Prove | If Missing | Decision Condition |
| --- | --- | --- | --- |
| Conan | Remote API, recipe/binary revisions, auth | Conan-compatible service; Nexus keeps auxiliary bundles | Client installs binaries matching profile |
| Conda | Channel, subdir, repodata, upload/index refresh | Conda channel server; Nexus keeps snapshots/archives | Solver works internally, metadata consistent |
| Composer | Metadata, dist/source, auth, publish | Private Composer repository service; Nexus stores archives | End-to-end install/publish |
| RubyGems | Index/specs, push API, auth | RubyGems-compatible server; Nexus stores gem archives | End-to-end Bundler/gem client operation |

Do not pick generic/raw solely to have an internal URL. If developers still resolve dependencies from the Internet or rely on external registries for metadata, source governance has not been achieved.

## 9. Repository Selection Workflow

### Step 1 — Gather Requirements

Document languages/runtimes, public/internal/partner packages, platform variants, offline requirements, publish needs, retention, rollback, owners, and permissions.

### Step 2 — Validate Client Workflows

Use representative clean consumers: Conan version/profile/remote; Conda/mamba version/environment; Composer version/lockfile; Ruby/Bundler/RubyGems version/Gemfile.lock. Test resolution, installation, and publishing using real credentials in a lab.

### Step 3 — Verify Native Support

1. Check supported formats/repository types on the exact installed release.
2. Check hosted/proxy/group and edition/license.
3. Verify API, auth, and metadata behavior.
4. Review cache, routing, size, and concurrency limits.
5. Confirm Sonatype support coverage for the proposed configuration.

If native support is missing, run a PoC with a dedicated service/adapter before falling back to raw storage.

### Step 4 — Design Sources and Permissions

Separate hosted/private services for publishing, proxies for upstream caching when supported natively, groups for unified reads if available, and generic bundles for exports/archives. Separate read, publish, and admin identities.

### Step 5 — Test Collisions and Fallbacks

Test internal-only packages, public-only packages, colliding name/version with differing digests, updated metadata after caching, and yanked/revoked packages still in local caches. Prove internal packages do not fall back to public against policy.

### Step 6 — Backup and Restore

Back up payloads, metadata/indexes/repodata/specifications, repository configs, permissions, and release records. After restoring, run actual resolution/installation from a clean client. Checking that blobs exist is insufficient; metadata must point to the exact payloads.

## 10. Cross-Ecosystem Security

### 10.1. Namespaces and Trusted Sources

- Reserve clear internal namespaces with designated owners.
- Prevent internal packages from falling back to public against policy.
- Configure source priority/canonical policies on clients; member order only applies within corresponding native groups.
- Review package names, versions, upstream sources, maintainers, and provenance.
- Separate endpoints/teams for sensitive packages or distinct license requirements.

### 10.2. Credentials and Permissions

| Role | Appropriate Permissions |
| --- | --- |
| Developer/CI consumer | Read required repositories/groups |
| Build publisher | Upload to team's hosted/private service |
| Scanner | Read packages and record scan evidence in scanning system |
| Repository administrator | Manage remotes, members, roles, retention |
| Production deploy | Read approved artifacts/versions |

Never share admin tokens with build jobs. Use short-lived credentials, secret managers, and audit logs.

### 10.3. Integrity, Signatures, and Provenance

- Compute SHA-256/SHA-512 on final artifacts and store an independent baseline.
- Verify checksums from trusted sources; checksums fetched from the same endpoint do not authenticate the publisher.
- Sign artifacts/manifests per ecosystem and trust policy when required.
- Retain SBOMs/provenance bound to exact digests/revisions.
- Do not treat lockfiles, package signatures, or repository caches as sole proof of safety.

Conan revisions, Conda package metadata, Composer lockfiles, and RubyGems specifications solve different parts of the problem; no single digest replaces the entire trust chain.

### 10.4. Licenses and Vulnerabilities

Scanning must account for transitive dependencies, platform variants, and built packages: Conan has dependency graphs/binaries by profile; Conda has package builds/subdirs/native libraries; Composer has PHP packages/platform requirements/extensions; RubyGems has gem dependencies/Ruby versions/platforms. Define severity/license policies, exception owners/expirations, and re-scan schedules when CVE databases update.

## 11. End-to-End CI/CD

```mermaid
flowchart TD
    SRC["Source + lock/recipe/environment"] --> RES["Resolve via internal endpoint"]
    RES --> BUILD["Build/package"]
    BUILD --> TEST["Unit/integration/platform tests"]
    TEST --> META["Validate metadata + dependency graph"]
    META --> SEC["SBOM/SCA/license/secret checks"]
    SEC --> HASH["Hash/sign/provenance"]
    HASH --> GATE{"Release policy PASS?"}
    GATE -->|"No"| STOP["Stop + retain evidence"]
    GATE -->|"Yes"| PUB["Publish to hosted/private service"]
    PUB --> READ["Re-download using read identity"]
    READ --> VERIFY["Verify bytes, metadata, source"]
    VERIFY --> DEPLOY["Deploy approved version"]
```

### 11.1. Build Once

If build and publish run in separate jobs, pass the same immutable candidate or enforce reproducible builds and verify digests. Never arbitrarily rebuild after scanning/signing and publish a different output.

### 11.2. Separating Endpoints and Credentials

- Resolve dependencies using the read endpoint.
- Publish using the hosted/private service with a write identity.
- Production consumers use read-only identities.
- Metadata/channels/indexes are managed by the repository service owner.
- Never embed write tokens inside archives, images, or logs.

### 11.3. Post-Publish Verification

Use a clean client and a read-only identity: Conan checks recipes/revisions and binary profiles; Conda checks channel indexes/subdirs/platforms; Composer checks metadata/dist/source; RubyGems checks gem payloads/specifications/indexes. Compare versions/references/digests and run real install/resolve tests. HTTP upload success does not prove consumers can install the package.

## 12. Common Errors

| Symptom | Ecosystem | Investigation |
| --- | --- | --- |
| Recipe exists but matching binary missing | Conan | Profile/settings/options, package ID, RREV/PREV |
| Wrong compiler/architecture downloaded | Conan | Host/build profile, toolchain |
| Package uploaded but solver cannot find it | Conda | Repodata/subdir, channel layout, refresh |
| Linux resolves but Windows fails | Conda | `win-64`, `noarch`, and platform constraints |
| Composer cannot find package | Composer | Repository metadata/provider, canonical priority, auth |
| Lockfile points to old URL | Composer | `composer.lock`, dist/source reference, cache |
| Gem archive exists but install fails to find it | RubyGems | Specifications/index, endpoint protocol |
| `gem push` returns 404/405 | RubyGems | Does the server support the RubyGems upload API? |
| Public package chosen over internal | All | Namespace, source priority, canonical/routing policy |
| Upload succeeds but resolution fails | All | Does metadata/index reference the right payload? |
| Local works but clean CI fails | All | Local cache, credentials, config, endpoint |
| Blobs restored but packages fail to install | All | Were metadata/index/repodata/specs restored consistently? |

### 12.1. Investigation Workflow

1. Record the ecosystem, client version, package reference/version/platform, and build ID.
2. Confirm the exact endpoint the client calls.
3. Check whether metadata/index exists and lists the package.
4. Confirm the payload exists and its digest matches metadata.
5. Check credentials, roles, routing, source priority, and upstreams.
6. Use a clean cache to isolate server issues from local caches.
7. If native support is absent, identify the responsible protocol service; do not modify raw paths arbitrarily.
8. Save evidence before invalidating caches or rebuilding indexes.

## 13. Hands-On Exercise: Evaluation Matrix

### Prerequisites

- Read access to the Nexus lab and knowledge of the deployed version/edition.
- Sample projects for each ecosystem.
- Clients at the right versions and clean runners/caches.
- Never use production packages/credentials to test collisions.
- Ability to create lab repositories/services or administrator support for the PoC.

### Step A — Survey Native Support

| Format | Native Support? | Hosted | Proxy | Group | Version/Edition/Limitations | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| Conan | Unconfirmed | Unconfirmed | Unconfirmed | Unconfirmed | Fill in | Docs/Sonatype support |
| Conda | Unconfirmed | Unconfirmed | Unconfirmed | Unconfirmed | Fill in | Docs/Sonatype support |
| Composer | Unconfirmed | Unconfirmed | Unconfirmed | Unconfirmed | Fill in | Docs/Sonatype support |
| RubyGems | Unconfirmed | Unconfirmed | Unconfirmed | Unconfirmed | Fill in | Docs/Sonatype support |

Do not change "Unconfirmed" to "Yes" just because a file uploaded successfully to a generic repository.

### Step B — Client Testing

For each ecosystem, configure the internal endpoint; resolve an allowed public package; resolve an internal package; publish a lab package with a write identity; re-download/install with a clean read identity; compare metadata/version/digest; and test invalid credentials and non-existent packages.

### Step C — Collisions and Caching

Create the same package name/version in two lab sources with different bytes. Prove the internal source takes precedence or the public source is blocked by policy. Change upstream metadata, observe caches, lockfiles/repodata/indexes, and test with a clean client cache.

### Step D — Backup/Restore

Back up metadata and payloads; restore to the lab; query using the exact client; resolve dependencies and download archives/binaries; compare digests against release records.

### Decision Sheet

| Criterion | Suggested Weight | Conan | Conda | Composer | RubyGems |
| --- | ---: | --- | --- | --- | --- |
| Native protocol/client support | 25% | Fill in | Fill in | Fill in | Fill in |
| Metadata/revision correctness | 20% | Fill in | Fill in | Fill in | Fill in |
| Security/source isolation | 20% | Fill in | Fill in | Fill in | Fill in |
| Publish/CI integration | 15% | Fill in | Fill in | Fill in | Fill in |
| Cache/performance | 10% | Fill in | Fill in | Fill in | Fill in |
| Backup/restore/supportability | 10% | Fill in | Fill in | Fill in | Fill in |

Weights are only workshop suggestions; adjust for platform coverage, release cadence, compliance, and operational cost.

## 14. Selection Recommendations

### 14.1. Choose Native Repositories When

Clients use the endpoint directly without unsupported adapters; metadata/indexes update properly automatically; publish/auth/cache work end-to-end; version/edition support is clear; and backup/restore has been tested.

### 14.2. Use a Dedicated Service When

- Conan needs recipe revisions and binary IDs;
- Conda needs channel/subdir/repodata generation;
- Composer needs metadata providers and dist/source management;
- RubyGems needs specs/indexes and push APIs.

Nexus can still manage ecosystems it natively supports while dedicated services manage other formats. Multi-registry setups with clear owners are usually easier to operate than forcing every format into generic repositories and maintaining custom protocols.

### 14.3. Generic/Raw Fits When

- Storing release bundles/export snapshots;
- Storing archive backups;
- Distributing offline toolchains per custom manifests;
- Storing build reports, checksums, SBOMs, and provenance;
- Consumers download via HTTP file URLs or documented custom workflows.

Generic/raw does not replace native package registries when required metadata/indexes/APIs are missing.

## 15. Operations Checklist

- [ ] Recorded actual ecosystems, client versions, and package references.
- [ ] Verified native formats on the exact Nexus version/edition.
- [ ] Distinguished native hosted/proxy/group from generic/raw storage.
- [ ] Endpoints/auth are supported by ecosystem clients.
- [ ] Metadata/indexes/repodata/specifications update and cache properly.
- [ ] Internal packages do not fall back to public against policy.
- [ ] Versions/revisions/platforms/subdirs match each ecosystem.
- [ ] Publish and consume use separate least-privilege identities.
- [ ] Lockfiles/environments/recipes/profiles retained alongside release evidence.
- [ ] Checksums/signatures/provenance bound to final artifacts.
- [ ] SCA/license/secret scans and exception policies applied.
- [ ] CI builds once, publishes the exact candidate, and reads back with a consumer identity.
- [ ] Back up payloads alongside metadata/indexes/configs.
- [ ] Restores tested with clean clients and real resolution/installation.
- [ ] Owners/support responsibilities assigned for adapters/services where native support is missing.
- [ ] Never claim a generic repository is a native format without proving protocol compliance.

## 16. References

Cross-check documentation for the exact versions of tools and Nexus being deployed:

1. [Conan 2 — Revisions](https://docs.conan.io/2/tutorial/versioning/revisions.html): recipe revisions, package IDs, and package revisions.
2. [Conan 2 — Remotes](https://docs.conan.io/2/reference/commands/remote.html): remotes, authentication, and source management.
3. [Conan 2 — Upload](https://docs.conan.io/2/reference/commands/upload.html): publishing recipes and binaries.
4. [Conda — Custom channels](https://docs.conda.io/projects/conda/en/latest/user-guide/tasks/create-custom-channels.html): channel layout and metadata.
5. [Conda — Channels](https://docs.conda.io/projects/conda/en/latest/user-guide/concepts/channels.html): channel priority and package sources.
6. [Composer — Repositories](https://getcomposer.org/doc/05-repositories.md): Composer metadata and sources.
7. [Composer — Private packages](https://getcomposer.org/doc/articles/handling-private-packages.md): auth/private package sources.
8. [Composer — Basic usage](https://getcomposer.org/doc/01-basic-usage.md): `composer.json`, `composer.lock`, install/update.
9. [RubyGems Guides](https://guides.rubygems.org/): gem build, server, install, and push.
10. [Bundler — Gemfile](https://bundler.io/man/gemfile.5.html): sources, dependencies, and `Gemfile.lock`.
11. [Sonatype Nexus Repository Help](https://help.sonatype.com/en/): formats, repository types, versions/editions, and installation limits.

## 17. Summary

Conan, Conda, Composer, and RubyGems all manage dependencies, yet **their metadata, package identities, and distribution protocols differ**. Conan needs recipes plus binaries by profile; Conda needs channel metadata and subdirs; Composer needs repository metadata plus dist/source; RubyGems needs gem payloads plus specifications/indexes and compatible APIs. Repository decisions must be grounded in end-to-end client workflows, not merely whether Nexus can store a file with the matching extension.

When evaluating Nexus, verify native formats, hosted/proxy/group, auth, metadata, caching, publishing, and restore for the exact version/edition. Where native support is missing, choose a dedicated service or an adapter with a clear owner; Nexus generic/raw should only hold bundles/archives when custom metadata and consumer workflows exist. A successful PoC must prove developers/CI can resolve, publish, re-download, and reproduce dependency graphs from controlled internal sources.
