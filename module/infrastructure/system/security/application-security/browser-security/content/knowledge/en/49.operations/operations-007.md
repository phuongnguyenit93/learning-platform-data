# Dependency update

Dependency update is the process of updating libraries, frameworks, build tools, and third-party components used by a web application. For applications running in the browser, a dependency may be bundled directly into JavaScript/CSS, loaded from a CDN, run inside a worker, or participate in the build and testing pipeline. Every version change can affect security, browser compatibility, performance, and application behavior.

In the web application security module, dependency updates must be treated as a controlled operational activity. A new library version may fix an XSS vulnerability or a URL parsing bug, but it can also change how HTML, cookies, requests, CSP, Trusted Types, or source maps are handled. Updating safely requires knowing which components are in use, why an update is needed, which version is chosen, how to verify it, and how to roll back if a release encounters issues.

This lesson focuses on web application dependencies and frontend development tooling. Illustrative commands use npm; if a project uses pnpm, Yarn, or another package manager, apply the corresponding commands and maintain the same lockfile control principles.

## Learning objectives

After this lesson, you will be able to:

- Inventory direct, transitive, and runtime-loaded dependencies.
- Evaluate updates based on risk level, exploitability, and impact on the application.
- Update packages and lockfiles in a reproducible and auditable manner.
- Detect supply chain risks such as typosquatted packages, hijacked dependencies, or abnormal install scripts.
- Verify compatibility with CSP, Trusted Types, service workers, and browser engines.
- Release in stages, monitor for errors, and roll back versions when needed.

## Dependencies in a web application

A dependency is any component that source code or the development workflow relies on. Not every dependency is shipped into the browser, yet a build-time package can still affect the released code.

| Category | Examples | Risks to consider |
|---|---|---|
| Runtime dependency | UI frameworks, routers, date/time utilities | Vulnerabilities in browser-executed code, behavior and API changes |
| Transitive dependency | Packages depended on by other packages | Indirect vulnerabilities, harder to notice from `package.json` |
| Development dependency | Bundlers, compilers, test runners, linters | Tampered build code, untrusted output artifacts |
| Build plugin | Minifiers, CSS processors, loaders | Alterations to bundles, source maps, CSS, or asset processing |
| Third-party script | Analytics, chat widgets, payment SDKs loaded from CDNs | Third-party code executing inside the page with access to the origin's privileges |
| Browser/runtime dependency | Browser APIs, polyfills, worker scripts | Differences across browser engines, versions, and deployment environments |

Direct dependencies are typically declared in a manifest such as `package.json`. Transitive dependencies are resolved from other packages. Lockfiles record exact resolved versions and integrity metadata so installations are reproducible.

A build-only library still matters. If a bundler or plugin is compromised, it can inject code into the final bundle even if that package never appears under `dependencies`. Therefore, the inventory must include `dependencies`, `devDependencies`, optional dependencies, dynamically loaded packages, and external scripts.

## Inventorying and scoping impact

Before updating, determine which packages are actually present in the application, which serve only development, and which arrive from third parties at runtime.

With npm, you can start with these commands:

```bash
npm ls --depth=0
npm ls --all
npm outdated
npm explain <package-name>
```

- `npm ls --depth=0` lists installed direct dependencies.
- `npm ls --all` displays the deeper dependency tree.
- `npm outdated` shows packages with newer versions available within current registry and configuration ranges.
- `npm explain` helps trace why a package appears in the dependency tree.

Commands may return a non-zero status when the dependency tree has issues or packages are missing; read the output to distinguish warnings from installation failures. Do not treat the direct package list as the entire dependency surface.

For large applications, generate a Software Bill of Materials (SBOM) in an organization-supported format such as CycloneDX or SPDX. The SBOM should be generated from the artifact or lockfile of the exact released build. Record the tool version and generation timestamp so it can be cross-referenced when new advisories appear.

An inventory should record at minimum:

