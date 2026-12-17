# Reducing Transitive Dependencies

## 1. Why Are Transitive Dependencies an Architectural Security Decision?

When an application installs library A, library A may require B, and B may require C. Although the engineering team only declared A, the application or build process can download, process, and sometimes execute code from both B and C. B and C are called **transitive dependencies**.

~~~text
Application
   |
   +-- A: HTTP SDK                    <- direct dependency
   |    |
   |    +-- B: serializer             <- transitive dependency
   |         |
   |         +-- C: parser library    <- multi-level transitive
   |
   +-- D: reporting                   <- direct dependency
        |
        +-- C: parser library         <- same package via another path
~~~

The number of packages in an application can far exceed the lines in its direct declaration. Every node in the graph carries trust assumptions: who maintains the source, who has publish permissions, where artifacts come from, whether integrity is verified, which environments it may execute in, and which data or secrets it can touch.

**Reducing transitive dependencies** is the process of narrowing the packages and trust paths a system actually needs while controlling unavoidable dependencies. The goal is not to reach zero packages; the goal is to reduce feasible risks while preserving functionality, compatibility, and safe updatability.

Within the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module, this connects directly to secure design:

- **Least privilege:** build tools, install scripts, and runtime libraries hold only the permissions they truly need.
- **Secure defaults:** packages of unknown origin or versions outside approved lists are not accepted automatically.
- **Defense in depth:** controls span library selection, resolvers, registries, builds, artifacts, and runtime.
- **Fail-secure handling:** when an artifact cannot be verified, the deployment process halts or falls back to an approved path rather than silently skipping checks.
- **Trust boundaries:** a library crosses the boundary from an external ecosystem into a process with access to system data.
- **Attack-surface reduction:** removing unnecessary code, features, install hooks, and input-processing paths.

### Learning Outcomes

After this lesson, learners can:

1. Read direct and transitive dependency graphs across build, test, and runtime scopes.
2. Distinguish **downloaded packages**, **packages present in artifacts**, **executed code**, and **reachable code**.
3. Prioritize reducing risky branches by functionality, origin, exposure, and execution privileges.
4. Select appropriate alternatives, drop optional modules, limit scopes, apply exclusions, or isolate components.
5. Manage lockfiles, SBOMs, provenance, upgrades, and graph changes in CI/CD.
6. Verify that unwanted dependency paths are eliminated while preserving business and security invariants.

## 2. Understanding Dependency Types Accurately

| Type | Example | Risk Characteristics |
| --- | --- | --- |
| Direct dependency | App declares a payment SDK | Engineering team actively selects the package |
| Transitive dependency | Payment SDK requires HTTP or JSON libraries | May change silently on SDK upgrades |
| Runtime dependency | Parser loaded during request handling | May process untrusted input in production |
| Build dependency | Compiler plugin, bundler, code generator | May run in CI with access to registries, source, and secrets |
| Development/test dependency | Test runner, linter, mock server | Usually unneeded in production images, yet still executes code during build |
| Optional/peer dependency | Non-mandatory plugin, host-provided package | Installation behavior depends on package manager, platform, and config |
| Native/system dependency | OS libraries, shared libraries | Does not necessarily appear in language lockfiles |
| Vendored/embedded code | Source or binaries copied into another package | May not appear in standard package graphs |

**You cannot conclude production is safe just because a dependency sits in `devDependencies`.** In a CI pipeline, development packages can still execute scripts, read environment variables, or produce untrusted outputs. Conversely, a package in the runtime tree may never run in the path under review, yet still warrants assessment for install-time, load-time, and future call-path risk.

### 2.1. Four Distinct Sets to Track

~~~text
Resolved graph         = packages chosen by resolver from manifest and lockfile
Downloaded graph       = artifacts actually fetched / cached
Deployed artifact      = packages, files, and binaries inside the runnable artifact
Execution/reachability = code paths that can execute in the protected flow
~~~

These sets are related yet distinct. A dependency may be:

- Declared solely for testing and absent from the runtime image.
- Built and stripped from a bundle via tree shaking, while its install script already executed in CI.
- Present inside the image as an unused package, increasing surface area and patching overhead.
- Absent from a language SBOM because it was vendored into a binary or base image.
- Executed only when a rare feature is toggled, escaping ordinary tests.

Therefore, a risk-reduction strategy must state **which set it reduces** and verify at the corresponding stage.

## 3. Threat Model: External Libraries Crossing Trust Boundaries

Dependencies are code created and published by external parties. A typical supply chain:

~~~text
[Package maintainer]
           |
     Publish release
           v
[Public/private registry] -- metadata, artifact, signature/digest
           |
           | package resolver + lockfile
           v
