# Inspecting Change Contents When Upgrading Components

In the **DEVSECOPS_PIPELINE_SECURITY** module, upgrading libraries, packages, actions, plugins, images, or build tools alters the inputs executed inside the pipeline. An upgrade can fix bugs and vulnerabilities, but it can also add new code, alter behavior, expand permissions, pull in additional dependencies, or change how artifacts are built and released. Therefore, upgrade decisions must be based on actual change contents and their impact on the pipeline, not merely version numbers or release descriptions.

Reviewing changes identifies which code was added, modified, or removed; which dependencies are pulled in; which APIs and configurations changed; whether install or build scripts exhibit new behavior; and whether the component requires new permissions or network connections. This process must link the old and new versions using exact identifiers, verify the release origin, assess risk, and record the decision before introducing the new version into builds or production.

## Learning Objectives

After this lesson, learners can:

- Pinpoint exact old versions, new versions, and change origins of components.
- Read release notes, changelogs, source diffs, package contents, lockfile diffs, and SBOM diffs to spot meaningful changes.
- Identify changes in executable code, transitive dependencies, install scripts, APIs, permissions, networks, and configurations.
- Assess security, compatibility, and operational risks based on the component's impact in the pipeline.
- Build an upgrade process with review, testing, approval, rollout, and rollback.
- Preserve evidence of changes, reviewers, test results, and accepted versions.

## 1. Why Must Change Contents Be Reviewed?

Upgrading a version is not just changing a number in a manifest. It changes code or data that the pipeline trusts to build, test, sign, publish, or deploy. A library may add a new dependency; an action may alter token access permissions; a build plugin may download binaries from another source; a container image may change its base image or default user.

Common risks:

- **New executable code:** added modules, scripts, hooks, or binaries that can run in the runner.
- **Dependency changes:** a new transitive dependency may introduce vulnerabilities, different maintainers, or unwanted behavior.
- **Permission changes:** actions/plugins requesting additional token scopes, credentials, filesystem mounts, or cloud rights.
- **Network changes:** components starting to call new endpoints, download scripts, or send telemetry.
- **API/behavior changes:** applications processing data differently, bypassing checks, or altering security defaults.
- **Build/release changes:** changes to install scripts, compiler flags, Dockerfiles, entrypoints, or packaging processes.
- **Release origin changes:** repositories, maintainers, signing identities, or registries differing from before.
- **Breaking changes:** old configurations removed, schemas altered, or default behaviors changed.

An upgrade can reduce vulnerability risk while simultaneously introducing other risks. Assess holistically: the benefit of fixes, new content, requested permissions, and impact when placed into the pipeline.

## 2. Defining the Exact Version Comparison Scope

Before reading diffs, establish exact endpoints. Comparing the wrong tag, wrong repository, or wrong artifact creates a false sense of review while the pipeline downloads different content from what was inspected.

Upgrade records should capture:

- Canonical name, ecosystem, namespace, and component type.
- Official source: repository, registry, publisher, or image registry.
- Current version and proposed version.
- Corresponding commit SHA/tag/digest for each version.
- Manifest/lockfile files or pipeline configurations referencing the component.
- Actual distributed artifact, if different from the source archive.
- Release dates and relevant advisory/changelog details.
- Owner proposing the upgrade and affected systems/pipelines.

For Git repositories, verify which commits the tags or releases point to. For containers, compare image digests and metadata between the two versions. For package registries, verify exact package name, namespace, version, and integrity hash. Do not rely on mutable tag names as sole proof.

### Compare from the Version in Use, Not Just the Latest Prior Version

If a project uses `1.2.0` and plans to upgrade to `1.5.0`, the review must cover all changes from `1.2.0` to `1.5.0`, including intermediate versions. Do not read only the `1.5.0` changelog if it only describes changes since `1.4.0`.

If upstream does not provide a continuous diff or release notes are incomplete, fetch sources/tags and package metadata from verified sources and generate an internal diff. Clearly document the version range, start/end commits, and anything that could not be compared.

## 3. Reading Release Notes and Changelogs Critically