- Package name, current version, and registry/CDN source.
- Direct or transitive dependency; which parent package pulls it in.
- Intended purpose and affected product components.
- Whether it runs in the browser, server, build, test, or CI.
- Person or team accountable for updates.
- License, maintenance status, and security advisory source if available.

For scripts loaded directly from a CDN, record the full URL, pinned version, provider, integrity verification method, CSP allowlist entry, and the functions the script is authorized to perform. A `latest` or unpinned URL allows contents to change without any change in the repository.

## Tracking updates and security advisories

Update information sources typically include:

- Security advisories from package publishers and registries.
- Vulnerability databases such as the GitHub Advisory Database or OSV.
- Official release notes, changelogs, and migration guides.
- Alerts from dependency scanning tools in CI or source control platforms.
- Notices from CDN, SDK, and third-party service providers.

Do not evaluate solely by version number or a CVSS score. Determine affected versions, exploitation prerequisites, whether the package is actually used on the relevant execution path, whether configuration exposes the attack surface, and what patches or mitigations exist.

### Prioritization levels

| Priority level | Indicators | Operational action |
|---|---|---|
| Critical | Actively exploited vulnerability, directly affects production code or sensitive data | Assess immediately, isolate if necessary, and deploy patch per incident response process |
| High | Severe vulnerability, package lies on untrusted data processing or sensitive privilege paths | Schedule priority update, run focused testing, and release promptly |
| Medium | Limited exploitation prerequisites or impact on less sensitive environments | Include in nearest update cycle, document rationale and mitigations |
| Low | Maintenance updates, minor bug fixes, or compatibility improvements | Batch into periodic update cycles with appropriate regression testing |

This is an operational classification; organizations must apply their own SLA policies and risk criteria. A vulnerability in an HTML parser, URL parser, or Markdown processor can warrant high priority if inputs come from users. A test-only package may have different production impact, yet build pipeline compromise risks still need evaluation.

### Determining whether a dependency is truly affected

When receiving an advisory, check:

1. Affected version range and fixed version.
2. Whether the package appears directly or via which dependency.
3. Whether the vulnerable code ends up in the bundle or active execution path.
4. Which configuration, API, or input triggers the bug.
5. Whether a compatible patch exists or a major upgrade is required.
6. Whether temporary mitigations are recommended by the publisher.

Do not automatically conclude "not affected" just because a package is in `devDependencies`. Build packages execute in CI with access to repositories, registries, or artifacts. Nor should transitive packages be ignored: a deeply nested dependency can still be bundled into production JavaScript.

## Choosing an update strategy

### Patch, minor, and major

Under Semantic Versioning, versions typically follow `MAJOR.MINOR.PATCH`:

- Patch usually fixes compatible bugs within the same minor line.
- Minor usually adds backward-compatible features per the package's commitment.
- Major may contain breaking changes and require migration.

SemVer is a publisher's promise, not proof that a change carries zero risk. A patch can alter security behavior, a minor can change bundles or browser APIs, and a major can remove older insecure mechanisms.

Prioritize vendor-supported security patches. If a major upgrade is necessary, read the migration guide, identify removed APIs, check new configuration options, and split changes into reviewable steps. Avoid upgrading multiple major frameworks simultaneously in one batch if regressions would become impossible to isolate.

### Updating a package intentionally

Example with npm:

```bash
npm outdated
npm install <package-name>@<target-version>
npm ls <package-name>
npm audit
```

`npm install` updates both the manifest and lockfile according to how npm resolves dependencies. If the project requires exact versions, follow the project's pinning convention, such as `--save-exact`. Do not change version range policies unilaterally inside a PR without a clear reason.

`npm update` generally updates within existing version ranges. Options like `--latest` or changing version ranges can move a package onto a new major version; check the package manager's documentation and diffs before accepting.

### Do not rely on automated fixes as the final decision

