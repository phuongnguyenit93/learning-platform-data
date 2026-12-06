# Installing Dependencies and Launching the Development Environment

> **Module:** `DEVOPS_BACKSTAGE`  
> **Chapter:** Getting Started  
> **Lesson:** Installing Dependencies and Launching the Development Environment  
> **Scope:** A Backstage application used to build an Internal Developer Portal combining Software Catalog, ownership metadata, Software Templates, and TechDocs; preparing for plugin development, DevOps tool integrations, identity management, and secure portal deployment.

## Objectives and Expected Outcomes

After this lesson, learners will be able to:

1. Identify the exact Node.js, Yarn, Git, and OS environment required for **a specific Backstage repository**.
2. Distinguish between **creating a Backstage app for the first time** and **reinstalling dependencies for an existing repository**.
3. Read Yarn workspaces structure and use the lockfile for reproducible dependency installation.
4. Configure frontend/backend addresses for a development machine, start with `yarn start`, and inspect logs from both processes.
5. Recognize components that work out of the box in a demo environment versus features requiring further integration (Git-backed Catalog sources, Software Templates, TechDocs, SSO).
6. Diagnose common errors: wrong Node/Yarn versions, missing packages, lockfile errors, occupied ports, unreachable backend, missing config, or invalid credentials.

**Practical Output:** Access the Backstage UI at `http://localhost:3000`, verify the backend running at `http://localhost:7007` in the sample configuration, observe plugin initialization logs, and produce a repeatable setup checklist. These addresses/ports are **default values in the guide**, not immutable constraints across every project.

## 1. Understanding What Runs on a Development Machine

A Backstage app initialized from the official template is typically a **Yarn monorepo**, consisting of a React/TypeScript frontend and a Node.js/TypeScript backend. The backend serves APIs, runs plugins/modules, reads configuration, and communicates with external systems. In the standalone demo, the database is typically **in-memory SQLite** for convenient experimentation; data may be lost when stopping and restarting the application.

~~~mermaid
flowchart TD
    Repo["Backstage Repository<br/>package.json + yarn.lock"] --> Yarn["Yarn install<br/>workspace dependencies"]
    Yarn --> Start["yarn start"]
    Start --> Front["React/TypeScript Frontend<br/>localhost:3000"]
    Start --> Back["Node.js/TypeScript Backend<br/>localhost:7007"]
    Front -->|"HTTP/API request"| Back
    Back --> Db[("In-memory SQLite<br/>for sample environment")]
    Back -. "When integration configured" .-> Git["GitHub/GitLab<br/>Catalog and Templates"]
    Back -. "When plugin configured" .-> DevOps["CI/CD, cloud, Kubernetes,<br/>observability, TechDocs"]
~~~

Two scenarios are commonly confused:

- **Creating new:** `npx @backstage/create-app@latest` generates the repository and typically runs dependency installation steps during creation.
- **Using an existing repository:** clone/checkout source code, check version constraints, and run `yarn install --immutable` to install the exact dependencies locked in `yarn.lock`.

You do not need to install PostgreSQL, enterprise SSO, or Kubernetes immediately just to view the standalone demo. Those components enter when moving from a lab to a production-like environment or real integrations.

## 2. Preparing the Environment and Checking Versions

### 2.1. Essential Tools

| Tool | Purpose | How to Check |
| --- | --- | --- |
| Git | Fetch source code, inspect branches and changes | `git --version` |
| Node.js | Run frontend, backend, and Backstage CLI toolchains | `node --version` |
| npm/npx | Execute the app creation CLI if initializing from scratch | `npm --version`, `npx --version` |
| Corepack | Manage Yarn per project-declared version, if present in the Node environment | `corepack --version` |
| Yarn | Install dependencies, execute scripts, and manage workspaces | `yarn --version` |
| Browser | Open the portal to verify functionality | Visit `http://localhost:3000` |
| Docker | **Optional** in this lesson; useful for databases and integrations in later lessons | `docker --version` |

