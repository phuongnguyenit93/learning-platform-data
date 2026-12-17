# Choosing a Runner by Operating System, Docker, or Shell in Bitbucket Cloud

> **Chapter:** Runner  
> **Module:** `COLLABORATION_BITBUCKET` — organizing collaboration on Bitbucket with workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls.  
> **Scope:** Choosing execution environments for **Bitbucket Pipelines on Bitbucket Cloud**: Cloud-hosted Linux Docker, self-hosted Linux Docker, Linux Shell, Windows, and macOS. Linux Docker ARM64 is covered separately due to architecture and support status differences. Workspace names, repositories, runner labels, and servers in examples are illustrative.

A team develops three components: a Java service requiring testing with a PostgreSQL container, a .NET application requiring Windows tools, and an iOS application requiring Xcode on macOS. If every pipeline runs on the default Linux Docker runner, tests that only need Linux containers may work, but building the iOS app with Xcode or testing Windows-specific APIs will fail to meet requirements. Conversely, putting all workloads onto a self-managed Windows machine can sacrifice container isolation, increase operational overhead, and create risks of untrusted pull request code accessing internal infrastructure.

**A runner** is the actual environment in which a Bitbucket Pipelines **step** runs. **Choosing a runner is a decision about operating system, Docker capability, toolchain, networking, security, resources, and operational ownership**—not merely picking the fastest machine.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Bitbucket Cloud's orchestration role from the step execution environment: **Cloud-hosted runner** or **self-hosted runner**.
2. Compare Linux Docker, Linux Shell, Windows, and macOS in terms of execution environment, isolation, Docker services/Pipes, networking, resources, and risks.
3. Select a runner from real toolchain needs: Node/Java/Python, Docker integration tests, .NET Windows, or Xcode.
4. Explain why `image` in YAML **does not turn Linux Shell/Windows/macOS into a container**, and why Linux Docker supports a different feature set.
5. Use `runs-on` with platform labels `self.hosted`, `linux`, `linux.shell`, `windows`, and `macos`; know how to use custom labels.
6. Distinguish **repository runners** and **workspace runners**, and understand matching behavior during step scheduling.
7. Author safe YAML examples for Cloud Linux Docker and each self-hosted runner type.
8. Identify scenarios where no runner is online, labels are missing, runners are busy, the OS is wrong, or features are unsupported.
9. Assess the impact of self-hosted runners on secrets, internal networks, leftover files, build minutes, and server costs.
10. Build a runner selection matrix verifiable in a sandbox rather than relying on guesswork.

**Prerequisites:** Familiarity with Git and `bitbucket-pipelines.yml` structure; permission to view Pipelines in Bitbucket Cloud. Registering a self-hosted runner requires appropriate repository/workspace admin rights and a test machine meeting platform prerequisites. This lesson covers educational procedures only; do not install services or change firewalls on production machines.

## 2. Architecture Diagram: Bitbucket Orchestrates, Runners Execute

```text
Git push / Pull request / Tag / Manual trigger
                      │
                      ▼
               Bitbucket Cloud
        ┌─────────────────────────────┐
        │ Read bitbucket-pipelines.yml│
        │ Select pipeline + step      │
        │ Inspect runs-on + labels    │
        │ Schedule / report status    │
        └─────────────┬───────────────┘
                      │
         ┌────────────┴─────────────────────┐
         ▼                                  ▼
  No runs-on                            Has runs-on:
  selecting self-hosted                 self.hosted + labels
         │                                  │
         ▼                       ┌──────────┼──────────┐
  Cloud-hosted Linux             ▼          ▼          ▼
  Docker/container           Linux Docker  Shell    Windows/macOS
         │                       │          │          │
         └───────────────────────┴──────────┴──────────┘
                                 │
                                 ▼
                    Script / tests / build / artifact
                                 │
                                 ▼
                         Build status + logs
                                 │
                                 ▼
                      PR review / merge checks
```

Bitbucket Cloud receives events, selects the pipeline, and manages the run; **the runner** executes commands. A successful run is only **CI evidence**. It does not grant merge rights, replace reviewers, or guarantee code security.

### 2.1. From `pipeline` to `step`

| Concept | Role |
| --- | --- |
| Repository | Contains code and `bitbucket-pipelines.yml` |
| Pipeline run | An execution tied to a commit/ref and trigger condition |
| Step | Unit of work with its own script, image/runner, and status |
| Cloud-hosted execution | Infrastructure provided by Atlassian to run the step |
| Self-hosted runner | Agent/infrastructure operated by the organization that accepts steps matching labels |
| `runs-on` | Declares the runner labels required by the step |
| Platform label | Identifies environment type: `linux`, `linux.shell`, `windows`, `macos` |
| Custom label | Further selects a runner group with specific traits, e.g., `ci.internal` |

**Do not confuse a runner with a webhook:** webhooks send HTTP notifications to external systems; a runner is where Bitbucket Pipelines executes build/test/deploy steps.

### 2.2. Selection Is Per Step, Not Repo-Wide

A single pipeline can mix steps across multiple environments:

```text
Step A: Cloud Linux Docker       → check source
Step B: Self-hosted Windows      → build Windows app
Step C: Self-hosted macOS        → build Apple component
Step D: Cloud Linux Docker       → aggregate results
```

When mixing platforms, ensure artifacts, permissions, and shell syntax fit each step. **Never assume a runner's filesystem or environment variables persist onto another runner.**

## 3. Selection Table of Main Runner Groups

| Option | Execution OS | How step runs | Docker services/Pipes | Strengths | Things to watch |
| --- | --- | --- | --- | --- | --- |
| **Cloud-hosted Linux Docker** | Linux | Container managed by Atlassian | Yes, within product limits | Fast start, minimal ops | Build minutes, no automatic internal network access |
| **Self-hosted Linux Docker** | Linux host | Build inside Docker containers on self-managed host | Yes | Combines container isolation with private infra | Must manage Docker/host/security |
| **Self-hosted Linux Shell** | Linux host | Bash scripts on host | Corresponding container/Pipes features unsupported | Uses pre-installed host toolchains/devices | Side effects may persist; weaker isolation |
| **Self-hosted Windows** | Windows host | PowerShell scripts on host | No Pipelines service containers/Pipes | Build/test with Windows-native tools | PowerShell, host permissions, state cleanup |
| **Self-hosted macOS** | macOS host | Bash scripts on host | No Pipelines service containers/Pipes | Xcode, Apple SDKs, macOS/iOS apps | Requires Mac hardware, toolchain and signing maintenance |
| **Linux Docker ARM64** | Linux/ARM64 | Docker ARM64; separate support status | Per corresponding support | Build/test ARM binaries | Multi-arch images, platform label, beta status |

