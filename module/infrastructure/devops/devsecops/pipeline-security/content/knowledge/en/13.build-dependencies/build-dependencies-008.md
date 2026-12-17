# Protecting Package Source Configurations from Unexpected Modification

In the `DEVSECOPS_PIPELINE_SECURITY` module, package source configurations dictate where the pipeline fetches libraries, plugins, build tools, and images. A small change in `.npmrc`, `pip.conf`, `settings.xml`, `NuGet.Config`, Gradle configs, container registry configs, or runner environment variables can redirect dependency downloads to a different server. When that happens, the pipeline can receive spoofed packages, poisoned dependencies, or out-of-policy versions without any obvious change in application code.

Package sources are part of the build's trust boundary. Teams must protect registry endpoints, rules mapping packages to sources, TLS and proxy configurations, access credentials, and the precedence order across repository, user, OS, and CI environment configurations. The goal is to ensure every package is fetched from an approved source, connections are authenticated, write permissions are restricted, and every configuration change can be reviewed, detected, and audited.

## 1. What Do Package Source Configurations Control?

Package managers typically have multiple settings tied to download sources. Not only the registry URL matters; source-selection rules and authentication settings can also alter dependency resolution results.

| Configuration Component | Examples | Security Impact |
|---|---|---|
| Registry/index URL | npm registry, Python package index, Maven repository, NuGet feed | Determines which server supplies packages and metadata |
| Package scope/mapping | `@acme` namespace, package source mapping, group-to-repository rules | Determines which source provides a package or group of packages |
| Mirror/proxy | Internal repository manager, cache proxy, `mirrorOf` mirror | Intermediary for fetching and storing dependencies; can alter content or metadata if controlled |
| Source precedence order | Primary index, extra index, fallback registry | Can cause an identically named package to be picked from an unexpected source |
| TLS and trust store | CA bundle, certificate pinning if supported, HTTPS policy | Verifies the server and protects data in transit |
| Proxy and DNS | HTTP(S) proxy, resolver, internal endpoints | Can redirect connections or expose metadata/credentials |
| Credentials | Read tokens, username/password, client certificates | Determines who can read or write which packages and namespaces |
| Version policy | Lockfile, checksums, integrity, version constraints | Constrains selected content and helps detect changes |
| Environment variables | `NPM_CONFIG_REGISTRY`, `PIP_INDEX_URL`, Maven options | Can override file configurations at runtime |
| Runner configuration | System config, user home, image defaults, preinstalled tools | Can affect every job running on that machine or image |

A pipeline may have a valid configuration inside the repository yet still download from another source because environment variables or user-level settings override it. Conversely, a configuration file may contain no malicious registry, yet an earlier install script modified the file or set a proxy. Therefore, inspect the effective configuration at the time dependencies are installed, not just a single file in isolation.

## 2. Threats When Package Source Configurations Are Altered

The following scenarios can unexpectedly change dependency sources:

**Dependency confusion.** An internal package shares a name with a public package. If the package manager searches multiple sources and selects a version from the public source under resolution rules, the pipeline can mistakenly download externally controlled packages.

**Typosquatting or fake namespaces.** A registry or package name is altered by a single character, or an internal scope is redirected to an unmanaged namespace. Developers may miss the difference during review.

**Compromised registry/mirror.** An internal server, admin account, or proxy system is compromised and serves altered packages or fake metadata.

**Configuration override.** Environment variables, CLI flags, user-level configs, or files created on the runner can change the registry without editing repository configuration files.

**TLS downgrade or modified trust store.** Configurations disabling certificate verification, adding untrusted CAs, or allowing HTTP allow connections to be intercepted or redirected.

**Replaced or misused credentials.** Write tokens can be placed into read-only jobs; URLs can embed usernames/passwords; credential helpers can return tokens belonging to another account.

**Cache poisoning.** Caches store packages or metadata from untrusted sources and are later consumed by release jobs without re-verification.

**Configuration changes via pull request.** A contributor alters registry URLs, package mappings, lockfiles, or bootstrap scripts so a secret-holding job downloads code from a source they control.

These risks can compound. For instance, a pull request alters a package source, a CI job downloads a new dependency using a token with internal read access, and the package's install script exfiltrates environment data. Checking a single package's checksum does not solve a switched registry or overly privileged job.

## 3. Defining Standard Sources and Building an Allowlist

Before hardening configurations, the organization must define which sources are permitted to supply packages for each ecosystem and data type.

A package source policy should specify:

- Official registries or repository managers for internal packages.
- Permitted public sources and how they are accessed.
- Which namespaces, scopes, or groups must come from internal sources.
- Which registries are read-only and which can receive published packages.
- Which mirror/proxy servers are approved and who administers them.
- Fallback rules when a primary source is unavailable.
- Mechanisms to verify TLS, signatures, checksums, and metadata.
- Owners, change processes, and configuration review cadence.

Prefer a single internal repository manager or proxy as a unified entry point if the architecture permits. The proxy must enforce clear upstream policies, controlled caching, auditing, and separated admin privileges. Never treat an internal proxy as inherently trustworthy merely because it sits on the corporate network; protect admin accounts, storage, upstreams, and sync processes.

Allowlists should identify sources by specific hostname and repository path where supported by the platform. Avoid broad wildcards such as all domains or all registries. When multiple upstreams exist, map package namespaces deterministically to upstreams and avoid querying the same package arbitrarily across multiple sources.

## 4. Avoiding Multi-Source Configurations That Cause Dependency Confusion

Some package managers allow declaring multiple indexes or registries. This is convenient, but it can blur package origin, especially when internal and public packages share names.

For private packages, use one of these approaches:

1. Use a single internal registry that proxies to vetted public sources.
2. Use package scopes/namespaces to map internal packages to private registries.
3. Use package source mapping or equivalent rules to bind packages/groups to specific sources.
4. Reject an internal package if it appears from an unapproved public source.
5. Review all changes related to registries, scopes, mappings, and lockfiles.

With npm, internal scoped packages can be routed to the corporate registry:

```ini
registry=https://packages.example.com/npm-public/
@acme:registry=https://packages.example.com/npm-internal/
//packages.example.com/npm-internal/:_authToken=${NPM_READ_TOKEN}
```

This is an illustrative configuration example. Replace hostnames and scopes with organization-approved values; `NPM_READ_TOKEN` must be supplied from a secret store at runtime. Never commit real tokens into `.npmrc`. Verify scope rules, auth paths, and the behavior of the active npm version.

With pip, exercise particular caution when combining `index-url` and `extra-index-url`. If the package manager searches across multiple indexes, internal packages can be confused with identically named public packages. A safer pattern is using a single internal index as the entry point and configuring the repository manager to govern upstreams:

```ini
[global]
index-url = https://packages.example.com/pypi/simple
disable-pip-version-check = true
```

Do not add `extra-index-url` solely as a "fallback" if doing so allows internal packages to be picked from public sources. If the organization requires multiple sources, use mapping rules or a repository manager capable of binding packages to specific upstreams.

With Maven, a mirror can route repository requests through an approved repository manager:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>approved-repository-manager</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.com/maven-all/</url>
    </mirror>
  </mirrors>