Current Backstage standalone documentation specifies **Node.js 24 or 26** as recommended versions for the new app creation flow and mentions Yarn 4.4.1 as of when that guide was updated. This is only a **reference benchmark for new templates**. For an existing repository, prioritize the `engines` and `packageManager` fields in `package.json`, the `.yarnrc.yml` file, and project version policies. Do not arbitrarily upgrade runtime versions or lockfiles in the middle of an installation task.

Example checks in a Bash/zsh terminal (macOS, Linux, or WSL):

~~~bash
git --version
node --version
npm --version
corepack --version
yarn --version
~~~

If a command is not found, install that tool per your OS documentation, then **reopen the terminal** and check again. When Corepack is absent, install/restore Corepack following the official guide for your Node version; do not assume every newer Node release bundles it.

**Windows Note:** Some dependencies require native build tools and Unix command tooling. When developing on Windows, prepare **WSL2 + a supported Linux distribution** to minimize environment discrepancies; place source code on the WSL Linux filesystem for more reliable file watching and package installation. You can use VS Code Remote WSL or an IDE with WSL integration. On macOS, command-line build tools are needed for native dependencies; on Linux, appropriate compilers/toolchains are needed when packages require them.

### 2.2. Disk Space, Network, and Ports

Downloading packages and compiling TypeScript/Rspack can consume substantial RAM, disk space, and require reliable connectivity to registries. If working behind a corporate proxy, prepare the organization-provided proxy/CA configuration. **Do not disable TLS certificate verification** to bypass network errors.

Verify connectivity to the registry/package host before assuming dependencies are broken; if the network is restricted, coordinate with the registry or proxy administrator. Ports `3000` and `7007` in the examples must not be occupied by other processes, or they must be changed consistently in configuration.

## 3. Identifying the Right Working Directory and Yarn Workspaces

Here is a common simplified layout of an application created by the Backstage CLI:

~~~text
my-backstage-app/
├── package.json               # scripts, workspaces, packageManager/engines
├── yarn.lock                  # resolved dependency versions
├── .yarnrc.yml                # Yarn configuration
├── .yarn/                     # Yarn management artifacts when used by the project
├── app-config.yaml            # shared Backstage configuration
├── app-config.local.yaml      # optional local override; typically gitignored
├── catalog-info.yaml          # metadata describing the app in Catalog
└── packages/
    ├── app/                   # React + TypeScript frontend
    └── backend/               # Node.js + TypeScript backend
~~~

Names and layouts may differ in organizational repositories. The key rule is to run install and start commands **from the root containing `package.json` and `yarn.lock`**, unless project scripts instruct otherwise.

These three files play distinct roles:

- `package.json` declares dependencies, scripts, and runtime/package manager constraints.
- `yarn.lock` locks the resolved version tree so developer machines and CI receive identical inputs.
- `.yarnrc.yml` controls Yarn behavior such as linker, registry, and cache; do not edit it arbitrarily to fix installation errors whose root cause is unknown.

A **Yarn workspace** is a member package of the monorepo. Install frontend plugins into the frontend workspace and backend dependencies into the backend workspace per plugin documentation; do not put all plugins into root dependencies merely because you are running commands from the root.

In a valid repository, you can inspect:

~~~bash
yarn workspaces list
yarn why @backstage/core-plugin-api
~~~

`yarn why` helps check through which paths a package is depended upon. Workspace names and commands may vary by Yarn version, so cross-check against the actual configuration.

## 4. Installing Dependencies Properly

### 4.1. Branch A — Creating a New Backstage Application

Follow this branch only when **no app exists yet** and you want to create your own lab. From the parent directory intended to hold the project, run:

~~~bash
npx @backstage/create-app@latest
~~~