`npm audit fix` can resolve some advisories by modifying the dependency tree and lockfile; it does not replace reading advisories or reviewing diffs. For breaking changes, tooling may fail to resolve automatically or require upgrades outside current constraints. Never run forced tree-wide upgrades on a production branch without inspecting the results.

An update PR should have a bounded scope, stating the modified package, rationale, related advisory, target version, and test results. If an update pulls in many other dependency changes, inspect each change in the lockfile to verify whether it is reasonable.

## Lockfiles and reproducible installs

Lockfiles are part of version-controlled source. For npm, the file is typically `package-lock.json`; pnpm uses `pnpm-lock.yaml`; Yarn uses `yarn.lock`. The lockfile records resolved versions and metadata needed to recreate the dependency tree.

A safe workflow requires:

- Committing the manifest and lockfile together whenever dependencies change.
- Never deleting the lockfile just to "fix" install errors or make diffs disappear.
- Never manually bulk-editing versions in a lockfile when the package manager can regenerate it properly.
- Installing from the lockfile in CI, e.g. `npm ci` for npm.
- Reviewing changes to versions, registry URLs, integrity hashes, and new dependencies.
- Using project-supported Node.js and package manager versions, pinned via runtime managers or CI configuration.

`npm ci` requires the lockfile to be in sync with the manifest and installs the tree strictly from the lockfile; it deletes the existing `node_modules` directory before installing. If it fails because the manifest and lockfile are out of sync, update the lockfile via the package manager on a working branch and review the diff.

Never accept unexpected integrity hash or registry URL changes without verifying the package source. Integrity hashes detect tarball contents that do not match locked metadata, but they do not prove the original package was benign. If a malicious package was legitimately published, its hash can still be valid.

## Protecting the software supply chain

Dependency updates are also an opportunity to review supply chain risks. Packages can suffer maintainer account compromise, accidental publishing, typosquatting, or install scripts that execute commands during installation.

### Verifying package identity and origin

Before adding a new package:

- Verify the exact package name from the project's official documentation.
- Check the publisher, repository, release history, maintainers, and security reporting channels.
- Be cautious of packages with names closely resembling popular libraries or newly created packages pulled in from untrusted guides.
- Use organization-approved registries and configure scopes clearly.
- Check whether the package contains `preinstall`, `install`, `postinstall`, or other lifecycle scripts.
- Verify provenance/attestations or signatures if supported by the registry and publisher.

Do not treat download counts, verified badges, or a public repository as standalone proof of safety. Inspect the release origin, permissions the package requires, and build reproducibility.

### Inspecting install scripts

Install scripts can run code inside the installation environment, typically with the privileges of the CI process or developer machine. When a new dependency includes lifecycle scripts, determine what the script does, whether it downloads binaries or makes external connections, and whether it is truly necessary.

Do not blindly disable all install scripts because some packages require compiling native modules or fetching binaries. Instead, restrict CI privileges, use minimal secrets, isolate build jobs that do not need publishing permissions, and review new or unexpectedly modified scripts.

### Controlling registries and configuration

Configuration files like `.npmrc` can specify registries, proxies, scopes, and install behavior. Never commit registry tokens or credentials to the repository. Use CI secret managers and read-only tokens with minimal scope. Audit registry configuration to prevent internal packages from unintentionally resolving from public registries.

For CDN packages, pin specific versions and use Subresource Integrity (SRI) when the resource fits this mechanism:

```html
<script
  src="https://cdn.example.test/library/4.2.1/library.min.js"
  integrity="sha384-BASE64_HASH_FROM_TRUSTED_RELEASE"
  crossorigin="anonymous"></script>
```

The integrity value in the example is a placeholder and cannot be used directly. Obtain the hash from a trusted release pipeline or compute it from the exact verified artifact. Whenever content changes, the hash must be updated accordingly. SRI checks that downloaded bytes match the declared hash; it does not verify library logic or provider trustworthiness.