Release notes and changelogs are a good starting point to understand the publisher's intent. They may list bug fixes, security fixes, API changes, dependency updates, deprecations, or behavioral shifts. However, they are written by the publisher and may omit code changes.

When reading release notes, look for:

- Security fixes, CVEs, advisories, and changes related to authentication/authorization.
- Breaking changes, deprecations, and API/schema modifications.
- Dependency additions, removals, version bumps, and package manager changes.
- Changes to install, build, test, release scripts, or entrypoints.
- Changes to permissions, token scopes, network endpoints, telemetry, and collected data.
- Changes to defaults, security settings, and compatibility.
- Changes to maintainers, owners, repositories, signing keys, or release workflows.
- Known issues, rollback guidance, and recommended versions.

Cross-check each item against source diffs or package contents where possible. If release notes claim "internal refactor" while the diff adds binary download scripts or opens new permissions, inspect the actual code. If the changelog mentions no security changes yet the diff modifies authentication/authorization, treat it as a sensitive change.

Do not treat the absence of a changelog or security notice as proof that an upgrade carries no risk. Missing information is a factor to document in the decision.

## 4. Reading Source Diffs and Change History

Source diffs show the exact lines of code and files changed between two revisions. For components with public or internal source, this is one of the most important pieces of evidence for understanding upgrade impact.

Example using Git to compare two tags:

```bash
git fetch --tags origin
git diff --stat v1.2.0..v1.5.0
git diff --find-renames --find-copies v1.2.0..v1.5.0
git log --oneline --decorate v1.2.0..v1.5.0
```

Tags in this example are placeholders; verify they belong to the official repository and point to approved commits. `git diff --stat` identifies file scope, `git diff` displays change contents, and `git log` traces commits and contributors. Diffs do not replace verifying tag/commit signatures or release origin.

### Prioritizing Sensitive Areas During Review

When diffs are large, start with files capable of changing security behavior or execution privileges:

- Authentication, authorization, sessions, tokens, certificates, and cryptography.
- Permission, policy, role, capability, and sandbox configuration files.
- Install scripts, lifecycle hooks, build scripts, release scripts, and entrypoints.
- Network clients, URLs, DNS, proxies, telemetry, and uploads/downloads.
- Files handling secrets, environment variables, credential helpers, and logging.
- Dockerfiles, container entrypoints, base images, and package installations.
- CI workflows, action metadata, reusable workflows, and runner configurations.
- Dependency manifests, lockfiles, generated code, and bundled binaries.

Look for changes that weaken checks, swallow errors, disable TLS verification, open wildcards, add write/delete permissions, or exfiltrate data. Pay special attention to code running during installation or after an action completes, as it can execute in the runner even if outside the main code path.

### Do Not Review Based Solely on Commit Messages

Commit messages like "fix", "cleanup", "refactor", or "security improvement" are only descriptions. Read the diff and inspect the context of modified functions. A small change in authentication logic or a release script can have a larger impact than hundreds of lines of documentation.

## 5. Inspecting Package Contents and Released Binaries

Source repositories and published packages are not always identical. Publishers may build, generate files, strip sources, add binaries, or alter metadata during packaging. Therefore, reviewing source diffs alone is insufficient if the pipeline consumes packaged artifacts.

Check:

- File listings in the old and new packages.
- New executable files, install scripts, plugins, native libraries, and added binaries.
- Removed files or changed executable permissions.
- Entry points, module exports, startup scripts, and package metadata.
- Default configuration files, certificate bundles, CA stores, and trust stores.
- Generated code, minified bundles, vendored dependencies, and source maps.
- Archive contents, symlinks, unusual paths, and files outside expected scope.
- Package size and large unexplained changes.

If source diffs do not explain new binaries or package contents, require the publisher to provide build details or suitable provenance. Do not assume a package is the direct output of a source tag.

### Comparing Package Archives

Extract both packages into separate directories, generate file lists, and compare contents. For archives, inspect filenames, paths, symlinks, and metadata—not just total size.