The CLI prompts for an app name. For example, enter `my-backstage-app`, and the tool creates that directory and generates source code, dependencies, configuration, and some demo content. Per the official guide, the wizard also installs dependencies and generates TypeScript types during creation. Once complete:

~~~bash
cd my-backstage-app
yarn start
~~~

If the project was generated with a pinned Yarn version, **do not run** `yarn set version` with a different number simply because your machine has a newer Yarn. For setting up an environment from scratch, official documentation may instruct running `corepack enable`; verify the Yarn version the template actually requires before applying it.

**Why not run `npm install` inside the newly created app directory?** The template app uses Yarn workspaces and a Yarn lockfile. Mixing package managers can create a second lockfile, alter the dependency tree, and diverge from CI.

### 4.2. Branch B — Installing Dependencies for an Existing Repository

This is the typical branch when joining development of an internal portal already initialized by the Platform team.

~~~bash
# Stand at the root of the checked-out Backstage repository.
git status
node --version
yarn --version

# If the environment requires enabling Corepack, follow project guidelines:
corepack enable

# Install the exact dependencies locked in yarn.lock.
yarn install --immutable
~~~

Meaning of each step:

1. `git status` confirms you are in the right repository and shows whether the working tree has changes.
2. Check `node --version`/`yarn --version` against repository constraints; the machine's global versions may differ from project requirements.
3. `corepack enable` can activate shims to select the exact Yarn per project config; use it only when Corepack is available and appropriate for the environment.
4. `yarn install --immutable` prevents installation from modifying `yarn.lock`. If the manifest and lockfile are inconsistent, the command stops so developers can resolve the cause.

When you **intentionally add or upgrade packages**, use `yarn add`/`yarn up` per Yarn documentation and the relevant workspace, allowing deliberate lockfile updates; then review and commit both the affected `package.json` and `yarn.lock`. `--immutable` is ideal for verifying reproducibility from the existing lockfile, especially in CI.

Depending on the situation, check the source code after installation:

~~~bash
yarn tsc
~~~

This is a type generation/checking step commonly included in template-generated Backstage apps. Run `yarn lint` or `yarn test` **if the repository declares matching scripts** and the task calls for them; do not assume every repository shares the same script set.

### 4.3. Plugin Dependencies vs. Application Dependencies

| Scenario | Where to Inspect and Install | Reason |
| --- | --- | --- |
| Adding Catalog UI or a frontend plugin | Frontend workspace, typically `packages/app`, and relevant plugin packages | React/UI needs frontend-compatible dependencies |
| Adding a backend module calling Git/CI/CD | Backend workspace, typically `packages/backend` | Credentials and external connections are managed server-side |
| Creating a custom plugin | `plugins/<plugin-name>` workspace or dedicated repository package | Plugins have independent lifecycles and dependencies |
| Installing a shared library | Purpose-appropriate shared package | Avoids duplicated logic; reduces circular dependencies |
| Updating Backstage packages | Follow upgrade plan and official tooling | Backstage packages generally must remain version-aligned |

Guides for installing a backend module sometimes show syntax like `yarn --cwd packages/backend add <package-name>`; this is **illustrative syntax**—replace the placeholder with the real package name and verify compatibility before running. Installing a dependency **does not automatically register the plugin** in the frontend/backend: you still need to perform configuration/registration steps matching your Backstage version.

## 5. Configuring the Local Environment

### 5.1. Role of Configuration Files

Backstage reads YAML configuration. In a typical setup:

- `app-config.yaml` holds baseline config: portal title, frontend URL, backend URL, catalog/integrations when declared.
- `app-config.local.yaml` provides overrides for the development machine; CLI-generated apps usually include it in `.gitignore`. Best practice is not to commit private information from local files.
- Other sources can be specified via `--config` or environment variables. When using `--config`, verify how to pass **both** the base file and override files per documentation, as default files might no longer auto-load.

Example core localhost configuration:

~~~yaml
app:
  title: Developer Portal Lab
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen: 0.0.0.0:7007