Atlassian's **Bitbucket Runners Comparison** documentation lists Linux Docker ARM64 as a **Beta** option at the time of writing. Before using it for critical releases, check current support status, image compatibility, and plan terms.

### 3.1. When to Choose Cloud First?

**Prefer Cloud-hosted Linux Docker** if:

- Commands run cleanly in Linux containers.
- No private resources or internal network access are needed.
- There is no Windows/macOS/Xcode requirement.
- The organization wants to minimize runner host administration overhead.
- Common Pipelines Pipes, services, and images are used.
- Build minutes and resource limits meet project demands.

This is a common starting point for Node.js, Python, and Java unit tests as well as certain container-based integration tests.

### 3.2. When to Consider Self-Hosted?

You should only take on self-hosted operational costs when there is a clear need:

- Toolchains depend on a specific host OS, SDK version, or specialized hardware.
- Builds require network connectivity to internal systems unreachable from Cloud.
- Self-managed Linux Docker is needed with custom resources or environments.
- You want direct control over infrastructure, runner scheduling, OS, and logging.
- High CI volume makes total cost favorable after accounting for machines, maintenance, power, storage, labor, and security.

**Self-hosted is not inherently faster, cheaper overall, or safer than Cloud-hosted.** Decide based on measured requirements.

## 4. Runner Selection Decision Tree

```text
Start: what tools does the step need to run?
               │
               ▼
Does it require real macOS/Xcode/Apple SDK?
       ├── Yes ──► self-hosted macOS
       └── No
               │
               ▼
Does it require Windows-only APIs/toolchains?
       ├── Yes ──► self-hosted Windows
       └── No
               │
               ▼
Must it run directly on a Linux host,
use host-attached hardware, or uncontainerizable tools?
       ├── Yes ──► self-hosted Linux Shell
       └── No
               │
               ▼
Does it need Docker containers/services/Pipes?
       ├── Yes ──► Cloud Linux Docker or
       │           self-hosted Linux Docker
       └── No → Linux Docker can still be used
               │
               ▼
Does it require internal network/private resources?
       ├── Yes ──► self-hosted matching trust boundary
       └── No ──► Cloud-hosted Linux Docker
               │
               ▼
Needs native ARM64?
       └── Yes ──► verify Linux Docker ARM64,
                   runner/image compatibility, and Beta status
```

This is a **selection workflow**, not a rule without exceptions. For example, a .NET app targeting Linux can build on Linux Docker; only Windows-only dependencies require a Windows runner.

### 4.1. Checklist of Questions Before Deciding

1. Which **operating system** does the build require, or does a container image suffice for the toolchain?
2. Is a specific **CPU architecture** required, such as x86_64, ARM64, or Apple Silicon?
3. Does the build use **Pipes, Docker services, Docker-in-Docker**, or custom images?
4. Are **private network** resources, USB devices, HSMs, or license servers needed?
5. Might PR code come from **untrusted contributors**?
6. Which credentials must stay secret, and which runners are permitted to see them?
7. Which team owns **OS patching, cleanup, logs, monitoring, and capacity**?
8. Does the workload need parallel execution and strict completion deadlines?
9. Do you need to prove artifacts came from a specific commit SHA and authorized runner?
10. Does the 3–12 month total cost make sense?

## 5. Cloud-Hosted Linux Docker: Common Starting Point

### 5.1. How It Works

If a step does not request self-hosted via `runs-on`, Bitbucket can run that step on standard Cloud-hosted infrastructure. The container image defines the toolchain:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Linux CI on Atlassian infrastructure
        script:
          - node --version
          - npm --version
          - uname -s
          - echo "No self-hosted runner selected"
```

In a real Node.js repository with a package/lockfile, the test commands might be `npm ci` and `npm test`. The example above requires no dependencies so you can focus on runner selection.

### 5.2. Why Is It Convenient for Basic CI?

- No agent host management or runner registration required.
- Docker images available for many languages.
- Triggered via Pipelines push/PR/tag/manual triggers.
- Includes logs, caches, artifacts, services, and commit status integration.
- Steps execute in a relatively reproducible container environment.

**A container is not an absolute sandbox.** Project scripts can still read environment variables/secrets passed to the step and make network connections as permitted; untrusted code must still be controlled.

### 5.3. Limitations

- Cloud infrastructure has no automatic path to internal servers.
- Windows/macOS-specific tools cannot be conjured from a Linux image.
- RAM/CPU and execution time are bounded by plan/step size.
- Hosted build minutes count against the corresponding quota/plan.
- Certain special networks, drivers, or devices are unavailable.

**Do not switch to self-hosted simply because one package install is slow.** Check dependency caches, parallelism, image versions, and measure timings first.

## 6. Self-Hosted Linux Docker: Containers on Private Infrastructure

### 6.1. Characteristics

A self-hosted Linux Docker runner runs on a Linux machine with Docker, and Bitbucket orchestrates steps to execute inside corresponding container environments.

```text
Bitbucket Cloud scheduler
           │
           ▼
Self-hosted runner agent on Linux
           │
           ▼
Docker on organization-managed host
           │
           ├── Step container: build/test
           ├── Service container: database
           └── Artifacts/caches via Pipelines mechanisms
```

You still get **Docker images**, **Pipelines services**, and **Pipes** within Atlassian's supported feature set, while taking responsibility for protecting the Docker daemon, runner token, host filesystem, and internal network.

### 6.2. YAML Example for Self-Managed Linux Docker

Assume a runner is registered with default labels `self.hosted`, `linux` and custom label `ci.linux`.

```yaml
image: node:22

pipelines:
  custom:
    test-on-internal-linux-docker:
      - step:
          name: Run Node CI on self-hosted Linux Docker
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          script:
            - node --version
            - uname -a
            - echo "Containerized build on internal Linux runner"
```

`runs-on` is a **label requirement**, not an exact machine name. Bitbucket picks a runner that carries **all** requested labels, is authorized for the repository, and is ready to accept work.

### 6.3. When Using Docker Services

If an integration test step needs PostgreSQL or another Docker service, a Linux Docker runner is a better fit than a Shell runner. Structural example:

```yaml
image: node:22

definitions:
  services:
    postgres:
      image: postgres:16
      variables:
        POSTGRES_DB: training
        POSTGRES_USER: training
        POSTGRES_PASSWORD: training-only-not-production

pipelines:
  custom:
    integration-test-sandbox:
      - step:
          name: Integration tests with service container
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          services:
            - postgres
          script:
            - echo "Project-specific integration tests belong here"