```bash
mkdir old-package new-package
tar -xf component-old.tar.gz -C old-package
tar -xf component-new.tar.gz -C new-package
diff -ru old-package new-package
```

Only extract inside a sandbox directory free of secrets using tools capable of safely handling archives. Before extraction, inspect archives to reject absolute paths, `..`, out-of-bounds symlinks/hardlinks, or abnormal file counts/sizes. Do not extract unverified packages on high-privilege runners.

For specialized package formats or binaries, use appropriate tools to inspect metadata, exported symbols, dependencies, and contents. Bind diff results to the downloaded package's digest.

## 6. Reviewing Transitive Dependency Changes

A direct change can pull in many transitive dependencies. For instance, upgrading an HTTP library may alter parsers, TLS libraries, compression libraries, or a package running an install script. Reviewing only the direct dependency can miss most actual changes.

When upgrading:

- Compare old and new lockfiles.
- List added, removed, version-changed, or source-changed dependencies.
- Identify transitive dependencies bumped along with it and why.
- Check whether new packages introduce post-install/build scripts or native binaries.
- Review changes in licenses, maintainers, repositories, and support status.
- Run vulnerability scans on the new dependency tree.
- Check for dependency confusion, namespaces, and registry source mapping.
- Verify digests/checksums or signatures per policy.

Examples of commands to inspect dependency trees:

```bash
npm ls --all
npm explain <package-name>
```

For Maven:

```bash
mvn dependency:tree
```

For Go:

```bash
go mod graph
go list -m all
```

These commands show the dependency tree resolved within the project environment. Run them in a clean workspace with the corresponding revision's lockfile/module metadata. Compare outputs between both versions and reconcile against the lockfile; do not rely on the current tree to infer the exact tree of the older version.

### Evaluating Dependency Tree Changes

| Change | Questions to Ask |
|---|---|
| Added new dependency | What does the package do? Is it genuinely needed? Are its origin and maintainers acceptable? |
| Bumped transitive dependency | Are there CVEs/security fixes or behavior changes? Are there API/ABI breaks? |
| Removed dependency | Was it replaced by new code or another dependency? Were security checks removed? |
| Changed registry/URL | Why did the source change? Are the namespace and publisher right? |
| Added native binary | Where was the binary built, for which platform, and are checksums/signatures/provenance present? |
| Added install script | Under what permissions does the script run, what network does it access, and where does it write files? |

## 7. Assessing Changes in APIs, Behavior, and Security Defaults

An upgrade can remain API-compatible while changing default behavior. For example, a TLS library might change default cipher suites; a parser might handle malformed inputs differently; a client might enable retries; a plugin might alter environment variable handling.

Reviews should check:

- Public APIs added, removed, type-changed, or semantically altered.
- Default configurations and fallbacks when parameters are missing.
- Error handling, timeouts, retries, redirects, and certificate validation.
- Authentication, authorization, permissions, and input validation.
- Serialization, parsing, escaping, and untrusted data handling.
- Threading, concurrency, transactions, and execution order.
- Logging, telemetry, outbound data, and exception contents.
- Behavior when running in CI, containers, TTY-less runners, or offline environments.

Do not look solely for publisher-announced breaking changes. Non-breaking changes can still escalate permissions, open network paths, or alter security posture.

## 8. Inspecting Install and Build Script Changes

Install scripts can execute automatically during dependency resolution or builds. They typically have access to the job's workspace, environment, credentials, and network.

Specifically review:

- `preinstall`, `install`, `postinstall`, `prepare`, or similar lifecycle hooks.
- `setup.py` scripts, build backends, plugin hooks, or custom build steps.
- Gradle/Maven plugins and initialization scripts.
- Action `pre`/`post` hooks, composite actions, and reusable workflows.
- Docker `RUN`, entrypoints, and shell scripts downloading binaries.
- Scripts modifying `PATH`, trust stores, proxies, shell profiles, or Git configs.
- Scripts spawning background processes, scheduled tasks, or modifying files outside the workspace.

For new or heavily modified scripts, determine the exact commands executed, user/permissions, working directory, network destinations, and files read/written. Test in a sandboxed runner without production secrets and with restricted egress. Do not test unverified packages on developer machines holding personal credentials or on release runners.