[Developer workstation / CI builder]
           |
           | install hooks, compile, bundle, test
           v
[Artifact repository]
           |
           | image / application release
           v
[Production runtime] ---> [Network / Secrets / Database / Filesystem]
~~~

At every edge of this diagram, answer: **who can publish**, **which artifacts are trusted**, **is content verified**, **when can code execute**, **which privileges accompany it**, and **how is a problematic version revoked**.

### 3.1. Ways a Dependency Increases Risk

| Scenario | Impact Path | Consideration |
| --- | --- | --- |
| Parser vulnerability | Untrusted input reaches the library | Is the parser actually used on that input path? |
| Hijacked package release | An update introduces malware | Are artifact versions locked and provenance verified? |
| Typosquatting / dependency confusion | Resolver pulls a different package than intended | Are namespaces, registry mappings, and source ordering locked? |
| Install hook | Script runs during install/build | What secrets, network access, or artifact write rights does the builder have? |
| Unmaintained legacy library | No patches or compatible fixes | Can it be replaced or isolated from critical paths? |
| Rarely used optional branch | Plugin pulls dozens of packages | Is that feature truly needed, and needed in every service? |
| Out-of-purpose data handling | SDK collects telemetry or exfiltrates data | Have data policies and egress controls been reviewed? |
| Unclear license or origin | Governance and distribution risk | Is there enough evidence to approve use? |

Never equate an **exploitable dependency** with a **dependency flagged by a scanner**. A CVE may sit on an unreached branch or apply only to a rare config; conversely, a package with zero published CVEs may still ship malware or run dangerous scripts.

### 3.2. Reducing Count and Reducing Privilege Complement Each Other

Removing a trivial package while leaving a build plugin able to read all secrets reduces risk far less than restricting the plugin's privileges. A library running inside a web process inherits the application's database access; moving it into a low-privilege process with a minimal API can limit impact if compromised.

**Principle:** first remove unnecessary dependencies; for those retained, reduce privileges, constrain execution paths, protect origin, validate updates, and monitor behavior.

## 4. Building Graphs and Inventories from Multiple Sources

You cannot effectively prune transitive dependencies by reading only the direct-dependency manifest. Combine:

1. Project **manifest**: dependencies declared by the team.
2. **Lockfile** or dependency lock: versions, integrity values, and relationships selected by the resolver, per package manager mechanisms.
3. **Resolved graph** for specific configurations: compile, runtime, test, platform, and variants.
4. **Actual artifacts:** container images, packaged apps, binaries, and OS libraries.
5. **SBOM** (Software Bill of Materials): component inventory with relationships and versions generated from the appropriate build/artifact.
6. **Evidence:** code-usage reports, call-path searches, telemetry data, and bounded reachability analysis.

Notably, **an SBOM is an inventory—it does not prove safety or provenance**. It may miss embedded dependencies, dynamically loaded runtime versions, or OS components if the generator/process does not cover them.

### 4.1. Example with npm

Assume a Node.js application has a generated and committed `package-lock.json`:

~~~bash
# Dependency graph in the current environment
npm ls --all

# Explain why a package is pulled in
npm explain yaml

# Clean install exact dependencies per the committed lockfile
npm ci

# Check dependencies for advisories in the selected scope
npm audit

# Install runtime dependencies for a production stage
npm ci --omit=dev
~~~

**Note:** these are illustrative commands; exact syntax and behavior depend on the npm version. `npm ci` checks manifest/lockfile consistency and installs from the lockfile; it does not guarantee packages lack malware. `npm audit` reports only advisories recognized by the scan source, not clean bills of health. `--omit=dev` omits dev dependencies from the target environment; it does not undo effects of packages that already executed in a separate build step.

Do not rely solely on a local workstation tree. If CI uses a different OS, CPU architecture, package manager version, or flags, the installed graph may differ.

### 4.2. Example with Gradle

A JVM project using Gradle can inspect dependencies by configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath

# Find the path bringing a module into the runtime classpath
./gradlew dependencyInsight \
  --dependency org.example:legacy-parser \
  --configuration runtimeClasspath
~~~

This illustrates the workflow; not all projects share the same configurations or module names. For Gradle Kotlin/Android, Java test fixtures, or multi-module projects, inspect relevant configurations separately. A module present only on `testRuntimeClasspath` must still be assessed for test execution environments, yet should not be counted as a production runtime library if excluded from the final artifact.

### 4.3. Track Dependency Paths, Not Just Package Counts

In the opening graph, removing A may still leave C present via D. Excluding a package on one branch does not guarantee removal, because the resolver can still pull it via another path.

~~~text
Before: App -> A -> B -> C
             \
              -> D -> C

After dropping branch A:
        App -> D -> C    (C still exists)
~~~