```

The database password is for lab use only; in production, manage secrets per policy rather than using sample passwords. This example only verifies **service declaration capability**, not actual integration tests.

### 6.4. Organization Responsibilities

- Install and control Docker and compatible versions.
- Update the runner agent, OS, and host packages.
- Protect Docker socket access: Docker privileges can equate to high privileges on the host.
- Control host volume mounts and secret provisioning.
- Restrict which repos/branches may run on runners with internal privileges.
- Monitor CPU, RAM, disk, disk pressure, and container cleanup.

**Docker isolation reduces certain risks; it does not automatically make running untrusted PR code on a host holding production credentials safe.**

## 7. Self-Hosted Linux Shell: Bash Directly on the Linux Host

### 7.1. Execution Model

A Linux Shell runner **does not use Docker** to run steps. Per Atlassian's guide, the runner executes using **Bash on the Linux host**. Therefore, `apt`, toolchains, Git, runtimes, or required compilers must be **pre-installed or managed on the host** under approved permissions.

```text
Bitbucket step
     │
     ▼
Linux Shell runner agent
     │
     ▼
Bash on Linux host
     ├── Reads source in build directory
     ├── Calls host-installed compiler
     └── May affect files/processes outside build directory
```

The runner attempts to clean the build directory, but cannot guarantee removal of all side effects such as system-wide installed packages, files in HOME, background processes, or service modifications. This is a major security difference from Docker steps.

### 7.2. YAML Example with Correct Labels

```yaml
pipelines:
  custom:
    test-linux-shell:
      - step:
          name: Verify Linux Shell runner
          runs-on:
            - self.hosted
            - linux.shell
            - internal.shell
          script:
            - uname -a
            - bash --version
            - git --version
            - echo "Runs as a shell job on the host"
```

**Mandatory note:** having `self.hosted` without **`linux.shell`** can cause the scheduler to interpret the step as **Linux Docker**, failing to match a Shell runner. The custom label `internal.shell` is only an additional filter; the actual runner must be registered with that label.

### 7.3. When Does Shell Have a Legitimate Reason?

- Tasks using device drivers or toolchains that only function directly on the host.
- Need Bash scripts tied to a specifically administered environment.
- Software with licensing/installation constraints hard to containerize.
- Operations team accepts persistent-state risks and enforces cleanup procedures.

If a command runs well inside Docker, **prefer Linux Docker** so toolchains are controlled via images and host impact is minimized.

### 7.4. Unsupported Features on Shell Runners

According to Atlassian documentation, Linux Shell runners **do not support** the following mechanisms tightly coupled to Docker steps in Pipelines:

- **Pipes**.
- **Service containers**.
- Automatic **Pipelines SSH keys**.
- **Docker-in-Docker** and predefined Docker cache.
- **Custom build images** as in Docker steps.
- **Override default user** and Docker-style `size` semantics.

When a database service is required, provide a managed test service on the host/network or switch to a Linux Docker runner. Do not merely add `services: - docker` in Shell YAML and expect the feature to activate.

## 8. Self-Hosted Windows: PowerShell on a Windows Host

### 8.1. Why Choose Windows?

A Windows runner is appropriate when the job **genuinely requires Windows**: legacy .NET Framework, MSBuild/Visual Studio Build Tools, Windows SDK, Windows-only APIs, or programs needing Windows execution/testing.

**Not every .NET project needs Windows.** Modern cross-platform .NET applications compatible with Linux can build on Linux Docker using an appropriate .NET SDK image. Confirm Windows-only requirements before self-managing Windows runners.

### 8.2. Execution Environment

A Windows runner executes scripts via **PowerShell on a Windows host**, not an automatic Windows container. Atlassian documentation specifies requirements for Git, PowerShell, Java matching the runner version, and supported Windows hosts.

In YAML:

```yaml
pipelines:
  custom:
    inspect-windows-runner:
      - step:
          name: Run Windows-native tools
          runs-on:
            - self.hosted
            - windows
            - build.windows
          script:
            - >
              Write-Host "Windows self-hosted runner"
            - >
              Write-Host "PowerShell version $($PSVersionTable.PSVersion)"
            - >
              git --version
```

Using YAML **folded block (`>`)** helps avoid errors from special characters in PowerShell. Labels and syntax are illustrative; register the `build.windows` runner before executing.

### 8.3. Important Limitations

Windows runners are also **shell-based**, so they lack Docker-tied Pipelines features like **Pipes**, **service containers**, **predefined Docker cache**, and automatic **Pipelines SSH keys**. Installing software onto the host during a step can affect subsequent runs.

Additionally:

- Scripts use `PowerShell` and do not understand Bash's `export`, `ls -la`, or `apt-get` by default.
- PowerShell environment variables use `$env:NAME`, e.g., `$env:BITBUCKET_COMMIT`.
- Build tools must be installed on the Windows host.
- Working directory cleanup does not replace OS snapshots/restores.
- Runners and jobs should run with least-privilege host permissions to avoid unintended system changes.

### 8.4. .NET Test Step Example

If the host already has the .NET SDK:

```yaml
pipelines:
  custom:
    dotnet-windows-tests:
      - step:
          name: Run dotnet tests on Windows
          runs-on:
            - self.hosted
            - windows
            - build.windows
          script:
            - >
              dotnet --info
            - >
              dotnet test --no-restore
```

`dotnet test --no-restore` is only valid when dependencies have already been restored in the workflow/host. In a fresh lab, run `dotnet restore` first, or `dotnet test` so the driver restores packages per configuration. Do not blindly copy `--no-restore` into a project whose packages have not been downloaded.

## 9. Self-Hosted macOS: Bash and Apple Toolchain

### 9.1. When Is macOS Needed?

Common scenarios:

- Building iOS/macOS apps with **Xcode** and the Apple SDK.
- Testing applications dependent on macOS APIs or frameworks.
- Signing/notarization steps requiring Apple tools and managed permissions.
- Need to test on Apple Silicon/Intel architecture accordingly.

A Linux Docker image cannot become macOS. When real Xcode is required, use a supported macOS runner.

### 9.2. How It Runs

A macOS runner uses **Bash** on a self-managed Mac. Appropriate tools and SDKs must be installed. Sandbox verification example:

```yaml
pipelines:
  custom:
    inspect-macos:
      - step:
          name: Inspect macOS toolchain
          runs-on:
            - self.hosted
            - macos
            - apple.build
          script:
            - sw_vers
            - xcodebuild -version
            - uname -m