## 9. Reviewing Action/Plugin Permission and Behavior Changes

Actions, plugins, and CI tools can receive tokens or secrets from jobs. A new version may add permissions, change inputs/outputs, or begin accessing different services.

Check:

- Requested or used permissions: contents, packages, pull requests, deployments, id-token, and equivalent cloud permissions.
- Newly read secrets or environment variables.
- New network endpoints, telemetry, or outbound data.
- Changes in token handling, masking, and logging.
- Changes in runner requirements, container images, or host mounts.
- Changes to action metadata, composite steps, and post-execution hooks.
- Changes to reusable workflows, refs, or other dependent actions.

Pin actions/plugins by commit SHA or immutable digest after review. If an upgrade demands broader permissions, justify the need, constrain permissions at the job level, and evaluate replacing it with another API or lower-privilege action.

Do not accept automated version bumps that expand workflow-wide `permissions` or introduce workflow-level secrets without dedicated review.

## 10. Evaluating Container Image and Base Image Changes

Upgrading container images can change many layers: base OS, system packages, runtimes, entrypoints, default users, certificate stores, shells, and bundled tools. Comparing tags alone is insufficient to understand changes.

Image upgrade reviews should include:

- Comparing old and new digests; verifying registry origin.
- Comparing image config: user, entrypoint, command, environment, exposed ports, and healthcheck.
- Comparing layers/filesystems and installed OS packages.
- Reconciling old/new SBOMs and added/removed/upgraded packages.
- Checking new CVEs, patched CVEs, and base image support status.
- Reviewing changes to root privileges, capabilities, filesystem paths, and startup behavior.
- Verifying signatures/provenance of the new image if required by policy.
- Testing the image in a sandbox before updating deployment manifests.

Illustrative example:

```bash
docker image inspect registry.example.internal/team/service@sha256:<NEW_DIGEST>
docker history --no-trunc registry.example.internal/team/service@sha256:<NEW_DIGEST>
```

Inspect/history commands provide tool-level metadata and layer history. They do not replace filesystem scanning, SBOM comparison, or signature verification. Collect identical metadata for both old and new images for consistent comparison.

## 11. Comparing SBOMs and Impact Analysis

An SBOM (Software Bill of Materials) describes the components in an artifact or software package. Comparing pre- and post-upgrade SBOMs helps detect new dependencies, removed dependencies, and version shifts.

When comparing:

- Use the same format/schema and generation method when possible.
- Link each SBOM to its corresponding artifact digest.
- Normalize package identifiers (PURL/CPE or appropriate ecosystem identifiers).
- Distinguish new, removed, version-bumped, and source-changed packages.
- Inspect transitive dependencies and native/bundled components.
- Cross-reference CVEs/advisories for new versions and exploitability in actual usage.
- Retain both old and new SBOMs to support traceability.

SBOMs may miss dynamically downloaded or non-standardly packaged components. Do not treat "not present in SBOM" as proof a component does not exist. Combine SBOMs with package manager trees, image scans, source diffs, and build manifests.

## 12. Assessing Risk Level of Changes

Not every diff carries equal impact. Classify based on component sensitivity, change type, execution privilege, and potential impact on production environments.

| Level | Examples | Reference Handling |
|---|---|---|
| Low | Documentation edits, metadata with no runtime impact, verified test-only changes | Standard review, basic pipeline checks. |
| Medium | Application logic bug fixes, non-sensitive transitive dependency bumps, compatible API changes | Code review, run tests/scans, and assess compatibility. |
| High | Changes to authentication, TLS, parsers, install scripts, build plugins, actions with tokens, or new networks | Specialist reviewer, sandbox, permission/network inspection, and extra security gates. |
| Very High | Changes to trust stores, signing logic, release workflows, credential handling, runner bootstraps, or deploy permissions | Independent review, origin/release verification, dedicated testing, and policy-driven approval. |

