# Checking Node.js, Yarn, and Operating System Version Requirements Before Initializing Backstage

## 1. Objectives and Scope

Before creating a developer portal with **Backstage**, you need to verify that your development machine uses the correct **operating system**, **Node.js**, and **Yarn**. These three components determine whether app initialization commands, dependency installation, frontend/backend builds, and plugin execution will run reliably.

This lesson belongs to the **Getting Started** chapter of the `DEVOPS_BACKSTAGE` module. Upon completion, you will be able to:

1. Identify the compatible Node.js and Yarn version ranges for the Backstage version you plan to use.
2. Inspect Linux, macOS, and Windows via Windows Subsystem for Linux (WSL) using practical commands.
3. Distinguish between the Node/Yarn versions installed on your machine and the requirements of a **specific Backstage repository**.
4. Prepare an appropriate environment to subsequently build the Software Catalog, manage ownership, Software Templates, TechDocs, develop plugins, and integrate DevOps tools.
5. Diagnose common errors before running `npx @backstage/create-app@latest` or `yarn install`.

**Principle:** Always verify the requirements from the Backstage version you are using and from `package.json` in the repository. The version numbers in this lesson reflect official documentation at the time of writing (30/11/2026); when upgrading Backstage, re-check the [versioning policy](https://backstage.io/docs/overview/versioning-policy/).

## 2. Essential Version Requirements

### 2.1. Compatibility Matrix for the Current Backstage Release

As of Backstage **v1.57.0**, the two supported Node.js release lines are **24** and **26**. The release notes specify the version range in `engines.node` for a newly created application:

```json
{
  "engines": {
    "node": "^24.15.0 || ^26.13.0"
  }
}
```

| Item | Requirement or Recommendation for Lesson Examples | Quick Check |
| --- | --- | --- |
| Node.js | **24.15.0 or higher in line 24**, or **26.13.0 or higher in line 26** | `node --version` |
| npm | Installed alongside Node.js; used to run `npx` or install Corepack when needed | `npm --version` |
| Yarn | The current Backstage installation guide uses **Yarn 4.4.1**; a specific project may pin another version | `yarn --version` |
| Operating System | Unix-like environment: **Linux**, **macOS**, or **Linux inside WSL on Windows** | `uname -s` |
| Build Tools | GNU-like toolchain with `make`, a C/C++ compiler, and required packages | `make --version`, `cc --version` |
| Minimum Resources for Standalone Demo | Around **6 GB RAM** and **20 GB free disk space**; more plugins require additional resources | Check per OS |
| Other Tools | Git; `curl` or `wget`; Docker when using container-based workflows | `git --version`, `docker --version` |

Sources: [Standalone Installation](https://backstage.io/docs/getting-started/), [Backstage v1.57.0 release notes](https://backstage.io/docs/releases/v1.57.0/), and [Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/).

**Reading Version Range Syntax Correctly:**

- `^24.15.0` accepts compatible versions in the `24.x` line from `24.15.0` upward, but does not accept `25.x`.
- `^26.13.0` accepts versions from `26.13.0` upward in the `26.x` line, but does not accept `27.x`.
- The `||` operator means **either** range is valid. For example, `v24.15.0` and `v26.13.0` are valid; `v22.x`, `v24.14.0`, or `v25.x` do not meet the requirements of the application version noted above.
- Older Backstage releases may specify a different `engines.node`. Do not arbitrarily upgrade or downgrade Node on an active repository before reading that repository's own constraints.

Node.js provides the runtime for the backend, CLI commands, and frontend build tools. Yarn is the dependency and workspaces manager. Having a supported Node.js version does **not** guarantee that every third-party package or plugin outside the Backstage ecosystem is compatible with it; you still need to check dependencies when developing or upgrading plugins.

### 2.2. Why Not Just Install the "Latest Version"?

Backstage maintains a policy of supporting recent Node.js LTS lines and publishes minimum **minor/patch** levels when dependencies require them. A higher major release line is not necessarily supported immediately, while an end-of-life release line might still execute some commands yet fail during installation or build steps.

Yarn also has different generations:

- **Yarn Classic (1.x)** is not the Yarn 4 version used by the current Backstage creation guide.
- **Yarn 4.x** is typically pinned per project via the `packageManager` field in `package.json` and activated by Corepack.
- Running `yarn --version` **outside** a repository may return a different result from running it **inside** a repository that defines `packageManager`.

Therefore, you must verify the **actual runtime environment**, rather than merely reading a single version line from documentation.

## 3. Checking the Operating System Before Installing Node/Yarn

### 3.1. Linux

Open a terminal in Linux (Ubuntu, Debian, or an appropriate distro) and run:

```bash
uname -s
uname -m
cat /etc/os-release
uname -r
```

The output of `uname -s` is typically `Linux`. `uname -m` shows the CPU architecture (such as `x86_64` or `aarch64`); this information is useful when selecting Node.js builds and dependency binaries.

To check build tools and network utilities:

```bash
command -v git
command -v curl || command -v wget
command -v make
command -v cc
git --version
make --version
```

If `make`, the compiler, or headers are missing on Ubuntu/Debian, you can install them according to your machine's policy:

```bash
sudo apt update
sudo apt install -y build-essential git curl
```

Package installation commands modify the system and should only be run when you have the appropriate permissions, network access, and the matching distro family. For Fedora, RHEL, Alpine, or other distros, use the corresponding package manager and compiler toolchain; do not copy `apt` commands onto a system without `apt`.

### 3.2. macOS

In Terminal, run:

```bash
uname -s
uname -m
sw_vers -productVersion
xcode-select -p
git --version
```

`uname -s` outputs `Darwin` on macOS. `uname -m` distinguishes between `arm64` (Apple Silicon) and `x86_64` (Intel) architectures. `xcode-select -p` checks whether Command Line Tools are installed.

If the machine does not yet have build tools:

```bash
xcode-select --install
```

After installation, open a new terminal and re-check `xcode-select -p`, `make --version`, and `cc --version`. Installing the full Xcode IDE is not required for all scenarios; Command Line Tools generally provide the necessary build utilities.

### 3.3. Windows: Check WSL First

The official Backstage guide requires a Unix-like environment; on Windows, the appropriate choice is **Windows Subsystem for Linux**. Do not treat `node --version` output in **Windows PowerShell** as proof that Node inside **WSL** is ready: these are two separate environments with independent installations and paths.

In **Windows PowerShell**, check:

```powershell
wsl --status
wsl --list --verbose
```

The second command displays installed distros and the `VERSION` column. You should use **WSL 2** for a modern development environment. If WSL is not installed yet, follow [Microsoft's WSL installation guide](https://learn.microsoft.com/windows/wsl/install) in PowerShell with appropriate privileges, then launch a Linux distro.

Inside the **WSL Linux terminal** (for example, Ubuntu), check further:

```bash
uname -s
uname -r
cat /etc/os-release
command -v node
node --version
```

For example, `uname -s` returns `Linux` and `uname -r` may contain `microsoft-standard-WSL2`. You will execute Node.js, Yarn, and Backstage installation commands **inside the WSL terminal**. You should store the workspace on the Linux filesystem, such as `~/projects/backstage-portal`, to minimize performance and path issues when running Node tooling inside WSL.

### 3.4. Memory and Disk Space

The standalone demo in the official guide requires at least around 6 GB of RAM and 20 GB of free disk space. To check:

| Operating System | Example Command | How to Interpret |
| --- | --- | --- |
| Linux/WSL | `free -h` and `df -h .` | Shows available RAM and disk space on the project's filesystem |
| macOS | `sysctl -n hw.memsize` and `df -h .` | RAM is returned in bytes; `df` reports disk space |
| Windows host | Check Task Manager and File Explorer; inside WSL still run `free -h`, `df -h .` | WSL resource limits may differ from host resources |

These figures are **reference thresholds for learning and running the demo**, not production sizing specifications. When building a portal with many plugins, a Catalog backend, a database, TechDocs, and integrations, plan for larger resource allocations.

## 4. Checking Node.js and npm

### 4.1. Identifying the Node Version Active in the Terminal

In Linux, macOS, or WSL:

```bash
node --version
npm --version
command -v node
command -v npm
node -p 'process.platform + "/" + process.arch'
```

Example output:

```text
$ node --version
v24.15.0
$ npm --version
11.x.x
$ command -v node
/home/dev/.nvm/versions/node/v24.15.0/bin/node
$ node -p 'process.platform + "/" + process.arch'
linux/x64
```

This is **illustrative output**, not a measurement from the learner's machine. The npm version does not necessarily share the same major number as Node. What must be compared is `node --version` against `engines.node`.

If you see `node: command not found` or `node is not recognized`, Node is not installed or the terminal cannot find the executable in `PATH`. If `command -v node` points to an older version, the version manager may not be activated yet, or `PATH` may be prioritizing a different Node installation.

### 4.2. Using a Node Version Manager

Backstage recommends **nvm** on Unix environments. After installing nvm according to the [official nvm project](https://github.com/nvm-sh/nvm), you can install and switch to the Node 24 line:

```bash
nvm install 24
nvm use 24
node --version
```

Or, if you need the Node 26 line:

```bash
nvm install 26
nvm use 26
node --version
```

Running `nvm install 24` typically fetches the latest release in the 24 line at execution time; you must still verify that the actual version reaches at least **24.15.0**. The same applies to line 26 and the minimum level of **26.13.0**. For a repository that already includes a `.nvmrc`, prioritize checking and using the repository's configuration if it is compatible with `engines.node`.

**Note for Windows:** The nvm commands above apply to Linux/macOS/WSL; `nvm-windows` is a different tool and is not identical to `nvm-sh/nvm`.

### 4.3. Checking the Requirements of an Existing Repository

In the **root directory** of a Backstage repository, inspect the `engines` field (for example):

```bash
node -p 'JSON.stringify(require("./package.json").engines ?? {}, null, 2)'
```

If it returns:

```json
{
  "node": "^24.15.0 || ^26.13.0"
}
```

then the terminal must run one of the matching ranges. If an older app specifies a different range, keep the repository's constraint and review an upgrade plan before changing it. Do not modify `engines.node` on your own just to bypass compatibility checks: changing text does not make dependencies compatible.

## 5. Checking Yarn and Corepack

### 5.1. Role of Corepack

**Corepack** helps a project specify a package manager version so team members and CI use the same Yarn release. Node.js 24 may provide Corepack depending on the distribution; starting with **Node.js 25**, official Node.js releases **no longer bundle Corepack**, so on Node 26 you typically need to install Corepack separately.

Check first:

```bash
corepack --version
yarn --version
command -v corepack
command -v yarn
```

If `corepack: command not found` appears, follow [Yarn's installation documentation](https://yarnpkg.com/getting-started/install):

```bash
npm install -g corepack
corepack enable
```

If Corepack is available but the `yarn` command does not work yet, usually all you need is:

```bash
corepack enable
```

Installing Corepack may require write permissions to the global package directory or an appropriate npm configuration. In corporate environments, use an installation method approved by your administrator.

### 5.2. Checking the Yarn Version Pinned in the Project

For an existing Backstage repository, first inspect `packageManager`:

```bash
node -p 'require("./package.json").packageManager ?? "(not declared)"'
yarn --version
```

A common configuration is:

```json
{
  "packageManager": "yarn@4.4.1"
}
```

`packageManager` tells Corepack which Yarn version to use **inside the repository**. You should not arbitrarily run `yarn set version stable` or install Yarn 1 globally to "fix" a project pinned to Yarn 4, because that operation can change the version and break consistency with the lockfile.

**If you are initializing a new Backstage project** and want to choose the version used in the current guide, after running `corepack enable` and while inside the **project root directory**, you can run:

```bash
yarn set version 4.4.1
yarn --version
```

The `yarn set version` command **modifies project configuration**, usually `packageManager` and sometimes related Yarn files; only use it when authorized to set up or upgrade the package manager. For an existing project, prioritize the pinned version.

### 5.3. Understanding the Difference Between Yarn Inside and Outside a Project

Consider a machine that has `yarn` in `PATH`, where:

- Running `yarn --version` in `~/` outputs `1.22.x`.
- Running it inside a repository with `"packageManager": "yarn@4.4.1"` outputs `4.4.1` when Corepack is properly configured.

This can happen because Corepack selects Yarn per project or because different executables exist in `PATH`. Therefore, the result recorded in your verification log should be **`yarn --version` executed at the exact project root**, alongside `packageManager`.

## 6. Consolidated Pre-Creation Verification Workflow for Backstage

Run these sequentially in a Linux/macOS/WSL terminal. The commands below are primarily for observation and **do not create a Backstage app yet**:

```bash
# (1) Operating system and architecture
uname -s
uname -m

# (2) Active Node.js and npm
node --version
npm --version
command -v node

# (3) Package manager
corepack --version
yarn --version
command -v yarn

# (4) Tools for building and fetching source code
git --version
make --version
cc --version
command -v curl || command -v wget

# (5) Available disk space in the target directory
df -h .
```

If inspecting an **existing repository**, run these additional commands at the project root:

```bash
node -p 'JSON.stringify(require("./package.json").engines ?? {}, null, 2)'
node -p 'require("./package.json").packageManager ?? "(not declared)"'
yarn --version
```

Some commands may fail when a tool is not yet installed: this is a signal to resolve, not a reason to skip verification. In some configurations, Corepack may download Yarn on the first invocation of `yarn --version`, so network connectivity and appropriate cache write permissions are required.

### Sample Verification Table

| Criterion | Example Record | Assessment |
| --- | --- | --- |
| OS | Ubuntu in WSL 2, `uname -s=Linux` | Meets supported platform |
| Node.js | `v24.15.0`, using nvm in WSL | Meets Backstage v1.57.0 requirement |
| npm | `npm --version` runs normally | Ready to execute CLI tools |
| Yarn at project root | `4.4.1` and `packageManager=yarn@4.4.1` | Matches project version |
| Build tools | `git`, `make`, `cc` are executable | Ready for native dependencies |
| Resources | ≥6 GB RAM and ≥20 GB free for demo | Meets learning threshold |

This is only an **example log**, not certification that the learner's machine is compliant. When building a real internal portal, you also need to record Git access policies, network/proxy settings, credentials, Docker, database management system, and permissions for plugin integrations.

## 7. Common Errors and How to Resolve Them

| Symptom | Possible Cause | How to Check or Resolve |
| --- | --- | --- |
| `node: command not found` | Node is not installed or binary is missing from `PATH` | Check `command -v node`; activate nvm and reopen the terminal |
| Node `22.x` or `24.14.x` rejected when creating a v1.57.0 app | Not within `^24.15.0 || ^26.13.0` | Install a Node version in the supported range; re-run `node --version` |
| PowerShell has Node, but Ubuntu/WSL reports missing | Node is installed on the Windows host | Install and verify Node separately inside the WSL distro |
| `corepack: command not found` on Node 26 | Node 26 does not bundle Corepack by default | Run `npm install -g corepack` then `corepack enable` |
| `yarn --version` returns `1.22.x` in a project requiring Yarn 4 | Yarn Classic takes precedence or Corepack is not enabled | Inspect `command -v yarn`, `packageManager`; restore Corepack and verify inside the project |
| `yarn install` fails unexpectedly after changing Yarn | Yarn version differs from lockfile and pinned config | Use the exact `packageManager`; do not change versions arbitrarily |
| Native dependency install fails on `make` or compiler | Missing build toolchain | Install `build-essential` on Debian/Ubuntu or Xcode Command Line Tools on macOS |
| Slow builds or I/O errors on WSL | Source code placed on the Windows filesystem (`/mnt/c/...`) | Consider moving the workspace into a Linux `~/...` directory |
| App creation fails due to insufficient RAM/disk | Actual resources below demo requirements | Run `free -h`, `df -h .`; free up or allocate more resources |

Not every `yarn install` error is caused by versions: proxy issues, TLS certificates, registry errors, DNS, or package access permissions are also very common in enterprise environments. Only move on to checking connectivity and dependency configuration after confirming that Node, Yarn, and the OS are valid.

## 8. Applied Example for DEVOPS_BACKSTAGE

The platform team wants to initialize `developer-portal` to bring together Software Catalog, owner metadata, Software Templates, TechDocs, and DevOps plugins. Before creating the repository:

1. A team member on Windows opens Ubuntu in WSL 2; a team member on macOS opens Terminal. Both record `uname -s`, machine architecture, and toolchain versions.
2. Both select Node `24.x` with a minimum version of `24.15.0` per Backstage v1.57.0 app requirements and verify `node --version`.
3. The team confirms Yarn `4.4.1` on the new project and pins `packageManager` so CI and developers do not accidentally use Yarn 1 or a different Yarn release.
4. The team creates the portal using the CLI and then adds Catalog metadata, Templates, TechDocs, and plugin integrations in subsequent sections. CI and Docker images are configured with the same valid Node range.
5. When upgrading Backstage in the future, the team reviews release notes, `engines.node`, and the repository's `packageManager`, then updates developer machines, CI, and runtime according to the same plan.

Thanks to upfront checks, version mismatches are caught before the team has to debug plugins, backend APIs, TechDocs pipelines, or Kubernetes integrations. This is an **environment preparation** step, not yet identity configuration, authorization, or secure portal deployment.

## 9. Self-Check Exercises

**Scenario A:** A Linux machine has Node `v24.14.0`, Yarn `4.4.1`, Git, and full build tools. The goal is to create a Backstage v1.57.0 app.

- Which version needs to be changed first?
- What command do you run to confirm after switching versions?

**Scenario B:** In PowerShell, `node -v` outputs `v26.13.0`, but inside Ubuntu/WSL, `node: command not found` appears.

- Can you proceed to create Backstage in the Ubuntu terminal right away?
- In which environment must Node be installed and verified?

**Scenario C:** The repository's `package.json` specifies `"packageManager": "yarn@4.4.1"`, but `yarn --version` at the root returns `1.22.22`.

- What configuration needs to be inspected?
- Why should you not immediately run `yarn set version stable` to fix it?

**Suggested Answers:** In A, upgrade Node to ≥24.15.0 in line 24 or ≥26.13.0 in line 26 and verify with `node --version`. In B, Node must be installed inside WSL because Node on the Windows host is insufficient. In C, inspect `PATH`/Corepack and `packageManager`, then use the Yarn version pinned by the repository; the `stable` command can alter the project's version and configuration.

## Official Documentation

- [Backstage – Standalone Installation / Prerequisites](https://backstage.io/docs/getting-started/)
- [Backstage – Release and Versioning Policy](https://backstage.io/docs/overview/versioning-policy/)
- [Backstage v1.57.0 – Supported Node.js versions](https://backstage.io/docs/releases/v1.57.0/)
- [Yarn – Installation and Corepack](https://yarnpkg.com/getting-started/install)
- [Yarn – Corepack](https://yarnpkg.com/corepack)
- [Node.js v25.0.0 – Corepack packaging change](https://nodejs.org/en/blog/release/v25.0.0)
- [Microsoft – Install WSL](https://learn.microsoft.com/windows/wsl/install)
- [nvm-sh – Node Version Manager](https://github.com/nvm-sh/nvm)