```

The example requires Xcode to be installed on the host with licenses accepted. If the organization has not installed Xcode on the machine, the step will fail even when the runner is properly connected.

### 9.3. Do Not Confuse a Shell Runner with a macOS Container

A macOS runner **does not** spin up a clean Docker-equivalent container per step. Changes to global packages, user files, keychains, or provisioning profiles can affect other jobs.

Shell limitations mirror Windows/Linux Shell: no Pipes, Pipelines service containers, Docker-in-Docker, predefined Docker cache, or automatic Pipelines SSH keys. You must also administer:

- Xcode and toolchain versions.
- Apple signing certificates/provisioning profiles.
- Keychain access and certificate expiration.
- Permissions of the runner execution account.
- Apple Silicon or Intel architecture.
- Cleanup and data separation between builds.

Never store private signing keys in the repository or artifacts. Use approved secret/certificate management mechanisms, and restrict runners dedicated to signing/releasing.

## 10. Linux Docker ARM64: Architecture Is Also a Criterion

**Linux OS** does not imply x86_64 CPU architecture. If you need native ARM64 builds/tests or ARM64 container images, check the **Linux Docker ARM64 runner** option and current support status.

Per Atlassian documentation, this runner uses the platform label `linux.arm64` and is listed as **Beta** in the current comparison table.

```yaml
image: arm64v8/alpine:3.20

pipelines:
  custom:
    inspect-arm64:
      - step:
          name: ARM64 sandbox verification
          runs-on:
            - self.hosted
            - linux.arm64
            - ci.arm64
          script:
            - uname -m
```

**Verify before running:** the image supports the corresponding architecture, the runner supports the current version/runtime, labels are registered, and dependencies/native binaries are compatible. For Atlassian-provided images, documentation requires `atlassian/default-image:4` or newer for ARM runners.

Do not assume a `linux` job on x86_64 is automatically equivalent to `linux.arm64`. Without a native ARM requirement, do not add complexity just because a new option exists.

## 11. `runs-on`: Bitbucket Matches Runners Against All Labels

### 11.1. Platform Labels

Default labels when registering a runner:

| Runner | Platform labels |
| --- | --- |
| Linux Docker (x86_64) | `self.hosted`, `linux` |
| Linux Shell | `self.hosted`, `linux.shell` |
| Windows | `self.hosted`, `windows` |
| macOS | `self.hosted`, `macos` |
| Linux Docker ARM64 | `self.hosted`, `linux.arm64` |

Multiple labels in `runs-on` use **AND** logic: the selected runner must carry **all** declared labels, not just any single label.

```yaml
runs-on:
  - self.hosted
  - linux
  - ci.linux
```

Bitbucket can pick any Linux Docker runner matching all three labels. `ci.linux` is a **custom label**, not a new operating system.

### 11.2. Custom Labels Must Follow Naming Rules

Atlassian specifies that custom runner labels may only contain **lowercase letters**, **digits**, and **dots**; up to **10 custom labels** per runner according to the current runner registration page.

Valid examples:

```text
team.platform
ci.internal
windows.build
apple.build
gpu.lab
```

Do not use uppercase letters, spaces, unsupported separators, or labels missing from the actual runner.

### 11.3. What Happens When No Matching Runner Is Available?

- If **all matching runners are busy**, the step **waits in the queue** until a runner becomes available or a limit is reached.
- If **no online runner matches all labels** in the repo/workspace scope, the step may **fail** with a no-runner-available message.
- Current Atlassian documentation notes an execution limit of **120 minutes per step**; monitor your actual workspace/runner quotas and timeouts.
- Omitting `linux.shell`, `windows`, `macos`, or `linux.arm64` can cause the scheduler to default to Linux Docker semantics for the self-hosted step instead of the intended platform.

Never work around this by arbitrarily removing the OS label: a PowerShell step cannot run equivalently under Linux Bash.

### 11.4. Same Labels, Different Real Capabilities

Two runners both carrying `self.hosted`, `windows`, `build.windows` can differ in:

- Visual Studio/.NET SDK version.
- CPU architecture, RAM, disk.
- Firewall/network access.
- Licenses and test environments.
- Secret deployment permissions.

If differences affect results, **assign more specific labels** or manage toolchains consistently. The scheduler only matches labels; it **does not inspect** whether your desired Xcode/.NET/Java version is installed on the host.

## 12. Repository Runners and Workspace Runners

Runners can be managed at two scopes:

| Scope | Registered at | Which repositories can use it? | Use case |
| --- | --- | --- | --- |
| **Repository runner** | Repository Settings → Pipelines → Runners | The specific repository per permissions/configuration | Dedicated runner for sensitive repo or independent toolchain |
| **Workspace runner** | Workspace Settings → Pipelines → Workspace runners | Repositories belonging to the workspace per capabilities/permissions | Shared CI pool across multiple repos |

Atlassian currently lists a limit of **100 runners per repository** or **100 runners per workspace** in registration documentation. Other limits and management capabilities vary by plan.

### 12.1. When to Use a Repository Runner?

- One repo's build requires specialized data access.
- Dedicated resources should not be shared with other repos.
- Need to isolate changes for one project.
- The owning team wants direct operational responsibility for the runner.

**A repo runner is not automatically completely safe:** every branch/script allowed to run on the repo still needs access control and secret protection.

### 12.2. When Does a Workspace Runner Make Sense?

- Many repositories share a similar toolchain.
- A Platform team centrally manages maintenance, agent updates, and capacity.
- There is no data requiring strict isolation between repos.
- Labels and permissions are structured around appropriate trust zones.

If a workspace contains both trusted internal repos and repos accepting external contributions, do not automatically share a single runner with production network access across all PRs.

### 12.3. Do Not Confuse Runner Visibility with Git Permissions

Someone with permission to edit `bitbucket-pipelines.yml` can trigger workflows on a runner if conditions and labels permit; **runner access** is not the same as push/merge rights to `main`. Combine repository permissions, branch restrictions, deployment permissions, and properly scoped secrets.

## 13. Registering a Runner: Administrative Process Overview

Runner registration **should never copy token-bearing commands** from a lesson. The specific command/credential is generated by the Atlassian UI per runner and platform; treat it as a secret.

### 13.1. In the Bitbucket Cloud UI

With appropriate permissions:

1. Open repository → **Settings → Pipelines → Runners**, or workspace → **Workspace settings → Pipelines → Workspace runners**.
2. Select **Add runner**.
3. Choose the **System and architecture** matching the target host: Linux Docker, Linux Shell, Windows, macOS, or other supported type.
4. Assign a recognizable runner name containing no credentials.
5. Set custom labels based on purpose, e.g., `ci.linux` or `apple.build`.
6. Read the prerequisites and the command **generated specifically by Bitbucket**.
7. Install/start the runner on an authorized host approved by the infrastructure team.
8. Verify the runner status transitions from **Unregistered/Offline** to **Online**.
9. Create a **custom sandbox pipeline** with matching `runs-on` labels to test.
10. Review logs, status/metrics, and permissions before running real workloads.

Atlassian documentation specifies hosts typically need **at least 8 GB RAM** depending on runner type; Java/Git/Docker/Bash/PowerShell requirements and versions vary with the runner agent version. Always follow the installation page for the **exact platform**.

### 13.2. Distinguishing Prerequisites by Platform

| Runner type | Core tools/host | Initial checks |
| --- | --- | --- |
| Linux Docker | 64-bit Linux, Docker, runner container resources | `docker version`, host RAM/disk |
| Linux Shell | Linux, Bash, Java/Git per runner version | `bash --version`, `git --version`, Java |
| Windows | Windows host, PowerShell, Git/Java | PowerShell version, required Windows SDKs |
| macOS | Mac host, Bash, Git/Java, Xcode if building Apple apps | `sw_vers`, Xcode version, architecture |
| Linux ARM64 | ARM64 host/image, Docker, supported version | `uname -m`, Docker/image architecture |

On Shell runners, script execution policies or host permissions may need configuration. Only make changes with owner approval; never instruct users to disable broad security controls just to "get the build running."

### 13.3. Protecting Registration Details

- Never commit runner registration commands/tokens to a repository.
- Never post tokens in issues/PR comments, screenshots, or public logs.
- Use dedicated runner machines/accounts with least privilege.
- If a runner token is exposed or a host is compromised, revoke/re-register and assess impact.
- Do not run the agent under an OS administrator account unless strictly necessary.

## 14. YAML Examples Combining Runner Types

Assume the team has pre-registered three self-hosted runners with custom labels `ci.linux`, `build.windows`, and `apple.build`. The following **custom** pipeline is for safe testing and performs no deployment:

```yaml
image: alpine:3.20