Risk level must also consider usage location. A parser library may carry high risk if processing untrusted data; a build plugin can be highly sensitive because it runs with runner privileges; a test-only library may have lower production impact yet still steal secrets if the job holds broad secrets.

### Weighing Benefits and Risks Simultaneously

An upgrade may patch a critical CVE. Do not delay indefinitely just because the diff is large; instead, prioritize reviewing sensitive areas, use release branches or minimal patches if provided by the publisher, and deploy via controlled rollouts. Conversely, do not blindly accept a new release simply because it fixes one CVE if it adds unacceptable behaviors or permissions.

## 13. Controlled Upgrade Process

A standardized process ensures every upgrade has evidence and an accountable owner.

1. **Proposal:** record current version, target version, upgrade rationale, origin, and affected systems.
2. **Scope verification:** verify repository/registry, tag/commit/digest, and actual package.
3. **Documentation gathering:** read release notes, changelogs, advisories, deprecations, and compatibility notes.
4. **Diff review:** inspect source, package contents, install/build scripts, action metadata, configs, and binaries.
5. **Dependency review:** compare lockfiles, dependency trees, and SBOMs; spot new/source-changed packages.
6. **Risk assessment:** classify changes, permissions, network, data, and runtime impact.
7. **Testing:** run unit/integration/security tests in a sandbox resembling production without unnecessary real data/secrets.
8. **Approval:** reviewers confirm evidence and accept residual risk; sensitive changes require independent review.
9. **Canary/staging deployment:** update lower environments, observe metrics/logs, and verify artifact digests.
10. **Promotion:** promote the exact approved version/digest to subsequent environments.
11. **Monitoring and rollback:** monitor errors, performance, alerts, and maintain a plan to revert to the verified version.
12. **Recordkeeping:** save diff references, digests, SBOMs, test results, reviewers, approvals, and rollout outcomes.

Do not skip review simply because a dependency bot opened an automated pull request. Bots help detect new versions and prepare diffs, but do not replace content evaluation and acceptance decisions.

## 14. Organizing Efficient Reviews for Large Diffs

Framework or runtime upgrade diffs can span thousands of files. Reviews need a strategy that targets high-impact areas while preserving the ability to spot anomalies.

Suggested review order:

1. Verify source and revision; rule out wrong repositories or tags.
2. Check overview of file counts, diff size, binary files, and dependency changes.
3. Read release notes and security advisories.
4. Find new files, deleted files, executable scripts, workflows, Dockerfiles, and permission configs.
5. Review authentication, crypto, parser, network, secret, and logging modules.
6. Compare lockfiles/SBOMs and new transitive dependencies.
7. Compare package contents and binaries if artifacts differ from source.
8. Run tests and automated analysis tools to supplement manual review.
9. Document unreviewed sections, rationale, and acceptance/rejection decisions.

Use diff and code search tools to locate sensitive changes, but never let automated matches replace contextual review. For instance, the keyword `http` might appear in tests or in code exfiltrating secrets; inspect actual data flows and permissions.

### Signals Requiring Deep Investigation

- Newly added binary or executable files without explanation.
- Install scripts changing how remote code is downloaded or executed.
- Added endpoints, telemetry, or new data uploads.
- Disabled TLS verification, signatures, certificate checks, or security tests.
- Changed permissions, roles, token scopes, runner labels, or environments.
- Added dependencies unrelated to announced functionality.
- Unusually large lockfile changes relative to source changes.
- Changed maintainers, owners, repositories, or signing identities.
- Minified/generated files obstructing diff readability without corresponding source.
- Changed error, timeout, or missing-configuration behavior.

## 15. Post-Upgrade Compatibility and Security Testing

Diff reviews must be confirmed by testing. Choose tests by change type rather than running only a generic unit test suite.