Results must be verified via the **post-change graph** and, when reducing production artifacts, via the component inventory of the actual post-build artifact.

## 5. Prioritizing Branches with Real Risk

Do not optimize merely for "fewest packages." Categorize by purpose and potential impact:

| Question | High-Priority Indicator |
| --- | --- |
| Where is the package? | Present in production runtime or runs in high-privilege CI |
| Does it execute? | Has call paths handling untrusted data or has install hooks |
| What can it affect? | Reads secrets, network, filesystem, tenant boundaries, sensitive data |
| Is origin controlled? | Published from lightly controlled registries/maintainers, hard-to-verify artifacts |
| Is it maintained? | Long unmaintained, no valid patches, upstream EOL |
| Is it hard to fix? | No owner, many incoming paths, breaking API changes |
| Is there a lower-risk alternative? | Very narrow need pulling in a huge SDK/plugin |
| Product scope? | Shared across many services, widely distributed images, crosses trust boundaries |

A **High / Medium / Low** classification based on **exposure, impact, and exploitability** works well; document evidence, assumptions, and owners. Never invent false precision by adding up dependency counts.

### 5.1. Comparing Two Branches

**Branch A:** a small CLI formatting package used in test steps, version-locked, built in a secret-free environment. **Branch B:** a multi-provider SDK with native install scripts, build-time network access, and a dependency on an XML parser processing user-uploaded files in production.

Branch B merits higher priority even if it contains fewer packages than Branch A. Options include restricting to a single provider, dropping the unneeded XML plugin, or isolating the parser away from database-privileged processes.

### 5.2. Do Not Oversimplify "Reachability" as Proof of Safety

Reachability analysis helps identify whether a dangerous function or API can be invoked by the application, yet it has limits:

- Reflection, dynamic imports, and native code may be incompletely analyzed.
- Malware in install scripts executes **before runtime**, requiring no call path from the application.
- Vulnerabilities in package managers, compilers, or bundlers take effect during build.
- A rarely used branch today may be enabled by configuration tomorrow.
- A compromised library can execute initialization logic outside functions the application explicitly calls.

Use reachability to **prioritize**, never as the sole reason to skip origin verification or dependency upgrades.

## 6. Architectural Strategies to Reduce Transitive Dependencies

A practical priority order is: **drop unneeded requirements → narrow interfaces → replace overly broad direct dependencies → restrict installation scope → exclude verified-unused branches → isolate what must remain**.

### 6.1. Removing Unnecessary Features and Direct Dependencies

Every direct dependency is the root of a subtree:

- Remove packages left over from deprecated features still sitting in the manifest.
- Move test-only tools to appropriate test/build dependency scopes.
- Replace a single-purpose utility with built-in language features **only if** behavior and security are easier to verify.
- Avoid rewriting complex security components such as cryptography, certificate handling, or token validation just to cut package count; hand-rolled code is often riskier than well-maintained libraries.

For example, if you only need basic HTTP GET and the runtime already provides a reliable HTTP client, consider replacing a multi-purpose SDK that pulls dozens of optional modules. Still, test timeouts, retries, TLS, proxies, URL normalization, redirects, and SSRF protections before switching.

### 6.2. Selecting Narrow-Purpose Packages

An "all-in-one SDK" supporting multiple cloud providers, file conversions, telemetry, and plugins can pull in numerous parsers and subcomponents. You can:

1. Select official sub-modules solely for the provider in use.
2. Use narrow client APIs.
3. Place a dedicated adapter so the application is not tightly coupled to SDK types.
4. Keep feature scope explicit, preventing new modules from silently enabling on updates.

Example module-level dependency boundary:

~~~text
Business logic ---> interface StoragePort
                            |
                     StorageAdapter
                            |
                    Provider-specific SDK
~~~

When swapping providers or trimming the SDK, only the adapter changes. A **narrow interface** also creates an opportunity to bound SDK privileges; if the adapter only writes to one bucket, do not grant cloud-account-wide admin rights.

### 6.3. Distributing Only What Needs to Run

Separate build environments from runtime environments using multi-stage builds or equivalent packaging. Do not copy entire build directories, caches, toolchains, and test fixtures into runtime images.

Conceptual example for a Node.js service:

~~~dockerfile
# Illustrative example; real deployments must pin base images by digest.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
~~~

**Conditions of applicability:** `dist` layout, native modules, postinstall scripts, file permissions, base image, and runtime dependencies must be verified against the real application. This example only illustrates separating build steps from runtime-only installs; multi-stage builds **do not guarantee** minimal, reproducible, or secure images on their own.

Even when `devDependencies` are absent from the production image, they still run in CI. CI privileges—especially secrets and network egress—must still be evaluated and constrained.