pipelines:
  custom:
    compare-runner-platforms:
      - step:
          name: Cloud-hosted Linux Docker
          script:
            - uname -s
            - echo "Cloud Linux container"

      - step:
          name: Self-hosted Linux Docker
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          script:
            - uname -s
            - echo "Self-hosted Docker container"

      - step:
          name: Self-hosted Windows
          runs-on:
            - self.hosted
            - windows
            - build.windows
          script:
            - >
              Write-Host "Windows PowerShell runner"
            - >
              Write-Host "OS: $env:OS"

      - step:
          name: Self-hosted macOS
          runs-on:
            - self.hosted
            - macos
            - apple.build
          script:
            - sw_vers
            - echo "macOS Bash runner"
```

**Key points to understand:**

- `image: alpine:3.20` applies to **Docker steps**; it does not make Windows or macOS run Alpine.
- Shell runners do not support Docker image-based steps like Linux Docker.
- If one of the three self-hosted runners is unregistered or offline, the pipeline may queue or fail at that step; therefore, initial lab exercises should run **each platform in its own custom pipeline** for easier diagnosis.
- The steps above only inspect the OS; no artifacts are configured to hand off output across OSes.
- `custom` runs on demand, avoiding triggering Windows/macOS runners on every developer push.

### 14.1. Pipeline Combining Linux Docker and Linux Shell

```yaml
image: alpine:3.20

pipelines:
  custom:
    compare-linux-execution:
      - step:
          name: Cloud Linux Docker
          script:
            - uname -a

      - step:
          name: Linux Docker on internal runner
          runs-on:
            - self.hosted
            - linux
            - ci.linux
          script:
            - uname -a

      - step:
          name: Linux Shell on dedicated host
          runs-on:
            - self.hosted
            - linux.shell
            - internal.shell
          script:
            - uname -a
            - echo "This runs in host Bash, not in the Alpine image"