organization:
  name: Platform Engineering Lab
~~~

This is an **illustrative configuration example**, not an instruction to replace the entire `app-config.yaml`: the template-generated file also contains plugin, auth, Catalog, and other settings. Overwriting the whole file can break the app due to missing required keys.

Example of a safe override in `app-config.local.yaml`:

~~~yaml
app:
  title: Developer Portal - Local Lab
~~~

Because YAML is structurally merged, this example only overrides the title while preserving the rest of the base configuration. You can change the title to confirm the app is actively reading the override; changing startup settings usually requires restarting the process.

### 5.2. Environment Variables and Secrets

Backstage supports referencing environment variables via `${VARIABLE_NAME}` syntax or the `$env` key. For example, a Git provider integration is **added only when needed** and when a token has been supplied to the backend process:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Here `GITHUB_TOKEN` is a **variable name**, not a secret value. Never store real tokens in exercises, version-controlled YAML, screenshots, logs, or React code. If the variable is unset, the config value may be absent and the corresponding plugin will not operate. Use your environment's secret mechanisms to inject variables at startup.

Distinguish clearly:

- **Owner metadata** in the Software Catalog identifies the team responsible for a service; it does **not** automatically grant permissions.
- **Authentication** identifies the user; **authorization** decides what they are allowed to access or execute.
- The **Guest** auth provider may be convenient for development, but is strictly for development environments; proper SSO and policies must be configured before real deployment.

For a demo configuration, GitHub/GitLab or SSO integration is not required right away. Get the default build running cleanly first, then add integrations one by one to separate basic setup issues from integration errors.

### 5.3. Frontend and Backend Addresses Must Align

On a typical development machine:

| Component | Default Address | What to Verify |
| --- | --- | --- |
| Frontend | `http://localhost:3000` | Backstage page loads without bundle errors |
| Backend | `http://localhost:7007` | Process opens port, plugins initialize; APIs enforce valid auth |
| Catalog in app | `Catalog` UI | Displays demo entities or an explained empty state |
| Demo SQLite | Inside backend process | Backend accesses database cleanly on startup |

When running inside WSL, containers, VMs, or remote machines, `localhost` resolves relative to **where the browser and process actually run**. Port forwarding or adjusting base URL/host binding may be required. Never expose the backend to a public network without proper authentication, authorization, and protective layers.

## 6. Starting Backstage in Development Mode

From the repository root containing the corresponding script:

~~~bash
yarn start
~~~

In the current standalone template, this command launches **both frontend and backend processes** in the same terminal window, with logs possibly prefixed `[0]`/`[1]`. Wait for module loading, frontend compilation, and backend plugin initialization to complete. Common log lines look like:

~~~text
[0] ... Rspack compiled successfully
[1] ... backend ... plugin initialization ...
~~~

These are **illustrative log formats**; actual logs vary by version and installed plugins. In some older templates, the frontend may use webpack with different messages; what matters is that builds succeed and both frontend and backend remain running.

Open a browser:

~~~text
http://localhost:3000
~~~

The Backstage interface will display demo information; if the browser does not open automatically, enter the URL manually. In many templates:

- **Frontend** serves the React app and refreshes automatically on code saves via dev server/hot reload.
- **Backend** runs Node.js, initializes plugins, and typically restarts automatically when backend code changes are detected.
- **In-memory SQLite** supports the demo but is not durable storage; stopping and restarting may discard test data.

To stop the app, focus the terminal running `yarn start` and press **Ctrl+C**. Do not delete dependencies, lockfiles, or caches just to stop the app.

### 6.1. Observable Verification Steps

Perform these in order:

1. **Terminal:** No fatal errors; frontend builds cleanly; backend logs plugin initialization and listens on the configured address/port.
2. **Browser:** `http://localhost:3000` loads; open Developer Tools → Console to spot JavaScript errors, and Network to inspect failing requests.
3. **App → backend flow:** Interact with a page that queries the backend, such as Catalog; observe corresponding requests in Network and backend logs.
4. **Sample features:** Inspect the Catalog menu or template-included features. Software Templates, TechDocs, and Git provider integrations may require additional configuration, permissions, and real data sources.
5. **Quick edit responsiveness:** Change a non-sensitive value in `app-config.local.yaml` or sample UI text if you have lab edit access, then confirm it takes effect per reload/restart behavior.

You can check that the frontend returns an HTTP response from another terminal:

~~~bash
curl -I http://localhost:3000
~~~

Depending on serving setup, you may receive `200` or a valid redirect code. For the backend, **do not run `curl http://localhost:7007/` and conclude there is an error if it returns 404**: the root path may not have a registered route. To assess backend health, use a health/API endpoint declared by **the project itself** or inspect plugin initialization status with appropriate authentication.

### 6.2. Recognizing Reload and Config Signals

When modifying a React component, the dev server typically rebuilds the frontend. When modifying backend code, the backend process may restart. However, when changing environment variables or startup-loaded configuration, you should **stop and restart** to ensure the new configuration takes effect. Errors persisting after hot reload do not mean dependencies are corrupted.

## 7. Repeatable Daily Workflow

A safe and reproducible development cycle:

~~~mermaid
flowchart TD
  A["Check out correct branch"] --> B["Verify Node/Yarn per repo"]
  B --> C["yarn install --immutable<br/>if uninitialized or lockfile changed"]
  C --> D["yarn start"]
  D --> E["Check frontend, backend, and logs"]
  E --> F["Make small-scope code/config edits"]
  F --> G["Hot reload or restart as appropriate"]
  G --> H["Verify features and errors"]
  H --> I["Review diff / run project checks"]
  I --> J["Commit/PR for review"]
~~~

Re-running `yarn install` after every TypeScript/React edit is unnecessary if dependencies have not changed. Conversely, after checking out a branch with changes to `package.json` or `yarn.lock`, reinstall dependencies to match the new lockfile.

When a teammate hits an irreproducible issue, gather minimal diagnostic facts: Node/Yarn versions, branch/commit, lockfile changes, script executed, the first error snippet in logs, and OS. Do not post full config files containing secrets or raw logs containing tokens onto public tickets.

## 8. Common Errors and Systematic Troubleshooting

| Symptom | Common Cause | Check and Resolution |
| --- | --- | --- |
| `node`/`yarn` not recognized | Not installed or `PATH` not updated | Check versions, Corepack, open a new terminal; install exact project-required version |
| `Unsupported engine` / `EBADENGINE` | Node version outside supported range | Compare `package.json`, Backstage requirements, and toolchain; select supported version |
| `yarn install --immutable` fails | `package.json` and `yarn.lock` mismatch, or lockfile altered | Check `git diff` and resolver errors; fix manifest/lockfile via review workflow |
| Package download fails, timeout, TLS error | Registry/proxy/CA/network failure | Check org registry/CA connectivity and settings; never bypass TLS verification |
| Native addon fails to compile | Missing compiler/toolchain or Node ABI mismatch | Check Node, OS, and package requirements; install required build tools |
| Frontend reports `EADDRINUSE`/port in use | Another dev server occupies port `3000` | Identify the process holding the port; stop the right process or change ports consistently |
| Backend reports `EADDRINUSE` | Port `7007` is in use | Inspect process/port and listen config; avoid killing unrelated processes |
| Page loads but API fails | Backend not running, wrong URL, missing proxy/route | Check backend logs, `backend.baseUrl`, and browser Network tab |
| HTTP 401/403 in Catalog or integration | Not signed in, missing token, or unauthorized | Check auth provider, identity mapping, policies, and integration permissions; never bypass auth |
| `ECONNREFUSED`/timeout from backend | External service, database, or DNS unreachable | Check host, port, network, config; inspect initial connection error logs |
| Backend plugin initialization fails | Missing required config, incompatible package/module | Read plugin name in stack/log; compare package and config schema |
| UI loads but Catalog is empty | No entity sources or locations failed ingestion | Check Catalog config, metadata sources, access permissions, and ingestion status |
| TechDocs reports no documentation | Docs source, generator/publisher, or entity annotation unconfigured | Verify `docs as code` chain per environment TechDocs guide |
| Software Templates fail to create repo | Action/provider unconfigured or credential lacks permission | Check action, provider integration, permission policy, and backend logs |
| Config changed but UI unchanged | Override file not loaded or config read only at startup | Verify config load order and restart the app |
| Restart loses demo data | In-memory SQLite is non-persistent | Understand demo limitation; switch to a persistent DB when lessons/deployment require |