</settings>
```

This is a condensed example; verify `mirrorOf`, repository policies, and authentication according to your Maven version and enterprise setup. Never embed passwords in committed files. Credentials should be supplied via secure runner mechanisms or secret managers with read-only permissions to required repositories.

## 5. Protecting Configuration Files and Override Points

Package source configuration files are part of infrastructure code and must be reviewed like workflows or release scripts. Locations typically requiring management include:

- `.npmrc`, `.yarnrc.yml`, `pnpm-workspace.yaml`, and JavaScript package manager configs.
- `pip.conf`, `pip.ini`, `pyproject.toml`, and Poetry/uv configs.
- Maven `settings.xml`, `pom.xml`, and repository declarations.
- Gradle `settings.gradle`, `build.gradle`, and `gradle.properties`.
- `NuGet.Config`, package source mapping configs, and `Directory.Packages.props`.
- Docker/BuildKit registry configurations, image references, and credential helpers.
- Bootstrap scripts, Makefiles, task runners, and container build files.
- Proxy configs, CA trust stores, and runner environment variables.

Apply the following controls:

1. Use CODEOWNERS or equivalent mechanisms to require dependency/platform owners to review changes to package source files.
2. Enable branch protection and required checks for changes to workflows, build scripts, package configs, and lockfiles.
3. Review diffs of registry URLs, namespaces, source mappings, TLS, proxies, credential helpers, and fallbacks.
4. Block configs containing plaintext credentials or URLs with userinfo.
5. Use policy-as-code/linters to detect HTTP, wildcard registries, non-allowlisted sources, and weak TLS configs.
6. Track changes at the runner image and system config levels; do not control only files inside the repository.
7. Inspect install scripts capable of modifying config files or environment variables prior to dependency installation.

A configuration file untouched in a pull request can still be overridden by environment variables or command-line options. Check configuration sources in the package manager's exact precedence order. Do not assume every tool prioritizes repository files over user configs or environment variables.

## 6. Controlling Effective Configuration on Runners

Runners may carry system-level or user-level configurations baked into their image. These settings can affect multiple repositories and jobs.

Inspect:

- `HOME` or profile directories of the user running the runner.
- System config files and per-user config files.
- Environment variables such as `NPM_CONFIG_REGISTRY`, `PIP_INDEX_URL`, proxy variables, and equivalents.
- Command-line flags passed to the package manager.
- Credential helpers, keyrings, and config files generated by scripts at runtime.
- DNS resolvers, proxies, CA bundles, and trust stores.
- Container build arguments, environments, and mounts passed into jobs.

Build runners from clean images and inject only managed configurations. Untrusted jobs must not be permitted to alter user-level configs subsequently used by release jobs. On reused runners, clean workspaces and temporary configs after jobs; for jobs across differing trust levels, prefer ephemeral runners to eliminate residual state.

When inspecting effective configs, avoid printing entire files or environments because they may contain tokens. Report only hostnames, repository IDs, variable names, source files, and policy outcomes. If URL values must be inspected, strip userinfo, query parameters, and any credentials before logging. Never use debug commands that expose auth headers or passwords.

## 7. Protecting TLS, Certificates, and Proxies

Package managers must verify registry servers to ensure connections reach the right endpoint. Configurations that skip certificate checks or add untrusted CAs defeat HTTPS protection.

Baseline requirements:

- Use HTTPS for registries and mirrors.
- Never enable TLS verification bypass options such as `strict-ssl=false`, unnecessary `trusted-host`, or equivalents.
- Manage internal CAs through the runner's standard trust store and a certificate approval process.
- Never download a CA or certificate from the same unverified endpoint and automatically trust it.
- Restrict proxies and DNS resolvers to managed infrastructure.
- Verify redirects do not forward credentials to out-of-policy hosts.
- Monitor certificate expirations and CA changes to prevent unvetted emergency certificate installs.
- Never allow package managers to automatically downgrade to HTTP when HTTPS fails.

Internal proxies may inspect package metadata or contents depending on architecture. Restrict admin privileges, protect storage/caches, enable auditing, and verify upstreams. If a proxy performs TLS decryption for traffic inspection, manage CAs and access scopes properly; runners must trust only approved CAs rather than certificates from arbitrary sources.

## 8. Registry Access Credentials and Read/Write Separation

Registry credentials are often stored in config files or supplied via environment variables. Separate dependency read permissions from package publishing permissions.

| Task | Appropriate Credentials | Permissions to Avoid |
|---|---|---|
| Install dependencies | Read token for required registries/packages | Publish, delete, or administer namespaces |
| Build/test pull requests | No credentials if dependencies are public; if needed, narrowly scoped read token | Write tokens, release secrets, or cloud deploy roles |
| Publish packages | Write token scoped to the right package namespace | Full registry admin rights or deleting other packages |
| Administer mirrors | Dedicated service identity for sync tasks | Using mirror admin credentials in routine build jobs |
| Promote artifacts | Source read and specific destination write permissions | Changing arbitrary tags or deleting registries |

Never commit tokens into `.npmrc`, `pip.conf`, `settings.xml`, `NuGet.Config`, or similar files. Use placeholders referencing environment variables or a secret manager per platform syntax; inject tokens only in jobs that require them and disable debug/trace logging when handling them. Avoid passing credentials via command-line arguments if safer mechanisms exist.

If the registry supports short-lived tokens or workload identity, prefer those mechanisms. Scope credentials by repository, package, namespace, audience, and duration. When credential exposure is suspected, revoke/rotate them and audit registry logs to determine which packages or metadata were accessed.

## 9. Combining Source Mapping with Lockfiles and Integrity Checks

Lockfiles fix versions and often record package URLs or checksums/integrity values. They are useful evidence, though they do not replace package source policies.

When reviewing lockfiles:

- Check new packages, renamed packages, versions, and transitive dependencies.
- Verify URLs/resolved hosts belong to permitted registries.
- Check that checksums/integrity values are generated and verified by the package manager.
- Check whether changes switch an internal package to a public registry or another source.
- Ensure lockfiles are updated alongside reviewed dependency changes.
- Do not automatically accept a new lockfile simply because the install command succeeded.

Checksums detect package content differing from what is recorded in the lockfile or trusted metadata. However, if an attacker controls both the package source and the committed lock/checksum file, checksums alone cannot prove origin. Combine registry allowlists, reviews, signatures/provenance where available, and configuration change controls.

For built artifacts, use digests to identify content and link them to provenance. Do not rely on mutable tags as sole evidence. If a mirror registry alters packages, auditing and traceability back to upstream, sync timestamp, and content digest are required.

## 10. Protecting Caches and Mirrors

Package caches accelerate builds, yet they are also an input source. If a cache is written by an untrusted job or shared across repositories of differing trust levels, poisoned packages or metadata can be reused.

Measures to enforce:

- Partition caches by repository, lockfile, ecosystem, and trust level.
- Include package manager and toolchain versions in cache keys.
- Prevent pull requests from forks from writing caches read by trusted release jobs.
- Verify checksums/integrity when installing from cache if supported by the package manager.
- Purge or regenerate caches when registries/source mappings or trust policies change.
- Never store tokens, auth files, or secrets in caches.
- Restrict who can administer mirrors and modify upstream mappings.
- Audit when mirrors sync packages, modify metadata, or delete content.

Mirrors need policies for handling yanked or vulnerable packages. Do not retain malicious packages in caches merely because they were downloaded previously. Maintain mechanisms to quarantine, invalidate caches, and notify pipelines consuming affected packages.

## 11. Validating Package Sources Before Building

Before the dependency installation step, the pipeline should validate effective configurations and reject improper sources. Validation can be implemented using policy-as-code, validation scripts, or managed package manager configs.

Suggested validation flow:

1. Identify the package manager and configuration files used.
2. Collect effective config file paths without printing credentials.
3. Parse registries/indexes, source mappings, proxies, and TLS policies.
4. Normalize hostnames and repository paths for comparison against the allowlist.
5. Detect HTTP, insecure TLS, unapproved wildcards/fallbacks, and URLs with userinfo.
6. Inspect lockfiles and resolved dependency hosts.
7. Confirm credentials are read-only and supplied only to jobs that need them.
8. Reject the build if configuration fails checks; log error codes and violating config sources.
9. Store policy results alongside the run ID and commit SHA.

Conceptual validation logic example:

```text
for each effective_package_source:
    require scheme == "https"
    require host_and_repository in approved_source_allowlist
    reject embedded_username_or_password
    reject disabled_certificate_validation
    require package_scope_mapping_is_unambiguous

