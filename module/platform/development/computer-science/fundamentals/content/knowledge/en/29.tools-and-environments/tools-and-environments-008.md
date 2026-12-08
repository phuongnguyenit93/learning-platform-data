# Package Managers, Dependency Versions, and Lockfiles

When building software, programmers rarely write everything from scratch. An application may use libraries for date/time handling, testing, database connectivity, or user interfaces. Downloading those libraries to a machine is only the first step: the project must also know **which packages are needed, which versions, what those packages depend on, and how to ensure every machine installs consistently**.

Three concepts solve this problem: **package managers**, **dependency version constraints**, and **lockfiles**. This is foundational knowledge when setting up development environments, working in teams, running tests, and deploying software.

After this lesson, readers will be able to:

- Distinguish packages, direct dependencies, transitive dependencies, and dependency graphs.
- Read exact version declarations, version ranges, and how Semantic Versioning is used.
- Explain the distinct roles of a project manifest file and a lockfile.
- Follow an appropriate workflow for installing, updating, and auditing dependencies when working individually, in a team, or in CI.
- Recognize the limitations of lockfiles with respect to reproducibility and security.

## 1. Software packages and package managers

A **software package** is a distributable unit that other projects can consume. Depending on the ecosystem, a package can contain source code, compiled code, version metadata, a dependency list, command-line tools, or accompanying assets.

A **package manager** is a tool that helps an application locate, download, install, and manage required packages. Typically, it handles several related steps:

1. Read the manifest file to learn which packages the project requires.
2. Find versions satisfying constraints of the project and related packages.
3. Build the dependency graph, download packages from configured registries, and verify relevant metadata.
4. Place packages into the installation environment or cache so the program can use them.
5. Write or read selected version information in a lockfile if the ecosystem supports one.

A few common examples:

| Ecosystem | Tool | Common manifest file | Common lockfile mechanism |
| --- | --- | --- | --- |
| JavaScript / Node.js | npm | `package.json` | `package-lock.json` |
| JavaScript / Node.js | pnpm | `package.json` | `pnpm-lock.yaml` |
| JavaScript / Node.js | Yarn | `package.json` | `yarn.lock` |
| Python | uv, Poetry, or pip | `pyproject.toml` or `requirements.txt` | `uv.lock`, `poetry.lock`, or pinned version lists |
| Rust | Cargo | `Cargo.toml` | `Cargo.lock` |
| Java | Maven, Gradle | `pom.xml` or Gradle build configs | Dependency pinning/locking mechanisms depending on tool config |

These tools solve the same dependency-management problem, yet **version syntax, dependency resolution algorithms, and lockfile formats are not necessarily equivalent**. When switching ecosystems, read the conventions of the specific tool in use.

### 1.1. Direct and transitive dependencies

Suppose the application `shop-app` uses `web-framework`, which in turn requires `http-parser` and `logger`:

~~~text
shop-app
└── web-framework@2.3.1       (direct dependency of the application)
    ├── http-parser@1.5.0     (transitive dependency)
    └── logger@3.2.4          (transitive dependency)
~~~

- **Direct dependency**: a package that the project explicitly declares it uses.
- **Indirect / transitive dependency**: a package required by another dependency.
- **Dependency graph**: the collection of packages and "package A needs package B" relationships.

Even a project declaring only a handful of libraries can install dozens or hundreds of transitive packages. Therefore, merely remembering the libraries a developer personally added is not enough to restore the entire environment.

### 1.2. Runtime dependencies and development dependencies

In a Node.js project:

- `dependencies` typically holds packages needed for the application to run.
- `devDependencies` typically holds tools used during development, such as test runners, linters, or bundlers.

Some ecosystems also have **peer dependencies** (an integrating package expects the host application to provide a compatible version) and **optional dependencies** (which may be skipped under certain conditions). Categorizing properly reduces unnecessary package installs and prevents version errors.

## 2. Manifest files: what does the project need?

A **dependency manifest** records the requirements developers intentionally specify. It answers the question: "Which packages and version ranges does this project accept?"

Excerpt from a `package.json`:

~~~json
{
  "name": "dependency-demo",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "test": "node --test"
  },
  "dependencies": {
    "lodash": "^4.17.21"
  },
  "devDependencies": {
    "eslint": "^9.0.0"
  }
}
~~~

This example describes **requirements**: the application uses `lodash` in the 4.x branch satisfying `^4.17.21`, and `eslint` for development. It does not yet list all transitive packages or the exact versions resolved during a specific install.

Manifests and source code are normally stored in a version control system like Git so collaborators can view and discuss every dependency change.