Do not load scripts from `latest` URLs, mutable branches, or unpinned endpoints when exact production content control is needed. Keep CSP allowlists narrow and review every new host added to `script-src`, `connect-src`, `worker-src`, or related directives.

## Testing impact on browser security

A frontend dependency can change how the application interacts with the DOM, URLs, cookies, storage, and browser policies. After updating, run tests focused on the package's functionality.

### XSS, DOM sinks, and Trusted Types

If updating a framework, template engine, Markdown renderer, or HTML sanitizer, re-check:

- All untrusted data remains contextually escaped.
- Raw HTML insertion APIs were not newly introduced outside design intent.
- Sanitizers still enforce an appropriate allowlist and do not lose protection against dangerous URL schemes.
- Trusted Types policies remain functional and no overly broad default policy was introduced.
- CSP did not have to be loosened with `unsafe-inline` or `unsafe-eval` merely for compatibility with the new package without assessment.
- The bundle does not introduce unexpected external host scripts.

For sanitizer changes, test representative HTML, SVG, URL, and event-attribute payloads in a safe environment. Confirm output renders as expected and executes no scripts. A package's unit test suite does not substitute for integration testing against a real DOM.

### Cookies, requests, and CORS

If a package modifies the HTTP client, router, authentication SDK, or form library, verify:

- `credentials`/cookies are sent only to the intended origins and endpoints.
- Redirects do not forward tokens or sensitive headers to other hosts.
- CORS preflights and custom headers still conform to the allowlist.
- CSRF tokens are still sent and verified on state-changing operations.
- Retries do not replay operations with unintended side effects.
- URLs are parsed and normalized safely; no open redirects or origin check bugs are introduced.

Do not assume an HTTP client upgrade only affects API syntax. Changes to defaults around redirects, cookies, timeouts, or retries can shift security boundaries.

### CSP and security headers

Bundler or framework changes can alter filenames, inline script/style generation, dynamic imports, workers, or preloads. Check CSP reports and response headers across critical routes. If a new build generates inline scripts, evaluate nonces/hashes under the current architecture; never automatically add `'unsafe-inline'` just to clear Console errors.

Verify related headers such as `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Embedder-Policy`, and `Cross-Origin-Resource-Policy` when part of the application configuration. Ensure the deployment pipeline does not accidentally drop headers or apply them to only a subset of routes.

### Service workers and caches

Dependency updates can change bundle filenames, manifests, or caching strategies. Older service workers may continue serving stale HTML/JavaScript while the server has deployed new assets, causing version mismatches or executing outdated code.

Check:

- Cache keys and precache manifest versions are updated properly.
- New service workers install and activate according to the intended lifecycle.
- Old assets are not deleted while open clients still need them.
- Update/reload flows do not lose form data or business state.
- Rollbacks can restore both bundles and matching assets, not just the manifest.

Do not wipe user caches indiscriminately as a default fix. If forcing a service worker update is needed, design appropriate notifications and reload timing to avoid disrupting ongoing actions.

### Browser compatibility and accessibility

Test across the browser engines the product supports, not only one Chrome version on a developer machine. Updates can change polyfills, event handling, focus behavior, clipboard, file uploads, Web Workers, or newer APIs.

Run smoke tests across target browsers, required viewport sizes, and appropriate accessibility modes. Check keyboard navigation, focus after closing dialogs, screen reader error announcements, and loading states. A dependency update might produce no JavaScript errors while still degrading usability or accessibility.

## Update workflow in the repository

A practical workflow can be divided into the following steps:

1. **Create an update branch:** state the package, current version, target version, and rationale.
2. **Read advisories/changelogs:** identify fixed vulnerabilities, breaking changes, and required migrations.
3. **Update within scope:** update the required package and lockfile using the project's package manager.
4. **Review the diff:** inspect manifest, lockfile, registry, integrity, new packages, and install scripts.
5. **Clean install:** run a lockfile install in a controlled environment.
6. **Test:** run lint, type check, unit, integration, browser security tests, and production build.
7. **Generate artifacts:** store SBOM or build metadata if required by policy.
8. **Review and release:** document residual risks, obtain policy approvals, and deploy in stages.
9. **Monitor:** observe runtime errors, CSP reports, crashes, performance, and security alerts.
10. **Close the update:** record the released version, test evidence, and action plan if new findings emerge.

Example verification command sequence in an npm project:

```bash
# Confirm runtime and package manager versions
node --version
npm --version

# Inspect dependency state before updating
npm ls --depth=0
npm outdated
npm audit

# Update the selected package; replace placeholders with the reviewed package and version
npm install <package-name>@<target-version>

# Clean install from lockfile and run project checks
npm ci
npm run lint
npm test
npm run build

# Re-check the dependency tree after updating
npm ls --all
npm audit
```

The `lint`, `test`, and `build` scripts are examples; use your repository's actual script names. Run `npm ci` after generating the new lockfile to verify reproducible installation. Never run update commands directly in a production environment.

## Integrating dependency checks into CI/CD

CI should check dependencies on every pull request and on a periodic schedule. A minimal pipeline can include:

- Installing from the lockfile using pinned runtime/package manager versions.
- Scanning advisories for direct and transitive dependencies.
- Checking licenses or package policies per organizational rules.
- Detecting when a manifest changed without updating the lockfile.
- Running lint, unit, integration, browser tests, and build.
- Generating SBOM or artifact provenance if supported by the pipeline.
- Storing scan results alongside commit/build identifiers for traceability.

Do not let an unrelated warning block urgent patches indefinitely. Establish an exception workflow with an expiration date, approver, rationale, mitigations, and review date. Exceptions must never silently become permanent states.

### Dependabot automation

For GitHub repositories, Dependabot can open scheduled dependency update pull requests. Minimal example configuration:

```yaml
version: 2
updates:
  - package-ecosystem: "npm"
    directory: "/"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 5
    labels:
      - "dependencies"
```

Place the configuration file at `.github/dependabot.yml` in the repository if the organization uses GitHub Dependabot. Choose a schedule and PR limit suited to review capacity. This configuration only creates update proposals; diffs still require inspection, testing, and approval before merging.

If using Renovate or other tools, apply the same principles: group updates by risk level, avoid bundling too many major changes into one PR, and prioritize security updates according to SLA.

## Release, monitoring, and rollback

Dependency updates can affect users once the new bundle loads. When possible, release via canary or a fraction of traffic before expanding. Monitor:

- JavaScript error rates and chunk loading failures.
- CSP, Trusted Types, CORS, and service worker errors.
- Authentication errors, abnormal request rejections, or elevated retries.
- Core Web Vitals, load times, and bundle sizes.
- Crashes or engine-specific browser errors.
- New alerts from scanners or dependency publishers.

Rollback must restore a compatible artifact set: bundles, manifests, assets, service workers, and related configuration. If an update changed data schemas or cache formats, rolling back code alone may be insufficient. Plan backward compatibility before deploying such changes.

When rolling back, record the failing version, trigger symptoms, affected user scope, and rationale. Never keep a dependency with a known critical vulnerability simply because rollback is convenient; if a temporary revert is necessary, apply mitigations, set a strict time limit, and plan the follow-up patch.

## Handling a compromised dependency

If a published package is found to be hijacked or contain malicious code:

1. Identify the versions and timeframe in which the package was present in builds or CI.
2. Stop using the affected version and block pipelines from continuing to install it.
3. Audit artifacts, install logs, build runners, registry tokens, and secrets that could have been accessed.
4. Determine which production bundles contain the affected code and the scope of users who loaded them.
5. Execute the organization's incident response process; revoke or rotate credentials if exposure occurred or is suspected.
6. Replace with a verified clean version or remove the dependency if possible.
7. Rebuild in a clean environment, test, and release new artifacts.
8. Document the timeline, impact, decisions, and preventive actions.