### 6.4. Exclusions: Drop Only Branches Proven Unneeded

In Gradle Kotlin DSL, a transitive module can be excluded from a dependency:

~~~kotlin
dependencies {
    implementation("org.example:reporting-client:2.4.0") {
        exclude(group = "org.example", module = "unused-xml-plugin")
    }
}
~~~

**Package names are hypothetical.** Exclusions can cause runtime failures if the excluded package is actually used. Run integration tests, check other dependency paths, and re-verify `runtimeClasspath` and the final artifact. Excluding on one edge does not guarantee removal from all paths.

In npm, mechanisms like `overrides` can force a transitive version to patch bugs or unify the graph. **An override is not removing a dependency**; version changes require semver/API checks, tests, and upstream compatibility review. To eliminate a branch at its root, you may need to change the parent package, switch SDKs, or contribute changes upstream.

### 6.5. Isolating Necessary High-Risk Libraries

If user-uploaded files must be processed with a complex parser:

~~~text
Upload API
    |
    | only bounded bytes and metadata
    v
Parser worker (low privilege, CPU/RAM caps, no DB credentials)
    |
    | schema-validated result
    v
Domain service (dedicated business permissions)
~~~

This does not shrink the total package count across the system, yet it **reduces the blast radius** of a compromised dependency. Define input caps, resource limits, timeouts, filesystem bounds, network egress restrictions, and authentication between worker and domain service.

Never treat "running inside a container" as absolute isolation. Process privileges, sandboxing, kernel posture, and syscall controls determine effective isolation.

## 7. Version Locking and Controlling Graph Changes

Reducing dependencies once is insufficient if the next update silently pulls in 30 packages. Treat the graph as a **governed asset**, not merely a transient artifact of an install command.

### 7.1. Lockfiles and Reproducibility

Lockfiles pin resolved versions and relationships to the extent supported by the package manager. For a release:

- Commit manifests and lockfiles appropriately.
- Use install modes in CI that do not mutate lockfiles.
- Pin package manager/toolchain versions and build platforms when reproducibility is needed.
- Verify artifact integrity or checksums and download sources per ecosystem mechanisms.
- Ensure private-namespace packages resolve from the designated private registry and mapping.
- Build and retain evidence of the resolved graph, SBOM, and actual artifact digest.

**Locking versions does not mean freezing forever.** If a locked release carries a vulnerability, update it through a controlled process. Reproducibility tells you exactly what is running and verifies fixes; it does not replace maintenance.

Overly wide ranges like "latest compatible" cause unintended graph drift where no lockfile exists. Conversely, pinning every dependency with no update cadence prolongs exposure to vulnerable code. Combine **pin/lock + diff review + periodic updates**.

### 7.2. Reviewing Dependency Graph Diffs

A dependency update must answer:

| Question | Evidence |
| --- | --- |
| Which direct packages changed? | Manifest diff |
| Which transitive packages were added, removed, or changed version? | Resolved graph diff and lockfile diff |
| Did any new packages arrive from a different registry/namespace? | Registry metadata and approved source list |
| Do new packages introduce install scripts or native code? | Package/manifest inspection at the exact version |
| Did license, publisher, or maintenance status change? | Metadata and governance review |
| How did the runtime artifact's component count change? | Pre/post artifact SBOM |
| Were functionality and security verified? | Tests, scans, threat model review if needed |

A pull request changing one line in a direct dependency while pulling in a new SDK subtree remains an **architectural change** if that subtree executes in production, holds strong privileges, or opens external data paths.

### 7.3. CI Dependency Control Policies

An appropriate policy may include:

1. New dependencies require a stated purpose and owner.
2. High-risk packages require security approval.
3. Changes to the runtime graph relative to baseline must be reported clearly.
4. Packages fetched from unlisted registries or lacking integrity evidence are blocked per policy.
5. Verified vulnerabilities likely affecting the product are remediated within defined SLAs.
6. Exceptions require scope, rationale, compensating evidence, owner, and expiration review date.
7. Releases must link back to the dependency graph and SBOM used during build.

Sample brief diff report (all package names are hypothetical):

~~~text
Dependency change proposal #219
Direct: reporting-client 2.3.0 -> 2.4.0
Added transitive:
  - document-renderer 4.2.1 (runtime)
  - native-image-helper 1.1.0 (install hook)
Removed transitive:
  - legacy-template-engine 0.9.4
Runtime package count: 47 -> 48
Risk review: REQUIRED (new native install hook)
Owner: reporting-platform
Decision: BLOCK until build permissions and package provenance reviewed
~~~

This is illustrative data, not a real release. The value of the diff lies not in `47 -> 48`, but in catching a new native script executing at the build boundary.

## 8. Securing Resolution, Build, and Release