## 3. Versions and version selection rules

A widely used representation is **Semantic Versioning (SemVer)**:

~~~text
MAJOR.MINOR.PATCH
  2  .  4  .  1
~~~

Under the semantics SemVer defines for a public API:

- **MAJOR** increments for backward-incompatible changes.
- **MINOR** increments when adding backward-compatible functionality.
- **PATCH** increments for backward-compatible bug fixes.

For example, `2.4.1` has major = 2, minor = 4, patch = 1. This is a **publisher-declared convention**, not an absolute proof that an upgrade will never introduce bugs. Pre-release versions also exist, such as `2.5.0-beta.1`.

### 3.1. Exact versions and version ranges

In npm's common constraint syntax, you may encounter:

| Declaration | Meaning for 1.x versions | Consequence |
| --- | --- | --- |
| `1.4.2` | Accepts only `1.4.2` | Less churn when re-resolving dependencies |
| `^1.4.2` | `>=1.4.2` and `<2.0.0` | Allows minor and patch upgrades |
| `~1.4.2` | `>=1.4.2` and `<1.5.0` | Allows patch upgrades within 1.4 |
| `>=1.4.2 <2.0.0` | Explicit version range | Flexible; requires understanding both bounds |
| `*` | No specific restriction | Likely to pull unexpected new versions |

**Note on 0.x versions:** In npm, `^0.2.3` allows from `0.2.3` up to before `0.3.0`; it does not mean every `0.x` version is accepted. Some other ecosystems use different syntax or rules.

There are two separate decisions:

1. **Constraints** define which versions are *permitted*.
2. The **dependency resolver** picks one concrete version satisfying all constraints across the graph at resolution time.

For example, `^1.4.2` may permit both `1.4.2` and `1.7.0`. If two resolutions occur when different versions are available, they can pick different results. That is why projects usually need a lockfile as well.

### 3.2. Version conflicts

Suppose two libraries have conflicting requirements:

~~~text
app
├── library-A
│   └── utility-lib: ^1.0.0
└── library-B
    └── utility-lib: ^2.0.0
~~~

The two ranges `^1.0.0` and `^2.0.0` do not overlap. Depending on the package manager and module-loading model, the tool may install both versions side by side, require the developer to adjust dependencies, or report an unresolvable conflict. **A lockfile only records one valid resolved outcome; it cannot make two contradictory requirements compatible.**

## 4. Lockfiles: what did the environment actually choose?

While the manifest expresses "what the project accepts," the **lockfile** records "what the resolver selected" for a concrete dependency graph.

In npm, `package-lock.json` typically records:

- Exact names and versions of direct and transitive packages.
- Dependency relationships among packages.
- Download source info and integrity verification hashes when available.
- Installation metadata.

Conceptual example:

~~~text
Manifest:
  web-framework: ^2.3.0

Locked resolution:
  web-framework: 2.4.1
  ├── http-parser: 1.5.0
  └── logger: 3.2.4
~~~

If `web-framework@2.5.0` is published later, the `^2.3.0` constraint could accept the new release. However, when installing with the existing lockfile and a lock-respecting install command, the environment still uses the locked versions instead of jumping to `2.5.0` unannounced.

### 4.1. Why lock transitive dependencies too?

Suppose a team pins `web-framework`, yet `web-framework` allows `logger@^3.0.0`. Person A installs on Monday and gets `logger@3.1.0`; person B installs on Friday and gets `logger@3.2.0`. They can behave differently despite having the exact same manifest file.

The lockfile records the choice for `logger` as well, preventing this kind of drift when teammates or CI systems reinstall the project from the same state.

### 4.2. Manifests and lockfiles do not replace each other

| Question | Manifest | Lockfile |
| --- | --- | --- |
| Which packages does the project want to use? | Directly declared | Reflects the outcome |
| Within what range are upgrades allowed? | Specifies constraints | Records currently selected versions |
| Which transitive packages were actually chosen? | Usually not fully listed | Usually stored in full |
| Who usually edits it intentionally? | Developers or package manager commands | Package manager tool |
| Should it be tracked in Git? | Yes | Usually yes, depending on project type and ecosystem |

An application project normally tracks both the manifest and lockfile in Git so all contributors use the same resolved versions. For a **library published for other projects to install**, conventions can differ: the library's lockfile helps test and develop the library itself, yet does not dictate the dependency graph of downstream applications consuming that library.

**Never edit a lockfile by hand** merely to change a version string. Doing so can cause dependency graphs, registry metadata, or integrity hashes to mismatch. Use the package manager to regenerate the resolution, then review the diff in Git.

## 5. Illustrative workflow with npm