| Change Type | Tests to Consider |
|---|---|
| API/schema | Contract tests, integration tests, backward compatibility, and migration tests. |
| Authentication/authorization | Negative access tests, token scopes, session expiry, and permission boundaries. |
| TLS/crypto | Certificate validation, protocol/cipher policies, key handling, and test vectors. |
| Parser/serialization | Fuzzing, malformed inputs, boundary cases, and regression corpora. |
| Transitive dependencies | Vulnerability scans, license scans, package trees, and compatibility tests. |
| Install/build scripts | Sandbox execution, network egress, filesystem diffs, process/network observation. |
| Action/plugin | Permission reviews, secret exposure tests, runner compatibility, and post-hook tests. |
| Container image | Image scans, SBOM diffs, runtime smoke tests, user/capabilities, and entrypoint validation. |
| Release/deploy tools | Promotion tests, digest verification, approvals, rollbacks, and audit events. |

Do not put production secrets or production data into tests just for realism. Use narrowly scoped test credentials and synthetic data; if production integration checks are required, execute them under an approved process isolated from PR pipelines.

## 16. Rollout, Canary, and Rollback

After review and testing, deploy the new version according to risk level. For runtime libraries or images, use canaries or a small workload group before broad rollout. For build actions/plugins, pilot in a single repository or limited runner pool.

Before rollout:

- Save current version and digest for rollback.
- Identify required config/migrations and backward compatibility.
- Define success/failure metrics, logs, and alerts.
- Set rollout halt thresholds and designate decision-makers.
- Confirm old versions remain supported and old artifacts remain available for recovery.
- Assess impacts if packages were overwritten or migrations are irreversible.

Rollback is not always as simple as downgrading a version. If the new version altered data schemas, artifact formats, keys/certificates, or external state, prepare a migration/compensation plan. Do not delete evidence from the new version; retain logs and digests for investigation.

### When to Roll Back or Halt Promotion

- Unexpected data/endpoint access behavior detected.
- Security gates fail or a new advisory affects the version.
- Digest/package contents mismatch reviewed contents.
- Error rates, latency, crashes, or behavioral anomalies exceed thresholds.
- New credentials or permissions are used outside scope.
- Deployed artifact cannot be proven to match the verified artifact.

If compromise is suspected, do not just roll back to the old version; investigate credentials, source, and pipelines too. Old versions may also have known vulnerabilities; rollback decisions must weigh risk posture and patching options.

## 17. Upgrade Review Record Template

Each change should have a concise record explaining why the version was accepted.

```markdown
## Component upgrade review

- Component:
- Ecosystem / namespace:
- Source repository / registry:
- Current version + digest:
- Proposed version + digest:
- Upgrade reason:
- Release notes / advisory:
- Source diff / package diff reference:
- New, removed or changed dependencies:
- Install/build scripts changed:
- API, permission or network changes:
- SBOM / vulnerability / license findings:
- Tests performed and results:
- Risks and unresolved questions:
- Rollout and rollback plan:
- Reviewer / approver:
- Decision: approve / reject / exception
- Exception owner and expiry (if applicable):
```

Do not put secret values or credentials into records. Links, digests, and reports must point to access-controlled sources. If source or package diffs cannot be inspected, explicitly document the limitation and consider rejecting upgrades for high-privilege components.

## 18. Automating Change Detection and Review

Automation helps gather diffs, SBOMs, advisories, and test results, but keep sensitive decisions within auditable policies.

What can be automated:

- Opening pull requests to bump dependencies and update lockfiles.
- Generating changelog summaries and compare links between revisions.
- Generating before/after SBOMs and reporting added/removed/upgraded packages.
- Running vulnerability, license, and malware scans.
- Detecting changes to permissions, workflows, install scripts, network endpoints, and executables.
- Verifying digests, signatures, and provenance of new versions.
- Running test suites and builds in sandboxed runners.
- Applying labels/risk tiers based on file types and component permissions.
- Requiring CODEOWNER or security reviewers when sensitive areas change.

Do not auto-merge or auto-publish solely because a new version has no known CVEs. Having no known CVEs does not prove code is safe. For actions, plugins, compilers, signing tools, or high-privilege components, require content and actual permission review per policy.

### Rules for Dependency Bots