A dependency can cause damage **before the application ever starts**. Pruning the dependency tree must therefore go hand in hand with securing the build environment.

### 8.1. Resolvers and Package Sources

Key measures:

- Use explicit namespaces and registry mappings for internal packages; prevent resolvers from mistakenly preferring public packages of the same name.
- Control allowed package sources, certificate/trust stores, and publishing identities per ecosystem.
- Verify artifact checksums/integrity; when signatures are present, verify them against the exact published package.
- Avoid pulling packages from mutable URLs or Git branches without immutable commit/digest pins and source evaluation.
- Consider organization-managed registry proxies/caches when source governance and traceability are required.
- Monitor packages yanked from registries, ownership transfers, or releases violating policy.

The **registry → builder** path is a clear trust boundary: external content can become code executing with build-tool privileges. Using HTTPS alone does not prove content or publisher trustworthiness.

### 8.2. Restricting Build Tool Privileges

A malicious install script may attempt to read keys, tokens, source code, or access the network. Defense-in-depth measures:

1. Run builds in ephemeral, isolated environments, never on machines holding personal sessions.
2. Exclude production secrets from dependency install and test steps that do not need them.
3. Limit job write permissions, artifact publish rights, and network egress.
4. Govern install scripts by policy; disable scripts where appropriate and explicitly test packages requiring native builds.
5. Verify outputs, provenance, and bound artifact digests before promotion to deployment environments.
6. Record package manager versions, registries, lockfiles, platform, and job identities.

**Do not blindly enforce disabling all install scripts globally:** legitimate dependencies may require compilation or binary setup. The right process knows which scripts run, why, and grants only necessary privileges; if scripts are disabled, verify post-build functionality.

### 8.3. Image and OS Dependencies

Pruning npm or Gradle dependencies while using a base image full of unnecessary OS packages still leaves a wide attack surface. For the final artifact:

- Choose base images and OS distributions tailored to runtime needs.
- Remove administrative or debugging packages unneeded in production.
- Pin image references by digest where reproducibility is required.
- Apply security patches to both base images and system libraries.
- Run processes as non-privileged users with proper filesystem/network controls.
- Generate or inspect SBOMs covering OS, runtime, and language package layers.

Switching to an "ultra-minimal" image is not automatically safer if it breaks patching, observability, or verification; test operational and update workflows in practice.

## 9. Verifying Dependency Reduction Goals

A "remove dependency" change is complete only when proven:

1. The targeted component **has no remaining paths** in the resolved graph across relevant scopes.
2. The built runtime artifact **no longer contains** the component if removal was the goal.
3. Retained features operate correctly, including error paths, high load, and uncommon configurations.
4. The replacement introduces no newly expanded data access or privileges.
5. Builds remain reproducible, and retained components are identified and updatable.

### 9.1. Before-and-After Verification Chain

~~~text
Baseline:
  Manifest + lockfile + resolved graph + artifact SBOM
                    |
                    v
Identify target path(s) and owner
                    |
                    v
Remove / replace / exclude / isolate
                    |
                    v
Update lockfile through approved resolver
                    |
                    v
Build + tests + security checks
                    |
                    v
Compare final graph and deployed artifact
                    |
                    v
Review behavior, record decision and release
~~~

Re-run **all relevant checks after updating the lockfile**. Never use pre-removal scan results as evidence for the post-removal artifact.

### 9.2. Practical Verification Matrix

| Test | Purpose | Passing Condition |
| --- | --- | --- |
| Resolved graph per environment | No remaining path to target branch | All identified paths to the module are eliminated or approved |
| Clean build from lockfile | Catch reliance on stale environment state | Installs and builds without ad-hoc local directories/caches |
| Unit + integration | Catch broken retained functionality | Active features work properly |
| Rare configuration tests | Catch dynamically loaded plugins | No missing class/module errors on valid code paths |
| Security regression | Preserve authz, validation, input checks | No unauthorized allows, parser bypasses, SSRF, or new leaks |
| Runtime SBOM | Verify distributed artifact | Component inventory reflects actual packaged contents |
| Install/build sandbox | Check package side effects | No access to secrets or out-of-policy egress |
| Container/startup/health | Verify production readiness | Startup, readiness, graceful shutdown, and observability pass |
| Performance/compatibility | Check trade-offs | Latency, memory, and API contracts within approved thresholds |

**"Not shown in `npm ls`" is insufficient** if the package is vendored into source, bundled into a binary, or present in the base image layer. **"Not shown in SBOM" is also insufficient** if the scanner does not parse that artifact type.

### 9.3. Checking Duplicate Dependency Versions

A tree may pull multiple versions of the same library:

~~~text
App
  |-- SDK-A --> lib-json 1.x
  |-- SDK-B --> lib-json 2.x
  +-- Tool-C -> lib-json 1.x
~~~

Duplicate versions increase size, maintenance load, and patching complexity, yet **forcing alignment onto a single version** can break ABI/API compatibility or alter semantics. Instead:

- Inspect dependency paths and version ranges supported by parent packages.
- Prefer upgrading parent packages so they converge on a supported branch.
- Apply overrides/constraints only after functional and integration testing.
- Do not delete or force a library solely because of a "duplicate name"; distinct classloaders or isolation boundaries may exist for a reason.

## 10. Case Study: Reporting SDK Pulling Unnecessary Parsers

### 10.1. Context

Service **invoice-api** only exports CSV reports, yet uses a comprehensive SDK supporting PDF, XLSX, and XML. In the dependency graph, the SDK pulls:

~~~text
invoice-api
   |
   +-- all-format-export-sdk 4.0
       |
       +-- csv-writer 2.0
       +-- pdf-renderer 3.1
       |    +-- image-decoder 1.7
       +-- spreadsheet-engine 5.0
       +-- xml-parser 0.8
            +-- native-helper 1.2
~~~

All package names, versions, and figures in this case study are **hypothetical**, solely for practicing architectural decisions.

Business requirement: generate CSVs of invoices belonging to the logged-in tenant; no PDF, XLSX, or XML exports. The service can read sensitive customer data; the build tool has registry download access.

### 10.2. Determining What Must Be Retained

| Component | Actual Usage | Proposed Action |
| --- | --- | --- |
| `csv-writer` | Generates CSVs, used by app | Keep or adopt a smaller, trustworthy CSV exporter |
| `pdf-renderer` | No endpoint invokes PDF | Seek to drop branch if no hidden plugin relies on it |
| `image-decoder` | Serves PDF only | Removed transitively with `pdf-renderer` |
| `spreadsheet-engine` | Unimplemented feature | Remove once confirmed no consumer exists |
| `xml-parser` | No XML processing in current contract | Check dynamic call paths, then remove |
| `native-helper` | Accompanies XML branch only | Inspect install hook and eliminate incoming path |

**Do not delete randomly from leaves toward the root.** If the monolithic SDK forces loading all plugins, the right solution may be replacing the SDK with `csv-writer` behind a small adapter. Upstream might also publish a "CSV-only" package; inspect actual package organization.

### 10.3. Change Plan

1. **Baseline:** capture graph, lockfile, runtime SBOM, module sources, active endpoints, and install-hook risks.
2. **Contract check:** only CSV export exists; audit code paths, scheduled jobs, and feature flags.
3. **Introduce adapter:** an `ExportCsv` interface accepting tenant-scoped data and returning a CSV stream.
4. **Replace SDK:** use a dedicated CSV library or official sub-module without reimplementing complex security parsers.
5. **Remove old paths:** update manifest and lockfile; inspect both runtime and build graphs.
6. **Data protection:** test CSV escaping to mitigate formula execution when opened in spreadsheet software; verify encoding, memory limits, and tenant scoping.
7. **Compatibility checks:** test column headers, delimiters, special characters, large streams, and API responses.
8. **Artifact comparison:** generate post-build SBOM; verify PDF/XLSX/XML branches are absent from the runtime artifact if intended.
9. **Rollout:** deploy with halt conditions; monitor error rates, latency, and authorization invariants.

### 10.4. An Easily Missed Bug

Replacing the SDK with a plain CSV writer can cut dependencies while introducing **CSV formula injection** if user-controlled output values are opened in spreadsheet software. This shows that **reducing package count must never trade away functional security**.

Tests should include strings starting with characters spreadsheet applications may interpret as formulas, per format rules and actual consuming environments. The system must design appropriate handling rather than merely proving a smaller package tree.

### 10.5. Illustrative Measurement Results

Suppose after the change:

| Metric | Before | After | Meaning |
| --- | ---: | ---: | --- |
| Runtime packages within service scope | 48 | 19 | Fewer distributed components |
| Branches with native install hooks | 1 | 0 | Eliminated a build-time execution path |
| Non-CSV parsers | 3 | 0 | Removed unneeded input-processing paths |
| CSV functional tests | 18/18 | 18/18 | No regressions observed in this test suite |
| Tenant isolation tests | 12/12 | 12/12 | Tenant separation invariant still passes in tests |

These numbers **do not prove absolute security improvement**: build privileges, provenance of the new library, runtime data, test coverage, and updatability still matter. However, they provide concrete evidence of the change achieved.

## 11. Anti-Patterns and Fixes