The following commands are examples for an environment with Node.js and npm installed. Exact directory names do not matter; what matters is understanding how each action changes dependency state.

### 5.1. Creating a project and adding packages

~~~bash
mkdir dependency-demo
cd dependency-demo
npm init -y
npm install lodash
npm install --save-dev eslint
~~~

Afterward, the directory typically has the layout:

~~~text
dependency-demo/
├── package.json
├── package-lock.json
└── node_modules/
~~~

- `package.json` declares direct dependencies and project info.
- `package-lock.json` records the resolved versions.
- `node_modules/` holds installed packages in the local environment; this directory is normally excluded from Git.

Running `npm install <package-name>` adds or updates dependencies and can modify both the manifest and lockfile. The `--save-dev` flag records the package under development dependencies.

### 5.2. Synchronizing installs in a team and on CI

Once one contributor has created and committed `package.json` and `package-lock.json`, another contributor pulling the code from Git can run:

~~~bash
npm ci
~~~

In npm, `npm ci` requires the lockfile to match the manifest, performs a clean install strictly from the lockfile, and does not modify manifest/lock files to re-resolve versions. This command suits CI and testing steps requiring consistency.

Conversely, `npm install` is appropriate when adding, removing, changing, or syncing dependencies during development; where needed, it can update the lockfile.

Typical team workflow:

~~~text
Developer changes dependencies
        ↓
Run tool to update manifest and lockfile
        ↓
Review Git diff + run tests
        ↓
Commit relevant manifest and lockfiles
        ↓
CI checks out code and runs npm ci
        ↓
CI runs build, tests, and project checks
~~~

If you commit `package.json` while forgetting the updated lockfile, other machines or CI may fail because the two files are out of sync, or fail to receive the exact package versions the developer tested.

### 5.3. Updating dependencies in a controlled way

Commonly used commands:

~~~bash
npm ls --depth=0
npm outdated
npm update
npm audit
~~~

- `npm ls --depth=0` displays top-level installed packages.
- `npm outdated` helps spot packages with newer versions available in the registry.
- `npm update` updates packages within declared constraints; inspect actual changes in manifest/lockfile.
- `npm audit` checks known vulnerability advisories accessible to npm; results must be evaluated, as not every alert carries the same real-world impact.

A careful update workflow picks the target package, checks release notes, updates with the package manager, inspects the lockfile Git diff, runs tests, and verifies key application flows. Major upgrades often require reviewing and updating source code.

## 6. Why can using the same lockfile still produce different results?

A lockfile **improves reproducibility** but does not by itself guarantee two environments behave identically. Outcomes also depend on other factors:

| Varying factor | Example impact | How to reduce risk |
| --- | --- | --- |
| Runtime and tool versions | Two versions of Node.js or npm handle an edge case differently | Specify and align tool versions |
| Operating system and CPU architecture | Packages with native code or platform-specific dependencies | Test on target platforms, use matching images |
| Environment variables and config | Missing env vars, different network or registry config | Manage config explicitly, verify in CI |
| Install and build scripts | Scripts downloading or generating extra files during install | Control scripts, build tools, and download sources |
| Package sources change or become unreachable | Broken registry, artifact, or mirror | Use trusted sources and appropriate caches |

Furthermore, lockfiles vary in what they guarantee. Some ecosystems store artifact integrity checksums; others require extra mechanisms to pin hashes, download sources, or execution environments. To achieve higher reproducibility, **pin runtime/tool versions, define the build environment, and control external inputs**.

In particular, **locking versions does not mean security safety**. A locked version may contain undiscovered or newly disclosed vulnerabilities. Do not "freeze forever"; maintain a schedule for reviewing and updating dependencies.

## 7. Connections to Python, Rust, and Java

The same dependency-management principles take different forms across ecosystems:

**Python.** Projects can declare dependencies in `pyproject.toml`; tools like uv or Poetry maintain their own lockfiles. With pip, `requirements.txt` can contain pinned versions such as `requests==2.32.3`. However, a list produced by `pip freeze` only snapshots packages currently installed in the active environment; it does not automatically express original declared intent, download sources, or full hash-locking guarantees. Do not assume every `requirements.txt` is equivalent to a full lockfile.

**Rust.** `Cargo.toml` declares dependencies and version constraints; `Cargo.lock` stores versions resolved by Cargo. Applications typically check `Cargo.lock` into Git to reproduce builds; how libraries handle lockfiles depends on release goals and Cargo guidelines.

**Java.** Maven uses `pom.xml` to describe projects and dependencies; Gradle uses build config files and supports dependency locking when enabled. Do not assume every Maven or Gradle project has a default lockfile equivalent to `package-lock.json`.