### 8.1. Checking Ports and Processes

On Linux/WSL:

~~~bash
ss -ltn
~~~

On macOS, you can use:

~~~bash
lsof -nP -iTCP:3000 -sTCP:LISTEN
lsof -nP -iTCP:7007 -sTCP:LISTEN
~~~

On Windows PowerShell, you can use:

~~~powershell
Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 7007 -ErrorAction SilentlyContinue
~~~

Only terminate a process once you confirm it belongs to your Backstage run. Do not run commands that kill all Node processes on a machine running multiple development services.

### 8.2. Checking Dependency State

Before clearing caches or reinstalling everything, narrow down the cause:

~~~bash
git status
git diff -- package.json yarn.lock
yarn --version
yarn workspaces list
yarn tsc
~~~

`git diff` reveals unintended edits in manifests/lockfiles; `yarn workspaces list` shows which packages Yarn sees; `yarn tsc` can reveal type errors. When a dependency reports a version mismatch, read the exact error line before deciding to upgrade or reinstall. Avoid wiping `node_modules`, `.yarn`, or the lockfile indiscriminately, as that can hide the cause and corrupt your working tree.

### 8.3. Classifying Errors by Layer

A quick diagnostic breakdown:

- **Before `yarn install` completes:** usually related to runtime, registry, lockfile, package manager, or native dependencies.
- **After install but before the server is ready:** usually related to TypeScript/bundler, configuration, plugins/modules, database, or ports.
- **Page loads but features fail:** usually related to APIs, permissions, integration tokens, Catalog locations, or Docs/Templates pipelines.
- **Fails only when accessed from another machine:** usually related to network namespaces, base URLs, host binding, reverse proxy, or TLS.

Always investigate starting from the **first error message** and source configuration rather than changing multiple settings simultaneously, which makes results hard to evaluate.

## 9. Hands-On Lab: Building a Verifiable Backstage Lab

**Context:** The Platform team is preparing to develop the DEVOPS_BACKSTAGE portal. You either receive an existing Backstage repository or want to stand up a new lab to inspect how Catalog, Software Templates, and TechDocs operate.

### 9.1. Scenario A: Taking Over an Existing Repository

1. Check out an appropriate working branch and locate the root containing `package.json`, `yarn.lock`, and `packages/`.
2. Read Node/Yarn constraints from config files and run version checks.
3. Run `yarn install --immutable`. Confirm completion logs without modifying `yarn.lock`.
4. Run `yarn tsc` if the script exists in the project. Fix environment-related errors before editing business code.
5. Create `app-config.local.yaml` with a non-sensitive title override while preserving required keys from the base config.
6. Run `yarn start`, open `http://localhost:3000`, verify the configured backend, and inspect basic Catalog features.
7. Stop with Ctrl+C, start again, and note the difference between in-memory data and file-stored configuration.
8. Write a brief reproduction guide: tool versions, commands used, URLs, any errors encountered, and fixes.

### 9.2. Scenario B: Creating a New App for Learning