```

**Do not copy examples to production before verifying labels, online runners, host permissions, and trust boundaries.**

## 15. Docker vs. Shell: Isolation Level Is the Deciding Factor

### 15.1. Linux Docker Runner

A Docker-based step uses a **container image** and provides a degree of isolation:

- Relatively deterministic toolchain via image tag/digest.
- Step container environment is provisioned per workflow.
- Compatible with Docker services and Pipes per runner/runtime.
- Easy to test with the same image in development environments.

However, the host still has a Docker daemon, filesystem, network, and runner token. Allowing volume mounts or privileged containers can break isolation barriers.

### 15.2. Shell-Based Runners

Linux Shell, Windows, and macOS run scripts **directly on the host**:

- No automatic fresh container per step.
- Directories outside the working directory can retain files.
- Host-installed toolchains/versions can be modified.
- Background processes/services may persist.
- Subsequent jobs risk interference if an earlier script alters the environment.

**Do not run untrusted PR code on a Shell runner with access to secrets or production networks** just because a specific toolchain is needed. If unavoidable, isolate the machine/VM, account, network, and workflow appropriately, including host cleanup or recreation mechanisms.

### 15.3. Feature Comparison per Atlassian Documentation

| Feature | Cloud / Self-hosted Linux Docker | Linux Shell | Windows | macOS |
| --- | --- | --- | --- | --- |
| Step runs in Docker image | Yes | No | No | No |
| Service containers | Yes | No | No | No |
| Pipes | Yes | No | No | No |
| Artifacts | Yes | Yes | Yes | Yes |
| Dependency caches | Yes | Yes, with limits | Yes, with limits | Yes, with limits |
| Built-in Pipelines SSH keys | Yes | No | No | No |
| Predefined Docker cache | Depends on runtime; Runtime v3 has changes | No | No | No |
| Custom Docker-in-Docker setup | Conditional on self-hosted Linux Docker | No | No | No |
| Direct host toolchain | Not the primary model | Yes | Yes | Yes |

This table compares **Bitbucket Pipelines** execution models and feature sets; it does not mean a Windows host cannot have Docker installed for other purposes. **Installing Docker yourself on Windows does not automatically enable Pipelines `services: - docker` for a Windows runner.**

## 16. Internal Networking, Proxies, and Access Requirements

### 16.1. Cloud-Hosted Does Not Automatically Connect to Private Networks

A test requiring an internal PostgreSQL `10.x.x.x` or an enterprise-only license server may not run on Cloud-hosted without an authorized network path. Options:

- Use a test service container instead of touching a production DB.
- Stand up a mock/test service accessible securely.
- Choose self-hosted Linux Docker on a segregated test network.
- Establish a well-governed network route/gateway rather than exposing databases publicly.

**Do not place a runner with production privileges in the same trust zone as unvetted PR code** just to fix connectivity errors.

### 16.2. Self-Hosted Needs Outbound Access to Bitbucket

The runner agent must communicate with Bitbucket Cloud services to receive and report build data. If the host sits behind a proxy/firewall:

- Configure the proxy according to Atlassian instructions.
- Allow required hosts/ports per official documentation.
- Never disable TLS verification just to bypass certificate errors quickly.
- Check DNS, outbound HTTPS, and whether proxies alter requests.
- Document network configuration ownership and plan for Atlassian endpoint/IP range updates.

### 16.3. Using Test Environments

A runner with network reachability to a test DB should use credentials **restricted to synthetic/test data**. Never assume that because a runner shares a subnet with production, it is permitted to read every system there.

## 17. Runner Security: Trust-Zone Segmentation

### 17.1. Why Is a Runner a Sensitive Asset?

A runner executes commands specified by YAML and the repository. Anyone able to modify scripts or dependencies can affect:

- Host files.
- Provisioned environment variables/secrets.
- Network endpoints reachable from the host.
- Cached artifacts and leftover state.
- Package registries or cloud resources.

**Secured variables mask values in the UI per product mechanics, but do not make executing code trustworthy.** A script with sufficient privileges can still attempt to use or exfiltrate secret data.

### 17.2. Trust Zone Model

| Zone | Code type | Recommended runner | Secrets |
| --- | --- | --- | --- |
| Public/PR contribution | Unreviewed code, possibly external | Cloud-hosted Linux Docker or strictly isolated runner | No prod secrets |
| Internal CI | Team-controlled branches with reviews/rules | Cloud or self-hosted Linux Docker | Only needed test credentials |
| Windows/macOS build | OS-specific workloads | Dedicated self-hosted runner | Only appropriate build/signing permissions |
| Release signing/deploy | Approved code/artifacts | Dedicated runner, restricted environment permissions | Short-lived or narrowly scoped credentials |
| Infrastructure operation | High-impact system changes | Special admin runner, approvals, and audit | Never used from untrusted PRs |

### 17.3. Required Controls

1. Protect `bitbucket-pipelines.yml` and CI scripts with PR reviews/branch restrictions.
2. Restrict who can change runner settings, labels, and deployment permissions.
3. Use revocable service accounts/credentials instead of personal user tokens.
4. Separate runners for PR code and production releases.
5. Never reuse signing keys or cloud administrator credentials on general-purpose runners.
6. Restrict network egress and access to internal services.
7. Update agent, OS, Docker, Git, and Java/toolchains per supported lifecycles.
8. Maintain logs, alerts, and an incident response procedure for runner compromise.
9. For Shell runners, minimize cross-build side effects; consider host/VM recreation or ephemeral runners where approved.
10. Evaluate fork PRs and automatic CI triggering before granting permissions.

### 17.4. Do Not Confuse Runner Permissions with Merge Permissions

An online runner and green build do not mean a PR is allowed to merge. Merge checks, approvals, and branch permissions are evaluated independently. A build job may hold deploy credentials, yet that **does not legitimize bypassing** via direct pushes or skipping review.

## 18. Artifacts, Caches, and Cross-OS Compatibility

### 18.1. No Default Shared Filesystem

A Linux Docker step might produce `dist/app.tar.gz`. A subsequent Windows step will not automatically see that file without an artifact.

```text
Step A: Linux Docker
  Build dist/app.tar.gz
  Upload shared artifact
        │
        ▼
Step B: Windows PowerShell
  Download shared artifact
  Inspect file
```

### 18.2. Paths and Shell Syntax

| Item | Linux/macOS Bash | Windows PowerShell |
| --- | --- | --- |
| Environment variable | `$BITBUCKET_COMMIT` | `$env:BITBUCKET_COMMIT` |
| Print value | `echo "$BITBUCKET_COMMIT"` | `Write-Host $env:BITBUCKET_COMMIT` |
| List files | `ls -la` | `Get-ChildItem` |
| Check file | `test -f path` | `Test-Path path` |
| Host path separator | `/` | `\`, PowerShell also accepts some `/` |
| Package tools | Installed in image/host | Installed on Windows host |

Do not copy Bash `export PATH=...` commands into a Windows script expecting PowerShell to understand them.

### 18.3. Platform-Specific Caches

Caches can hold OS/architecture-specific binaries or compiled packages:

- Do not share Node native module caches between Windows and Linux.
- Do not mix x86_64 and ARM64 libraries.
- Partition caches by OS/toolchain and lockfile.
- Never use caches as an authoritative source for release artifacts.
- When changing runner host runtimes, consider clearing/rotating scoped caches.

### 18.4. Artifacts and Release Provenance

If a Linux build creates an artifact later consumed by Windows or macOS, verify:

1. The file belongs to the current **pipeline run and commit SHA**.
2. Shared artifacts are uploaded and downloaded by the later step.
3. The file format matches the consumer OS.
4. Checksums/signatures match policy requirements.
5. No secrets or sensitive data appear inside the artifact.
6. Production outputs are pushed to a versioned/digest-pinned registry rather than relying on temporary artifacts.

## 19. Resources, Queues, and Total Cost

### 19.1. Hosted Build Minutes vs. Self-Managed Costs

Atlassian notes that steps on **self-hosted runners do not consume workspace hosted build minutes**. However, self-hosted still incurs costs:

- Physical machines/VMs/cloud hosts.
- CPU/RAM/disk and networking.
- License management, OS, and Apple hardware for macOS.
- Updating Docker/Java/Git/runner.
- Monitoring and backup/restore policies.
- Security operations, credentials, and incident response.

Therefore, never report "self-hosted is free." More accurately: **hosted build minutes are not billed**, but **infrastructure is not free**.

### 19.2. Unequal Resource Mechanisms

With Docker runners, step sizes/capacity depend on runner version, plan, and runtime. For Shell-based runners, comparison documentation notes container memory enforcement via `size` does not apply in the same way; capacity is bounded by the **physical host**.

A step specifying `size: 8x` does not conjure extra physical RAM on an overloaded Windows/macOS host.

### 19.3. Queuing When Runners Are Busy

```text
3 steps needing labels [self.hosted, windows, build.windows]
                           │
                           ▼
               Only 1 Windows runner
                           │
             ┌─────────────┼──────────────┐
             ▼             ▼              ▼
          Running       Queued          Queued