Simply bumping a version number is insufficient if the package registry, maintainer account, or build pipeline remains compromised. Verify the release source and build environment before trusting new artifacts.

## Common issues when updating dependencies

| Symptom | Possible cause | Remediation |
|---|---|---|
| CI installs different packages than dev machines | Missing or out-of-sync lockfile; different package manager versions | Use clean lockfile installs and pin toolchains |
| Bundle triggers CSP errors | Package adds inline scripts, workers, or new hosts | Identify the violated directive, evaluate nonces/hashes or resource config; do not loosen CSP carelessly |
| Trusted Types throws errors | New dependency uses DOM sinks or unsupported policies | Locate the sink, update integration safely, and keep policies narrow |
| Some users still run old bundles | Service worker or CDN cache holds old assets | Check cache versions, manifests, asset TTLs, and client update flows |
| `npm audit` still reports vulnerabilities | Advisory in transitive dependency or no patch available | Use `npm explain`, inspect affected range and mitigations; record a time-bound exception if needed |
| Update breaks older browsers | Package dropped polyfills or uses newer APIs | Check browser support, transpile/polyfill settings, and test on target engines |
| Lockfile diff is unexpectedly large | Different runtime/package manager or full tree re-resolution | Use the standard toolchain, narrow scope, and review added/removed packages |
| Package downloaded from unexpected source | Misconfigured registry or scope | Inspect `.npmrc`, registry config, package identity, and credentials |

## Checklist for a dependency update pull request

- [ ] Stated the package, current version, target version, and rationale for updating.
- [ ] Read relevant advisories, changelogs, and migration guides.
- [ ] Identified direct/transitive packages and affected product components.
- [ ] Manifest and lockfile updated together using the project's package manager.
- [ ] Verified registry URLs, integrity hashes, new packages, and lifecycle scripts.
- [ ] Clean install from lockfile succeeded.
- [ ] Ran dependency scan and documented any remaining warnings with rationale.
- [ ] Ran appropriate lint, tests, build, and browser security regression tests.
- [ ] Verified CSP, Trusted Types, CORS, cookies, service workers, and bundles where relevant.
- [ ] Release, monitoring, and rollback plan in place.
- [ ] No secrets, tokens, or sensitive data in diffs or CI logs.

## Practice

In a test frontend application, select one direct dependency and one transitive dependency. Use the project's package manager to identify the parent package, current version, and available update version.

Perform these steps:

1. Save the output of `npm ls --all`, `npm outdated`, and `npm audit` prior to updating.
2. Read the changelog/advisory for the chosen package and state the reason for upgrading.
3. Create a separate branch, update one package along with the lockfile, and review the full diff.
4. Perform a clean install with `npm ci`, run checks, and create a production build.
5. Inspect the bundle, CSP/Trusted Types, and browser flows that use that package.
6. Create a test build, monitor errors, and rehearse rolling back to the previous artifact.
7. Record results, remaining warnings, and the decision to accept or defer the update.

If no advisory or newer version exists for the selected package, use a separate test package and do not introduce artificial changes into production dependencies. Never use real tokens, user data, or untrusted packages in practice exercises.

## Key takeaways

- Dependencies include runtime packages, transitive packages, build tools, and runtime-loaded third-party scripts.
- Controlled lockfiles, toolchains, and registries make builds reproducible.
- Prioritize by exploitability and real impact; do not rely solely on version numbers or CVSS scores.
- Review package identity, integrity, provenance, and install scripts to reduce supply chain risk.
- Run regression checks for XSS, CSP, Trusted Types, CORS, cookies, service workers, and browser compatibility when relevant dependencies change.
- Release in stages, monitor errors, and prepare rollbacks covering both bundles and assets/caches.
- Document security exceptions with an accountable owner, mitigations, and review deadline.