| Anti-Pattern | Why Risky | Improvement |
| --- | --- | --- |
| Manually deleting directories inside `node_modules` | Next install restores them; easily breaks runtime | Edit manifest/lockfile and prune paths at the root |
| Running only a manifest scan | Misses transitives, vendored code, and artifacts | Inspect resolved graph, runtime SBOM, and build provenance |
| Installing the entire toolchain in runtime images | Adds unneeded components and execution power | Separate build and runtime; verify final artifact |
| Excluding a transitive module solely due to a CVE | Parent package may require that module | Prove module is unused, test, or upgrade upstream |
| Deleting a crypto library to roll your own | Likely introduces far worse cryptographic flaws | Choose a maintained library; narrow interface and privileges |
| Counting packages while ignoring install hooks | Malware can execute inside CI | Govern scripts and constrain builder privileges |
| Assuming version pinning suffices for security | Pinned packages can still be buggy or malicious | Verify origin, update regularly, track advisories |
| Applying overrides without testing | Can break API/ABI or alter behavior | Verify compatibility and rollback |
| Treating smallest image as an absolute goal | May hamper patching and operations | Measure real risk; test observability and update paths |
| Disabling all checks due to scanner noise | Loses visibility into new risks | Contextual triage, time-bound exceptions with owners |
| Installing one shared SDK across all services | Spreads unnecessary attack surface | Split SDKs by capability and service boundary |
| Removing a module from runtime only, ignoring build | CI exposure remains | Inspect the full chain from resolver to artifact |

### 11.1. Do Not Confuse SBOM, SCA, and Runtime Testing

An **SBOM** provides a component inventory. **SCA** (Software Composition Analysis) maps components against advisories, licenses, or policies. **Functional/security testing** verifies behavior under tested conditions. They complement one another; no single measure proves all vulnerabilities are gone.

When a scanner alerts on a transitive package, proceed in order:

1. Identify the **actual** package and version in the affected artifact or scope.
2. Determine whether the advisory applies to the deployed version and used features.
3. Find all paths pulling that package in.
4. Assess exposure, exploitation preconditions, and privilege scope.
5. Choose remediation: upgrade parent package, replace dependency, prune branch, isolate, or apply time-bound compensating controls.
6. Rebuild, verify the post-fix artifact, and record the decision.

If a highly exploitable vulnerability affects production, prioritize containment per incident procedures alongside long-term dependency tree reduction.

## 12. Building Metrics to Track Dependency Surface

Useful metrics go beyond raw package counts:

- **Direct/transitive count by scope:** how many packages sit in production runtime, build/test, and base images.
- **New dependencies per release:** newly added packages and percentage with clear owners/purposes.
- **Transitive depth and fan-out:** deep branches or parent packages pulling large subtrees needing attention.
- **Duplicate versions:** libraries appearing in multiple versions and compatibility reasons.
- **Known vulnerable components:** items with applicable advisories by severity and exposure, and time to remediation.
- **Unknown/unverified origin:** packages lacking release origin or required integrity evidence.
- **Install hooks / native packages:** components able to execute during build that require privilege control.
- **Unused branch removal:** pruned branches with evidence confirming absence from artifacts.
- **SBOM coverage:** percentage of artifacts and environments with accurate, updatable inventories.
- **Exception age:** age of active dependency policy exceptions.

Never optimize a metric by **hiding dependencies** inside binaries or vendoring source without recording them in inventory. That makes dashboards look "cleaner" while undermining patching, blast-radius searches, and origin investigation.

### 12.1. Avoiding Arbitrary Reduction Percentage Targets

Suppose package count drops from 100 to 70, yet:

- a well-maintained library was replaced with untested custom code;
- a package with an untrusted-input vulnerability was kept;
- upstream upgrades of a parent package were blocked;
- runtime or build privileges increased.

That change is unlikely to be a security improvement. A solid report states **which risk paths were closed**, **which remain**, **business trade-offs**, and **verification evidence**.

## 13. Applying the Process in Architecture Reviews

When designing a service or adding a library, require the proposer to complete a concise decision record:

| Item | Content to Record |
| --- | --- |
| Business capability | Specific feature requiring the package |
| Direct dependency and version | Name, origin, version, build/runtime scope |
| Transitive graph | Count, major branches, paths pulling risky packages |
| Alternative | Standard library, sub-module, separate service, or other library |
| Trust boundary | Registry, builder, runtime, accessible data, and privileges |
| Data/security effect | Input types, protected assets, network privileges, sensitive data |
| Maintenance/provenance | Maintainers, artifact origin, verification and update approach |
| Verification | Tests, SBOM, graph diff, scans, and rollout criteria |
| Owner/review date | Accountable owner and next review date |

Sample brief decision:

> **Decision:** remove the multi-format export SDK from `invoice-api`, retaining only a tested CSV export API. **Rationale:** no PDF/XLSX/XML flows exist; those branches introduce unneeded parsers and install hooks. **Required evidence:** graph diff, runtime SBOM, CSV integration tests, tenant isolation, and export limits. **Rollback:** revert to the prior release only if it still meets security requirements; if it has a known vulnerability, keep access blocked and roll forward with a fix.

### 13.1. Pre-Deployment Checklist

- [ ] Defined the exact capability the direct dependency must provide.
- [ ] Separated runtime, build, test, optional, and OS/native components.
- [ ] Captured baseline graph and artifact SBOM before changes.
- [ ] Traced all paths pulling in every targeted package.
- [ ] Evaluated removing the requirement, using the standard library, sub-modules, or a narrow adapter.
- [ ] Did not remove essential security components merely to cut package counts.
- [ ] Where exclusions/overrides are used, proved compatibility and tested rare paths.
- [ ] Lockfiles, download sources, integrity, and builder privileges are governed by policy.
- [ ] Inspected install hooks, network permissions, and secrets in CI.
- [ ] Verified the new graph and production artifact contents.
- [ ] Executed unit/integration/security regression, error-handling, and performance tests.
- [ ] Recorded residual risks, owner, update process, and rollback plan.
- [ ] Mechanisms exist to detect unapproved new dependencies in future releases.

## 14. Practice Exercises

### Exercise A — Tracing Transitive Dependencies

Given a hypothetical graph:

~~~text
Application
  |-- auth-sdk -> crypto-helper -> legacy-xml-parser
  |-- report-sdk -> pdf-renderer -> legacy-xml-parser
  |-- analytics-client -> http-client
  +-- test-runner -> mock-server -> legacy-xml-parser
~~~

Assume the production application only generates CSV reports and does not process XML; `legacy-xml-parser` has an advisory related to a specific parsing mode.

Answer:

1. How many paths lead from Application to `legacy-xml-parser`?
2. If `report-sdk` is removed, does the parser disappear from runtime or from the entire build graph?
3. What must be checked before removing or replacing `auth-sdk`?
4. Why must `test-runner` still be evaluated in CI even though it does not appear at runtime?
5. Propose an order of changes and how to prove the parser is absent from the runtime artifact.

**Hint:** in this graph, three paths reach the parser. Removing one branch leaves the other two intact. Distinguish runtime targets from the full build/test chain.

### Exercise B — Choosing Between Replacing an SDK and Excluding

An application uses a multi-provider payment SDK that pulls an XML plugin and a native install script. The team wants to exclude both packages directly via build configuration.

Create a comparison table across three options:

- Keep the SDK, upgrading to a supported version with optional modules.
- Switch to a client solely for the active provider behind a narrow adapter.
- Exclude the two packages on the current branch.

For each option, record **business impact**, **runtime/build risk**, **verification method**, **upstream coupling**, and **conditions blocking deployment**. Never choose exclusion without proving the SDK does not invoke those modules along valid flows.

### Exercise C — Reviewing a Change Request

A pull request merely bumps a direct dependency version from 2.0 to 2.1. The resolved graph shows:

~~~text
NEW: install-helper (postinstall hook; network access)
NEW: experimental-parser
UPDATED: json-core 3.1 -> 4.0
REMOVED: old-parser
~~~

Write a brief review covering:

1. Questions that must be answered before allowing merge.
2. How to inspect provenance and hook permissions.
3. Tests required for the new parser and the major bump of `json-core`.
4. How to confirm whether the production artifact includes `experimental-parser`.
5. Criteria to approve, block, or issue a time-bound exception.

### Exercise D — Designing a Team Dependency Policy

A team operates 20 services using npm, Gradle, and container images. Currently they only run CVE scans on manifests, store no graphs, and do not know which packages reside in runtime images.

Design a minimal workflow with stages: **baseline → lockfile → graph/SBOM → change check → risk review → testing → release → monitoring**. Specify data retained per release and incident response when a transitive dependency is confirmed vulnerable.

**Acceptance criteria:** the process has owners, separates build/runtime, identifies dependency paths accurately, includes provenance evidence, verifies fixes, and avoids exposing broad secrets in CI.

## 15. Summary

Reducing transitive dependencies is a way to **eliminate unnecessary code and trust relationships** that a system must accept. The work starts with architecture and actual functional needs, moves through dependency graphs, artifact origins, build privileges, and distribution artifacts, and concludes with tests and measurable evidence.

Before adding or updating any SDK, ask: **"Which packages will enter build and production because of this decision? Where are they allowed to execute, with what privileges, and can we achieve the same goal with less code, fewer privileges, and fewer trust boundaries?"** When the answer is captured as a verifiable decision, updating dependencies lets the system evolve flexibly while keeping security invariants intact.