for each resolved_dependency:
    require resolved_source is approved
    require integrity_check is present_when_supported

if any required check fails:
    stop dependency installation
    record source_id, config_file, policy_rule and run_id
```

This is pseudocode describing policy, not a runnable script. When implementing, use parsers appropriate to each configuration format rather than naive regular expressions. Regexes can miss aliases, variable interpolations, comments, include files, or package manager inheritance rules.

## 12. Reviewing Configuration Changes in Pull Requests

Any change capable of redirecting dependencies must be treated as a security change. This includes registry files, lockfiles, Dockerfiles, install scripts, environment variables, and workflows.

When reviewing diffs, check:

- Did hostnames, URL paths, or protocols change?
- Were internal or public registries added or removed?
- Did scopes, namespaces, or package source mappings change?
- Were `extra-index-url`, fallbacks, or wildcards added?
- Was TLS verification disabled, or were CAs/trusted hosts added?
- Were credentials, token references, or credential helpers added?
- Does the lockfile contain new packages from different sources or unusual resolved URLs?
- Do bootstrap scripts modify user/system-level configs?
- Do workflows add environment variables or flags overriding registries?
- Do changes affect runner pools or other repositories?

Require build platform or dependency owners to review package source changes. If the organization uses CODEOWNERS, declare ownership for package config files, workflows, and install scripts. Branch protection must require review from that group before merging.

Prevent change authors from bypassing required reviews by modifying workflows or CODEOWNERS in the same pull request. Protective policies must be governed at a layer pull requests cannot disable themselves.

## 13. Auditing and Detecting Unexpected Changes

A configuration can change after review via runner images, environment variables, user-level files, proxies, or mirror policies. Drift detection and change attribution are necessary.

Record:

- Commit SHA and version of package source config files.
- Effective registries/indexes and source mappings with credentials stripped.
- Package manager and runner image/toolchain versions.
- Actual source hosts/repositories of resolved dependencies.
- Lockfile digest, package integrity, and artifact digest.
- Policy check results, scans, and exception decisions.
- Runner ID, job ID, run ID, workflow revision, and dependency installation timestamp.
- Changes to mirrors/upstreams, CAs, proxies, and registry admin permissions.
- The principal who changed the config and the reviewer/approver.

Never record tokens, passwords, or URLs containing userinfo in audit logs. Record credential IDs, secret reference names, or authenticated principals for traceability. Store logs where jobs cannot arbitrarily alter or delete them.

Schedule periodic drift checks comparing approved baselines against effective configurations on runners. If a registry unexpectedly changes, pause dependency installation in release jobs, identify the overriding source, and inspect artifacts produced during the affected timeframe.

## 14. Responding When Package Sources Are Altered or Compromised

When unauthorized changes to registry URLs, mirrors, CAs, or package mappings are detected:

1. Pause affected dependency-install or release jobs if risk of pulling wrong-source packages persists.
2. Record current configuration, commit, runner image, environment, and discovery timestamp.
3. Identify which configuration layer was altered: repository, user, system, environment, proxy, DNS, or registry policy.
4. Revoke/rotate registry tokens that may have been accessed or redirected.
5. Inspect registry/mirror audit logs to determine which packages, versions, digests, and upstreams were downloaded.
6. Quarantine suspicious packages/caches and prevent other jobs from reusing them.
7. Restore configuration from a reviewed baseline, verify TLS/CAs, and verify allowlists.
8. Rebuild artifacts from verified sources; compare digests and provenance against prior releases.
9. Evaluate artifacts published/deployed during the affected window and execute revocation or redeployment procedures if needed.
10. Document scope, root cause, responders, and preventive controls against recurrence.

If even a single environment variable changed, do not assume all artifacts are safe. Identify which jobs used that variable, which dependencies resolved, and which artifact digests were created. If a registry or mirror was compromised, audit all repositories and runners able to reach that source.

## 15. Common Configuration Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Allowing multiple indexes without explicit mapping | Internal packages may be fetched from public sources | Use a single controlled proxy or explicit package mapping |
| Using `extra-index-url` for private packages without evaluation | Risk of dependency confusion | Route internal packages to a single approved source |
| Checking only files inside the repository | Env/user/system configs can override the registry | Inspect effective runtime configuration |
| Using HTTP or disabling TLS verification | Connections can be intercepted/redirected | Enforce HTTPS and validate CAs/certificates |
| Adding CAs or proxies without review | Can end up trusting unintended servers | Manage trust stores/proxies as security configs |
| Committing tokens into config files | Credentials leak via source, logs, or artifacts | Use a secret manager and short-lived read tokens |
| Using publish tokens to install dependencies | Build jobs hold unnecessary write permissions | Separate read tokens from publish credentials |
| Trusting lockfiles without checking sources | Lockfile may point to an unapproved registry | Review resolved hosts, integrity, and source mappings |
| Sharing caches across differing trust levels | Poisoned packages or metadata can be reused | Partition caches and verify integrity |
| Allowing bootstrap scripts to edit configs | Package sources change without review | Pin scripts, review contents, and check for drift |
| Not auditing mirrors/upstreams | Hard to trace where packages came from | Log upstreams, digests, sync timestamps, and principals |

## 16. Package Source Configuration Protection Checklist

- [ ] Approved lists of registries/indexes/mirrors exist for each ecosystem.
- [ ] Internal packages are explicitly mapped to internal namespaces or sources.
- [ ] No ambiguous fallbacks or multi-index setups exist for private packages.
- [ ] Config files, lockfiles, workflows, and bootstrap scripts are protected by appropriate reviews.
- [ ] Effective configuration is checked across repository, user, system, environment, and command line.
- [ ] Runner images and environment variables contain no registries/proxies outside baseline.
- [ ] Registries use HTTPS and verify certificates; TLS validation is never disabled.
- [ ] CAs, DNS, and proxies are governed, reviewed, and audited.
- [ ] Registry credentials are absent from source control; read tokens and write tokens are separated.
- [ ] Tokens are supplied only in jobs that need them, with minimal scope and lifetime.
- [ ] Lockfiles, resolved sources, and integrity are checked before building.
- [ ] Caches are partitioned; packages/mirrors have quarantine and invalidation procedures.
- [ ] Policy checks reject non-allowlisted sources, URLs with credentials, and weak TLS settings.
- [ ] Audits link source config, runner, dependency digest, run ID, and artifact digest.
- [ ] Procedures exist to halt downloads, revoke credentials, restore baseline, and rebuild upon unauthorized changes.

Package source configuration is part of the trust chain that builds artifacts. When registries are allowlisted, package namespaces are explicitly mapped, TLS and credentials are properly governed, effective runner configuration is verified, and every change is reviewed, pipelines reduce the risk of downloading dependencies from unintended sources. Linking configurations, dependency digests, and artifact provenance also helps teams investigate rapidly when a registry, mirror, or runner shows signs of tampering.