- Restrict bots to creating pull requests and updating permitted files.
- Do not grant permissions to bypass branch protection or deploy.
- Clearly display source, old/new versions, and lockfile diffs.
- Do not auto-merge changes involving install scripts, new permissions, or unusual dependency graphs without review.
- Set review schedules and remediation SLAs for security updates by severity.
- Log which human/automation accepted changes and which pipelines used the new version.

## 19. Handling Suspicious Upgrades

If diffs reveal unexplained code, package contents diverge from source, signer identities change, or new dependencies appear malicious, halt the upgrade and preserve evidence.

1. Do not merge/publish the new version; if already used, halt promotion of related artifacts.
2. Record source URL, package/version, digest, tag/commit, and download timestamp.
3. Preserve diffs, release notes, before/after lockfiles/SBOMs, and signature/provenance results.
4. Verify repository, maintainers, release assets, and vendor notices via an independent channel.
5. Inspect install/build scripts, network calls, new files, and transitive dependencies.
6. Identify which pipelines/runs/artifacts used the suspected version.
7. Revoke credentials if scripts could have read secrets; audit logs and network egress.
8. Quarantine the package in internal mirrors/registries and notify relevant owners per incident procedures.
9. Select another safe version or retain the current version based on risk assessment.
10. Update policies/alerts to prevent unintended reuse of the same source or version.

If vendor or repository compromise is suspected, do not trust responses from the same release channel alone. Use independent contacts, transparency log records, advisories, or official security channels to verify.

## 20. Upgrade Management Quality Metrics

Tracking key metrics helps assess review effectiveness:

- Percentage of upgrades with archived source/package diffs.
- Percentage of dependencies with matching lockfiles and digests.
- Percentage of sensitive changes reviewed by owners/security reviewers.
- Number of new dependencies lacking clear owners or release origins.
- Count of detected changes to permissions, install scripts, or network endpoints.
- Count of rejected or quarantined upgrades.
- Time to remediate security updates by severity.
- Percentage of upgrades with before/after SBOMs and vulnerability/license scan results.
- Count of production incidents/rollbacks tied to dependency or toolchain changes.
- Percentage of upgrade records containing rollback plans and approvers.

Do not optimize upgrade velocity by skipping reviews for components with high execution or access privileges. The goal is to shorten turnaround while preserving evidence and accountable decisions.

## 21. Upgrade Change Inspection Checklist

- [ ] Component, source, namespace, old/new versions, and corresponding digests/commits accurately identified.
- [ ] Release notes, changelogs, security advisories, deprecations, and compatibility notes read.
- [ ] Source diff compared from the exact old revision to the new revision, not just commit messages.
- [ ] Package contents, executables, binaries, entrypoints, and metadata changes inspected.
- [ ] Install/build scripts, lifecycle hooks, action metadata, and post hooks reviewed.
- [ ] Lockfiles/dependency trees compared, including transitive dependencies and registry sources.
- [ ] Before/after SBOMs compared and CVEs, licenses, maintainers, and support status evaluated.
- [ ] Changes to APIs, behavior, defaults, authentication, authorization, TLS, logging, and network checked.
- [ ] New permissions, secrets, runner requirements, and resource access assessed.
- [ ] Signatures/provenance/digests verified per policy and missing evidence explicitly handled.
- [ ] Change-appropriate tests run in a sandbox free of unnecessary production secrets.
- [ ] Risk level classified and appropriate reviewers/approvers engaged.
- [ ] Rollout, monitoring, and rollback plans prepared with old versions/digests saved.
- [ ] Diff references, SBOMs, test results, decisions, and owners saved in upgrade records.

If an item fails, document the component, unverified change, affected pipelines, accountable owner, and conditions required before merge or publish.

## Conclusion

Upgrading a third-party component must be treated as a change within the software supply chain. Pinpoint both versions and their origin, read changelogs while always cross-checking source/package diffs, and inspect transitive dependencies, install scripts, APIs, permissions, and networking. SBOMs, signatures, provenance, and security scans add evidence to reviews; sandbox testing and rollouts with rollback plans validate real-world impact. When every change is linked to digests, reviewers, verification results, and approval decisions, pipelines can update components promptly while keeping risks to source code, runners, and released artifacts under control.