```

If the runner is offline, jobs may fail to schedule. Check runner count, online state, labels, and concurrency policies instead of repeatedly retrying a build with no available resources.

### 19.4. Do Not Choose Runners by Per-Minute Price Alone

A sound decision weighs the total: **CI wait time, maintenance capacity, security risk, infrastructure cost, auditability, and product reliability**. For example, a Mac runner costs more than Linux but is mandatory when Xcode is required; Linux Shell is cheaper than containerizing yet may not offset host contamination risks.

## 20. Practical Project Runner Selection Matrix

| Requirement | Preferred choice | Reason | Must verify |
| --- | --- | --- | --- |
| Node.js lint/unit tests | Cloud Linux Docker | Prebuilt images/toolchains, low ops | Quota, image version |
| Java service needing PostgreSQL container | Cloud or self-hosted Linux Docker | Supports service containers | Runtime, memory, DB test isolation |
| Specialized Docker image build needing internal network | Self-hosted Linux Docker | Docker + private network | Docker daemon permissions, registry, runner isolation |
| Windows-only .NET Framework | Self-hosted Windows | PowerShell and Windows toolchain | SDK/VS Build Tools, host permissions |
| Modern .NET targeting Linux | Cloud Linux Docker | No Windows needed if compatible | SDK image, native dependencies |
| Xcode iOS archive/test | Self-hosted macOS | Apple toolchain | Xcode/signing/keychain/architecture |
| Hardware-in-loop on Linux host | **Dedicated** self-hosted Linux Shell | Direct device/driver access | Host isolation, cleanup, untrusted code risk |
| Native ARM64 Linux build | Linux Docker ARM64 if supported | Required CPU architecture | Beta status, images, dependencies |
| Untrusted PR checks | Cloud Linux Docker or isolated runner | Reduces infrastructure exposure | Secrets, fork constraints, egress |
| Production signing/deploy | Dedicated runner/zone | Credential control | Deployment approval, artifact provenance |
| Simple notification dispatch | Cloud Linux Docker | No dedicated host needed | Credentials and quotas |

**There is no single “best runner for every job.”** Decisions must reflect actual execution requirements and code trust level.

## 21. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check | Resolution |
| --- | --- | --- | --- |
| `Currently no online runner available that matches the required labels` | No online runner has all labels | Runner Settings, `runs-on` | Start runner in right scope; fix labels |
| Linux Shell job picked as Linux Docker | Forgot `linux.shell` | `runs-on` | Add `self.hosted`, `linux.shell` |
| Windows job does not run | Missing `windows` or host offline | Runner status/labels | Start host/agent, fix labels |
| macOS build reports `xcodebuild: command not found` | Xcode not installed or developer dir unset | macOS host toolchain | Install/configure Xcode per policy |
| PowerShell errors on `export` | Bash commands copied to Windows | Step script and runner type | Use `$env:NAME`, PowerShell syntax |
| Docker service unsupported | Using Linux Shell/Windows/macOS | Runner type and YAML services | Move to Linux Docker or design external service |
| Pipes fail to run | Shell-based runner unsupported | Runner comparison | Use Linux Docker or replace with native commands |
| Custom image has no effect on Shell | Shell runs directly on host | Runner type | Install toolchain on host or use Docker runner |
| Linux build passes, Windows fails | Different OS/paths/native libraries | OS logs, file paths | Tailor toolchain/cache/artifacts per OS |
| ARM build hits `exec format error` | Image binary wrong architecture | `uname -m`, image manifest | Use matching-architecture image |
| Self-hosted runner `PENDING` long | Runner busy, concurrency or capacity | Queue/runner health | Increase capacity/reduce duplicate jobs |
| Shell host left dirty after build | Script caused side effects outside build dir | File/process/service audit | Cleanup/rebuild host, tighten permissions |
| Cache breaks native module after runner switch | Cache from different OS/arch/toolchain | Cache keys, runner labels | Partition/clear cache, clean install |
| Unable to download artifact on Windows | Missing upload or download/selective config | Pipeline artifact config | Shared artifact and accurate paths |
| Runner cannot connect to Bitbucket | DNS/proxy/firewall/TLS/agent error | Runner logs, outbound connectivity | Fix network per documentation |
| Incompatible agent version | Toolchain/prerequisites changed | Runner version/docs | Upgrade agent and prerequisites accordingly |
| CI shows green status, yet merge blocked | Review/tasks/other merge checks unmet | PR checks | Satisfy policy, do not bypass |
| Self-hosted build exposes production secret in PR | Wrong trust boundary | Variables, deployment permissions, YAML | Isolate runner, revoke exposed secret |

### 21.1. Optimal Investigation Order

1. Identify the **pipeline run, step, and commit SHA**.
2. Check whether the step has `runs-on`; if so, record all labels.
3. Open repository/workspace Runner Settings; verify **Online** and scope permissions.
4. Compare requested labels with registered labels; do not guess from runner name.
5. Verify the exact platform and shell: Docker, Bash, PowerShell.
6. Verify dependencies/toolchains in the corresponding **image or host**.
7. Check whether the YAML features used are supported by that runner.
8. Inspect network/proxy, RAM/disk, and concurrency.
9. Read runner logs and Bitbucket step logs; redact secrets.
10. Re-verify with a **custom sandbox pipeline** before changing production workflows.

## 22. Runner Selection Exercises

### Exercise A — Selecting a Runner from Requirements

For each scenario, choose a runner type and explain at least two criteria:

1. Python unit tests needing no private network.
2. Java integration test needing a PostgreSQL service container.
3. Windows-only .NET Framework build.
4. Archiving an iOS application with Xcode.
5. Testing with a specialized Linux USB device.
6. CI for a PR containing untrusted code.
7. Native ARM64 build.
8. Packaging a release artifact with signing privileges.

**Hint:** distinguish genuine OS requirements from wanting a Docker image; inspect trust boundaries, not only software.

### Exercise B — Testing Cloud Linux Docker

On a sandbox repo, create `bitbucket-pipelines.yml`:

```yaml
image: alpine:3.20

pipelines:
  custom:
    cloud-runner-lab:
      - step:
          name: Inspect Cloud environment
          script:
            - uname -a
            - echo "Cloud Linux step"
```

Run manually from the Pipelines UI; record OS logs, commit SHA, and status. No need to install a runner yourself.

### Exercise C — Testing Linux Shell with the Right Platform Label

Only when an existing sandbox Linux Shell runner is registered and Online:

```yaml
pipelines:
  custom:
    linux-shell-lab:
      - step:
          name: Inspect a Linux Shell runner
          runs-on:
            - self.hosted
            - linux.shell
            - internal.shell
          script:
            - uname -a
            - git --version
```

Update the custom label to match the **real** runner. Observe the matching error when a nonexistent label is given, then restore valid configuration. Do not perform system package modifications merely to prove the runner executes on the host.

### Exercise D — Reading Runner Type Errors

Prompt: a step has YAML:

```yaml
runs-on:
  - self.hosted
  - internal.shell
script:
  - bash --version