1. Prepare Node/Yarn according to the official Backstage app creation guide.
2. Run `npx @backstage/create-app@latest` in the parent directory; name the lab and wait for the wizard to finish.
3. Change into the app directory, inspect workspace structure, and distinguish `packages/app` from `packages/backend`.
4. Run `yarn start` and check the demo pages and backend logs.
5. Try changing the portal title using local configuration and verify the result.
6. List integrations **not yet present** in the demo app—such as a real Git organization, SSO provider, TechDocs publisher, or CI/CD provider; describe the required secret sources and permissions before connecting them.

### 9.3. Evaluation Criteria

| Criterion | Completed When |
| --- | --- |
| Environment | Can explain why the Node/Yarn versions were chosen and prove active running versions |
| Dependencies | Installation succeeds matching the lockfile without creating a second lockfile |
| Startup | Frontend/backend logs present, UI accessible, and at least one relevant API interaction verified |
| Configuration | Safe local override present without committing secrets |
| Local operations | Properly stops/restarts app and explains in-memory SQLite limits |
| Diagnostics | Distinguishes port, dependency, backend, authentication, and integration errors |
| Portal alignment | Identifies where Catalog, Software Templates, TechDocs, and plugins will be configured/integrated |

**Extension Exercise:** Hypothesize what happens if the backend fails to run while the frontend still compiles cleanly. Based on the diagram in Section 1, explain why the UI can load yet Catalog data fails to appear; confirm using backend logs and the Network tab. No production SSO or real tokens are needed to complete this exercise.

## 10. Checklist Before Moving to Plugin Development Lessons

- [ ] I know whether this is an **existing** app or a **newly created** app, and always run commands from the right root.
- [ ] I checked Node/Yarn versions against `package.json`, `packageManager`, `engines`, and Yarn config if present.
- [ ] I understand the purpose of `yarn.lock` and why `yarn install --immutable` is used.
- [ ] I identified the frontend workspace, backend workspace, and know how to inspect dependencies.
- [ ] I can run `yarn start` and recognize frontend and backend logs.
- [ ] I opened the local portal and observed a UI → backend request.
- [ ] I understand how `app-config.yaml` and `app-config.local.yaml` are used.
- [ ] I understand why Git, CI/CD, and SSO tokens must stay server-side or in secure secret stores.
- [ ] I can distinguish the standalone demo/in-memory SQLite from production/PostgreSQL architecture.
- [ ] I understand remaining steps required to enable enterprise Catalog, Software Templates, TechDocs, and integration plugins.
- [ ] I can diagnose basic errors via logs, Network, tool versions, and port status.
- [ ] I can provide teammates with reproducible steps sufficient to set up the same environment.

Completing these items prepares learners to move into plugin development, DevOps system integrations, and identity management on a local platform whose behavior is well understood, rather than wasting time confusing tooling issues with business logic bugs.

## References

1. [Backstage — Standalone Installation](https://backstage.io/docs/getting-started/): environment requirements, app creation, structure, and `yarn start`.
2. [Backstage — Local development](https://backstage.io/docs/golden-path/create-app/local-development/): two processes, frontend/backend, default ports, reload, and SQLite.
3. [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): `app-config.yaml`, overrides, environment config, and secrets.
4. [Backstage — Static Configuration](https://backstage.io/docs/conf/): multi-environment configuration loading rules.
5. [Backstage — Guest Authentication Provider](https://backstage.io/docs/auth/guest/provider/): limitations of guest auth in development.
6. [Backstage — Building a Docker image](https://backstage.io/docs/deployment/docker/): building dependencies, type definitions, and runtime for containerization next steps.
7. [Yarn CLI Reference](https://yarnpkg.com/cli) and [Node.js documentation](https://nodejs.org/en/learn): installing dependencies and managing toolchains.

> **Application Reminder:** Backstage guides and templates can change across releases. Before running commands that affect your team's dependencies or project configuration, always cross-check pinned versions, actual scripts, and documentation matching the repository in use.