Therefore, when onboarding to an unfamiliar project, check three things: **where is the manifest, which tool resolves dependencies, and how does the project pin actual versions**.

## 8. Common errors and how to handle them

### 8.1. "Works on my machine, fails on yours"

**Symptom:** Two people check out the same code, yet tests or builds yield different results.

**Checks:** Are both on the same commit? Do they have the same manifest and lockfile? Are they using the same runtime, package manager, and target OS? Did someone run a dependency-updating command differently from team workflow?

**Resolution:** Sync commits, use lockfile-based installation, check tool versions, and compare environments. Do not jump to blaming application source code.

### 8.2. "`npm ci` reports lockfile out of sync"

**Common cause:** Someone edited `package.json` without updating `package-lock.json` to match, or used different install settings from when the lockfile was generated.

**Resolution:** In an appropriate development environment, run `npm install` with the right config to sync, review lockfile changes, run tests, and commit the necessary files. Never hand-edit version numbers in the lockfile to silence the error.

### 8.3. "I updated the manifest but the machine still uses the old version"

**Possible cause:** The install directory or lockfile still pins the earlier version; the install command used did not re-resolve as the developer expected.

**Resolution:** Inspect installed versions with `npm ls`, check locked versions, and run the appropriate update operation explicitly. Distinguish "permitted to use a newer version" from "actually switched to the newer version."

### 8.4. "Git merge caused a lockfile conflict"

**Cause:** Two branches altered the dependency graph, causing overlapping regions of the lockfile to change.

**Resolution:** Merge the declared intent in the manifest, regenerate a valid lockfile using the same package manager version, inspect changes, and run tests. Blindly picking one side of the conflict can drop a dependency the other branch requires.

### 8.5. "We have a lockfile, so we don't need security updates"

This is a misconception. Version locking helps **know exactly which versions the application runs**, making auditing and vulnerability triage easier. Teams must still monitor security advisories, assess real impact, update, and test periodically.

## 9. Step-by-step reasoning example

Suppose an application's manifest declares:

~~~json
{
  "dependencies": {
    "example-lib": "^1.4.2"
  }
}
~~~

Assume this is an illustrative package and the registry sequentially publishes `1.4.2`, `1.5.0`, and then `2.0.0`.

1. On day one, the resolver selects `1.4.2` and the lockfile records this choice.
2. On day two, the publisher releases `1.5.0`. The range `^1.4.2` permits `1.5.0`, yet an install using the existing lockfile stays on `1.4.2`.
3. On day three, the publisher releases `2.0.0`. This version is **outside** the `^1.4.2` range.
4. When the team wants to move to `1.5.0`, they run the appropriate update operation, record the updated lockfile, and run tests.
5. When they want to move to `2.0.0`, they must update the constraint to allow major version 2 and evaluate breaking changes.

Mental model to remember: **the manifest defines the allowed version domain; the resolver picks a solution; the lockfile records the chosen solution; tests verify that solution works for the application.**

## 10. Self-check questions

**Question 1.** If an application declares only three direct packages, why can many more packages appear when installing?

*Suggested answer:* Each direct package may require transitive dependencies; resolution must cover the entire graph.

**Question 2.** Why can two machines with the same `package.json` still receive different library versions?

*Suggested answer:* A manifest can declare version ranges; when resolved at different times, the tool can select different versions if a shared lock state is not used.

**Question 3.** After changing dependencies, why should the lockfile be included in code review?

*Suggested answer:* The lockfile reveals all version selections, including changed transitive packages; it is a critical input to builds and tests.

**Question 4.** Does having `Cargo.lock` or `package-lock.json` guarantee identical behavior across all operating systems?

*Suggested answer:* No. Runtimes, CPU architectures, native packages, install scripts, and environment configurations can still introduce differences.

**Question 5.** If a library is found to have a vulnerability, is deleting the lockfile a good fix?

*Suggested answer:* No. Identify the affected package/version, choose an appropriate fix version, re-resolve dependencies with the tool, review changes, and test. Deleting the lockfile arbitrarily can unexpectedly upgrade dozens of unrelated packages.

## Key takeaways

- **Package managers** locate, resolve, and install the dependency graph.
- **Manifests** express packages and version ranges a project accepts; **lockfiles** record resolved versions, including transitive dependencies when supported by the tool.
- **Installing from the lockfile**, tracking dependency changes in Git, and running tests reduce drift across environments.
- **Lockfiles are one piece of environment control**, working alongside runtime management, platform alignment, trusted registries, and security updates for stable software development.