```

The actual runner carries labels `self.hosted`, `linux.shell`, `internal.shell`. Explain why this configuration may not be interpreted by the scheduler as Linux Shell; fix it by adding `linux.shell` to `runs-on`.

### Exercise E — Identifying Unsupported Features

A team uses a Windows runner but writes:

```yaml
services:
  - docker
script:
  - pipe: atlassian/some-pipe:1.0.0
```

Explain why this is incompatible with a Windows Shell runner, then pick one of two approaches:

- Move the step requiring Docker/Pipes to a Linux Docker runner.
- Keep the Windows runner but replace it with PowerShell/scripts and a separately managed test service if supported by the product.

Do not fake a working example merely by adding `image: node:22`.

### Exercise F — Comparing Cost and Trust Level

A team runs 20 pipeline runs/day, mostly Linux Node.js tests; once per quarter there is an iOS release needing Xcode. Propose:

- Cloud Linux Docker for routine Node.js tests.
- Dedicated self-hosted macOS for iOS releases.
- Secret/signing segregation procedures.
- Label choices, deployment permission setup, and avoiding duplicate builds.
- Total cost comparison between Cloud minutes and operating a dedicated Mac.

## 23. Self-Assessment Questions

1. Which parts of a pipeline are Bitbucket Cloud vs. the runner responsible for?
2. Why is choosing a runner a decision about OS, toolchain, and trust boundaries?
3. When self-hosted `runs-on` is not declared, where does a step normally run?
4. What is the core difference between Linux Docker and Linux Shell?
5. Why does `image` not turn Windows/macOS runners into Docker steps?
6. What are the platform labels for Linux Docker, Linux Shell, Windows, and macOS?
7. Why does `runs-on` require `self.hosted`?
8. When multiple labels are requested, does the scheduler use AND or OR?
9. What character rules apply to custom labels?
10. If no online runner matches the labels, what is the outcome?
11. If a matching runner is busy, can the step wait in a queue?
12. Why should `linux.shell` not be omitted from YAML?
13. When should Cloud-hosted Linux Docker be preferred?
14. When should self-hosted Linux Docker be considered?
15. Which use cases require a Windows-native toolchain?
16. Which use cases typically require macOS and Xcode?
17. Do shell runners support Pipelines service containers?
18. Are Pipelines Pipes supported on Windows/Linux Shell/macOS?
19. Should a Windows step use `$env:VAR` or `$VAR`?
20. Why can Shell host state cause flaky builds?
21. Why should caches be partitioned by OS/architecture?
22. When is an ARM64 runner necessary?
23. In what scope do repo runners and workspace runners differ?
24. Why does self-hosted having no hosted build minutes not mean it is free?
25. Why should untrusted PRs never run on a runner holding production secrets?
26. Does a green build replace merge checks or reviewers?
27. When a step cannot download an artifact from another OS, what must be checked?
28. How do you distinguish an offline runner error from a toolchain error?
29. Which source should runner version/prerequisite checks rely on?
30. What criteria must be approved before using a runner for deployments?

**Passing criteria:** The learner can build a runner decision matrix for at least four OS/toolchain scenarios; accurately explain how Docker differs from Shell; author `runs-on` for Linux Docker, Linux Shell, Windows, and macOS; and describe impacts on security, networking, artifacts, cost, and troubleshooting.

## 24. Practical Runner Deployment Checklist

### Before Choosing

- [ ] Required toolchain, OS, and CPU architecture documented.
- [ ] Containerized needs distinguished from direct host execution needs.
- [ ] Pipes, service containers, and image/runner support verified.
- [ ] Requirements for private networks, hardware, or license servers identified.
- [ ] PR code sources and secret exposure risks evaluated.
- [ ] Both hosted minutes and total self-hosted costs estimated.
- [ ] Owner for OS, agent, and toolchain maintenance identified.

### During Registration

- [ ] Repository/workspace scope chosen to fit requirements.
- [ ] Runner created under the exact System and architecture.
- [ ] Host meets prerequisites and is secured per policy.
- [ ] Registration token/startup command kept private.
- [ ] Platform labels accurate and custom labels valid.
- [ ] Runner Online, logs, and monitoring operational.
- [ ] Agent not running with unnecessary elevated host privileges.
- [ ] Network/proxy/TLS verified.
- [ ] Plan in place for credential updates/rotation when hosts change.

### When Writing YAML

- [ ] `self.hosted` included in `runs-on` for self-hosted steps.
- [ ] Platform label present: `linux`, `linux.shell`, `windows`, `macos`, or supported type.
- [ ] Custom labels exist on an authorized runner.
- [ ] `image`, services/Pipes used only in supported environments.
- [ ] Shell syntax matches Bash or PowerShell accurately.
- [ ] Artifacts and caches not assumed to share a filesystem.
- [ ] Secrets not exposed to untrusted PRs.
- [ ] `bitbucket-pipelines.yml` reviewed and branch protection applied.

### After Deployment

- [ ] Custom pipeline run to verify OS, runner, and toolchain.
- [ ] Runner matching/queue behavior verified.
- [ ] Logs verified to contain no secrets.
- [ ] Offline/capacity alerts and response runbooks in place.
- [ ] Host/runner recoverable without losing unnecessary credentials.
- [ ] Build status matched against the current commit SHA.
- [ ] Independent merge checks and deployment permissions verified.
- [ ] Security and cost conclusions have clear accountability.

## 25. Official References

**Bitbucket Cloud** sources from Atlassian—do not confuse with Bitbucket Data Center/Server:

- [Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Bitbucket Runners Comparison — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Adding a new runner in Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/)
- [Configure your runner in bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Set up runners for Linux Docker — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/)
- [Set up runners for Linux Shell — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Set up runners for Windows — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Set up runners for macOS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Configure a runner to use a proxy — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/)
- [Runner concurrency and step queue — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/)
- [Logging in self-hosted runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-logging-in-self-hosted-runners/)
- [Runner label mismatch troubleshooting — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/)
- [Docker feature unsupported on Shell runners — Atlassian Support KB](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-the-docker-feature-is-not-supported-on-this-self/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Docker security documentation](https://docs.docker.com/engine/security/)

**Remember:** Always **select a runner based on genuine OS/toolchain needs, Docker requirements, network characteristics, and trust level**. Cloud Linux Docker suits most standard CI. Self-hosted Linux Docker offers container features on private infrastructure. Linux Shell, Windows, and macOS run directly on the host and therefore require tighter control of state and permissions. `runs-on` configurations must include accurate `self.hosted` and platform labels; protect runners/credentials, and verify artifacts, build status, and merge checks before treating a pipeline as part of a safe release process.
