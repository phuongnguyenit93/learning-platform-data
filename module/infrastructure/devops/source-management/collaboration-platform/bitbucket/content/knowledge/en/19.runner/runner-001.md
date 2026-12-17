# Distinguishing Atlassian-Hosted Execution Environments and Self-Hosted Runners

## 1. Lesson Objectives

In Bitbucket Cloud, a development team can use Bitbucket Pipelines to compile applications, run unit tests, analyze code, and prepare releases from a branch or pull request (PR). **A pipeline is defined on Bitbucket, but each step must execute somewhere.** The two main options are the **Atlassian-hosted execution environment (cloud-hosted)** and **self-hosted runners on the organization's infrastructure**.

This lesson belongs to the **Runner** chapter in the Bitbucket collaboration module. After completing this lesson, you will be able to:

- Distinguish **Bitbucket Pipelines**, **pipeline step**, **cloud-hosted execution environment**, and **self-hosted runner**.
- Explain how a managed cloud-hosted environment differs from an enterprise-managed machine/VM.
- Identify self-hosted types: **Linux Docker, Linux Shell, Windows, and macOS**, along with their different limitations.
- Compare isolation, resources, internal networking, build minutes, operational costs, and security responsibilities.
- Write `bitbucket-pipelines.yml` to select cloud or self-hosted using the **`runs-on`** attribute and runner labels.
- Distinguish a **repository runner** from a **workspace runner** and know how to register a runner on Bitbucket Cloud.
- Determine which steps should run on the cloud and which steps genuinely require internal network/hardware.
- Troubleshoot situations where no runner is found, a runner is offline, jobs wait too long in the queue, Docker is unavailable, or tools are missing.
- Establish safe permission boundaries when CI runs code from PRs, using secured variables, caches, artifacts, and merge checks.

> **Scope:** **Bitbucket Cloud Pipelines**. Workspace/repository examples and commands are for illustration only. Do not install runners on production machines, modify firewalls, connect internal networks, or run untrusted PR scripts with elevated privileges without administrator approval. Version values/limits/permissions in Atlassian documentation may change depending on the time, service plan, and runner version.

## 2. What Is a Runner? Distinguishing the Orchestration Platform from the Execution Environment

**Bitbucket Pipelines** is the CI/CD system attached to a Bitbucket Cloud repository. The `bitbucket-pipelines.yml` file at the repository root describes when a pipeline is triggered and what script each step executes.

A **runner** is the component or resource responsible for **running a step** orchestrated by Bitbucket. By default, Atlassian manages execution resources in the cloud. With a self-hosted runner, the organization provisions the task execution host, installs the runner agent, and allows it to connect to Bitbucket to pick up matching steps.

```text
Developer pushes commit / creates pull request
                    |
                    v
         Bitbucket Cloud Repository
           bitbucket-pipelines.yml
                    |
           Select pipeline / step
                    |
        +-----------+------------+
        |                        |
   No self-managed          Has runs-on:
      runs-on               self.hosted + labels
        |                        |
        v                        v
 Atlassian-hosted            Self-hosted runner
 Linux Docker                on enterprise host/VM
        |                        |
        |                 +------+-------+
        |                 |              |
    CI Container       Linux Docker   Shell host
        |                 |          Linux/Windows/macOS
        +-----------------+--------------+
                          |
                       CI logs
                    step status / tests
                    artifacts / caches
                          |
                          v
               Bitbucket Pipelines UI
               PR Builds / merge checks
```

**What stays the same when choosing a runner:** The repository remains on Bitbucket Cloud, the YAML file still governs scripts/triggers, and Pipelines still displays build status per commit for reviewers to inspect. What changes is **which infrastructure the step actually runs on**, the command execution platform, network access permissions, operating system, and who operates the environment.

**Do not confuse:** A runner is neither a Git repository nor a webhook. A webhook sends HTTP events to another application; a runner executes a **Bitbucket Pipelines step** according to configuration. A runner also does not replace repository permissions, branch permissions, or merge checks.

## 3. Atlassian-Hosted Environment: Default When `runs-on` Is Not Declared

### 3.1. Execution Flow

For standard cloud-hosted Linux Docker Pipelines:

1. A developer pushes a commit to a branch or opens/updates a PR.
2. Bitbucket selects the pipeline according to `default`, `branches`, or `pull-requests`.
3. For a step **without `runs-on`**, Bitbucket provisions execution resources on Atlassian infrastructure.
4. The step uses the Docker image configured in `image` or an appropriate default image.
5. Code is cloned into the build environment; the shell runs `script`.
6. Bitbucket collects logs/status and caches/artifacts according to the YAML, then releases the step environment.

This works well for projects using Java/Maven, Gradle, Node.js, or Python, as well as lint and unit tests whose dependencies can be downloaded from network sources accessible to the cloud environment.

### 3.2. Cloud-Hosted Pipeline Example

Example `bitbucket-pipelines.yml` for a Maven project with `pom.xml` at the root:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Maven test on Atlassian infrastructure
        caches:
          - maven
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp clean verify
        artifacts:
          - "target/surefire-reports/**"
```

Because the step **does not have `runs-on`**, it is scheduled on Atlassian infrastructure under the standard cloud-hosted model. The image tag is only an **example**, and you should verify that the tag is still available from the registry, JDK 21 is compatible with the project, and Maven plugins actually run the intended tests.

For a branch/PR, Bitbucket displays the **SUCCESSFUL/FAILED/in-progress** result for the commit. A green step only proves that the configured commands completed; it does not mean test coverage is sufficient, security meets standards, or merging is permitted.

### 3.3. Strengths and Limitations

**Advantages:**

- No need to purchase/install/monitor runner hosts and a Docker daemon.
- Easy to use, suitable for many repositories sharing common build tools.
- Each Docker step runs in an isolated environment managed by Atlassian.
- Supports Pipelines Docker features such as **service containers**, **Pipes**, **artifacts**, and **caches** under documented conditions.
- Suitable for PR builds that need to run early without connecting to private services.

**Considerations:**

- Consumes **build minutes** from the corresponding plan/service; consumption rates may depend on step size and current billing policies.
- Step resources and execution duration are limited by Atlassian plan/configuration.
- Builds must reach dependencies over an accessible network; they **cannot automatically enter a private network** or internal database just because the Bitbucket repository has read access.
- Since the environment is managed by Atlassian, you do not have full control over host configuration, hardware, or network policy of that infrastructure.
- Jobs requiring macOS/Xcode, Windows PowerShell, or dedicated hardware devices generally require a different runner mechanism.

**Do not conclude** that “cloud-hosted is always less secure.” For tests from untrusted PRs, an isolated environment with appropriate secret restrictions can be safer than running directly on a highly privileged internal machine.

## 4. Self-Hosted Runner: Bitbucket Orchestrates, the Organization Operates the Host

With a **self-hosted runner**, the team installs a runner agent on a Linux, Windows, or macOS host that it administers. The runner registers with a Bitbucket repository or workspace and picks up steps whose `runs-on` labels match.

Common benefits:

- Builds can reach **private package registries**, internal test services, or network resources accessible only to the organization, when policy/network allows.
- Can use **Windows/macOS**, specialized devices/SDKs, or higher CPU/RAM/disk on provisioned machines.
- Control over host OS, toolchain versions, network routing, proxy, storage, and maintenance schedules.
- According to Bitbucket Cloud documentation, **self-hosted build minutes are not deducted from Pipelines cloud build minutes**. However, there are still costs for **machines, power, storage, operations staff, information security**, and **Premium runners/concurrency** features may incur separate fees depending on configuration/billing.

Accompanying responsibilities:

- Provision, update, and patch the runner agent, operating system, Docker, and build tools.
- Protect runner registration credentials, CI secrets, checkout data, artifacts, and logs.
- Configure network/proxy/registry to the minimum necessary level.
- Monitor runner **online/offline** state, disk space, RAM, queue wait times, and failed jobs.
- Ensure runners do not allow untrusted PR code unauthorized access to internal/production resources.

**Self-hosted does not mean “Bitbucket installs the runner for the enterprise.”** Atlassian provides the software, documentation, and scheduling mechanism; the organization is responsible for the host, connectivity, and security of the code executed on that host.

## 5. Not All Self-Hosted Runner Types Are the Same

Atlassian publishes multiple self-hosted platforms. The most important distinction is that **Linux Docker provides a container-based build environment**, whereas **Linux Shell / Windows / macOS** execute commands directly on the host via their respective shells.

| Type | Where scripts run | Suitable scenarios | Limitations to remember |
| --- | --- | --- | --- |
| **Linux Docker** (x64) | Docker build container on an enterprise Linux host | Linux build/test in containers, controlled internal registry/network | Requires Docker/host with sufficient resources; cannot read host files by default. |
| **Linux Docker ARM64** | Docker container on a compatible ARM host | Testing ARM applications, building ARM containers | Verify architecture support, images, and current beta/GA status. |
| **Linux Shell** | **Bash directly on the Linux host** | Pre-installed toolchain, need access to host/specialized hardware | No per-step container isolation; does not support Pipelines Pipes/service containers like Linux Docker. |
| **Windows** | **PowerShell on a Windows host** | Building .NET/Windows-only tools or software requiring Windows | Does not use Linux Docker images, no Pipes/service containers. |
| **macOS** | **Shell on a macOS host** | Licensed macOS/Xcode/codesign toolchain | Host is shared across jobs; manage SDKs, signing material, and cleanup. |

Atlassian's Runner comparison documentation (updated **November 3, 2026**) notes that **Pipes, service containers, and Bitbucket Pipelines SSH keys** are supported on the Docker model, and **not** on shell runners. Caches and artifacts are supported, though OS-dependent caches cannot be shared across platforms. Newly emerging capabilities should be verified against the actual runtime version.

### 5.1. Linux Docker: Relative Isolation

Self-hosted Linux Docker uses Docker to run steps according to `image`. Most familiar behaviors from cloud Docker such as `services`, `caches`, `artifacts`, and `pipe` still apply when properly configured and supported by the runner/runtime.

However:

- The Docker engine resides on an enterprise machine; administrators must maintain and protect the host.
- **The build container cannot automatically see all host files**: host mount access is a capability that must be evaluated separately; some advanced features may allow volume mounts when enabled by plan/version.
- A Docker socket or privileged container configuration can grant deep control over the host; never grant this to untrusted PRs.
- The runner host may store logs, caches, and pulled images; a safe cleanup policy is needed so data from other jobs is not deleted accidentally.

### 5.2. Linux Shell, Windows, and macOS: Direct Execution

With shell runners, scripts use the host environment directly:

- **Linux Shell:** uses Bash; JDK/Gradle/Maven/Git or required tools must **already be installed on the host**.
- **Windows:** uses PowerShell; Linux shell commands like `apt` or `chmod` cannot be copied verbatim.
- **macOS:** uses the macOS shell; Xcode toolchains and code signing permissions must be managed on the host.

Changes outside the build directory, such as installing system-wide packages, creating accounts, modifying PATH, or leaving background processes running, **can affect subsequent steps/builds**. Bitbucket may clean the working directory according to the runner mechanism, but a shell host cannot be treated as a brand-new VM on every run.

**Therefore:** For builds from untrusted code, shell runners carry higher risk than Docker containers; prefer isolated/ephemeral machines, unprivileged accounts, dedicated runners per trust group, and PR input controls.

## 6. Cloud-Hosted vs. Self-Hosted Comparison by Practical Criteria

| Criterion | Atlassian-hosted | Self-hosted |
| --- | --- | --- |
| **Who provides compute?** | Atlassian | Organization provisions host/VM/physical machine |
| **Who updates the host?** | Atlassian operates underlying resources | Team operates OS, agent, runtime, and dependencies |
| **Common execution types** | Linux Docker | Linux Docker, Linux Shell, Windows, macOS |
| **Selected via YAML** | Step does not declare `runs-on` | Step has `runs-on` matching labels |
| **Internal network access** | Not by default; requires separate secure connectivity design | Possible if host/network policy permits |
| **Step isolation** | Container managed by Atlassian | Container on Linux Docker; shell runs directly on host |
| **Pipes/service containers** | Supported per Docker Pipelines support | Supported with Linux Docker; generally **not** with shell runners |
| **Build minutes** | Consumes build minutes per plan and step size | Does not consume build minutes per runner docs |
| **Other costs** | May require purchasing additional build minutes/tier | Host, storage, monitoring, staff; Premium runners/concurrency options may incur fees |
| **Capacity scaling** | Scheduled/managed by Atlassian within quotas | Organization adds machines/runners; still subject to queue/scheduler limits |
| **Specialized hardware** | Limited to cloud images/runtimes | Can use hosts with specialized SDKs, GPUs, devices, or architectures if runner-supported |
| **Secrets responsibility** | Must still secure pipeline tokens | Must secure both tokens **and** the host and runner credentials |
| **Reproducibility** | Standardized Docker images and config | Good when Linux Docker pins images; shell requires strict toolchain management |

### 6.1. Do Not Compare Cost by Build Minutes Alone

For example, suppose a team has 20 repositories running tests together. Cloud build minutes can grow quickly when each PR runs multiple jobs. Self-hosted does not count those minutes against the build-minute quota, but if you buy two machines running 24/7, maintain Docker, apply patches, back up logs, and monitor security, **total cost can still be high**.

Calculations should evaluate **TCO (total cost of ownership)**:

```text
Cloud-hosted TCO
  = plan fee + overage build minutes + integration/management overhead

Self-hosted TCO
  = compute + storage + network + power/energy + operations
    + monitoring/security + potential Premium runner/concurrency fees
```

Do not assign a fixed monetary figure without checking current Bitbucket pricing, service plans, concurrency, and actual usage. **Premium runners** represent a separate feature/billing category from the concept of “operating your own host.”

### 6.2. Do Not Judge Security by Server Location Alone

“Data is on the internal network” is not enough to call self-hosted more secure. If code from an external fork/PR runs under a user with access to private keys or production deployments, placing the runner inside the corporate network can increase risk.

Conversely, cloud-hosted may not be able to reach an internal test DB or hardware. Choose the environment based on **identity, data processed, required permissions, and isolation level** rather than just a cloud/on-premises label.

## 7. How Bitbucket Selects a Runner Using `runs-on` and Labels

Bitbucket Cloud uses the **`runs-on` attribute at the `step` level** to require a runner that has **all listed labels**. When **`runs-on` is omitted**, the step runs on Atlassian infrastructure in the standard cloud-hosted manner.

Common default labels:

| Label | Meaning |
| --- | --- |
| `self.hosted` | Requires the step to run on a **self-hosted runner** |
| `linux` | Linux Docker x64 runner |
| `linux.arm64` | Linux Docker ARM64 runner |
| `linux.shell` | Linux Shell runner |
| `windows` | Windows runner |
| `macos` | macOS runner |
| `ci.private` / `jdk21` | **Illustrative custom label** assigned by an admin to an appropriate runner |

When creating a runner, Bitbucket adds the platform-appropriate label. Custom labels are managed in the UI; for example, `ci.private` does **not** automatically create a private network or grant access permissions. Labels only assist **scheduling**, not security ACLs.

### 7.1. Cloud-Hosted Step — Without `runs-on`

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Unit tests on Atlassian cloud
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify
```

### 7.2. Self-Hosted Linux Docker — With `self.hosted` and `linux`

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  custom:
    verify-on-internal-runner:
      - step:
          name: Maven checks on Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - ci.private
          caches:
            - maven
          script:
            - java -version
            - mvn -B -ntp clean verify
```

This configuration requires an **online runner that has all three labels simultaneously**: `self.hosted`, `linux`, and `ci.private`. If the custom label `ci.private` is not present on any runner, the step will not fall back to the cloud or an arbitrary runner.

The example uses a **custom pipeline** to avoid automatically running scripts on internal machines on every PR. Users should only trigger it when authorized and after the runner has been verified as safe.

### 7.3. Linux Shell — Different Label from Linux Docker, Cannot Use `image` to Install JDK

```yaml
pipelines:
  custom:
    verify-on-linux-shell:
      - step:
          name: Check host Java toolchain
          runs-on:
            - self.hosted
            - linux.shell
          script:
            - java -version
            - git --version
            - echo "Running on Linux Shell host"
```

A Linux Shell runner runs directly on the host. `java` and `git` must **already exist on the host**; simply adding `image: maven:...` does not turn a Linux Shell step into a Docker container.

### 7.4. Windows Runner and macOS Runner

Windows uses PowerShell:

```yaml
pipelines:
  custom:
    inspect-windows:
      - step:
          name: Inspect Windows host
          runs-on:
            - self.hosted
            - windows
          script:
            - Write-Output "Windows runner step"
            - Write-Output $env:COMPUTERNAME
```

macOS uses the host shell:

```yaml
pipelines:
  custom:
    inspect-macos:
      - step:
          name: Inspect macOS host
          runs-on:
            - self.hosted
            - macos
          script:
            - sw_vers
            - xcodebuild -version
```

The macOS example assumes **Xcode command-line tools** are already installed and validly licensed; if not, the final command will fail. Do not use these examples to perform deployments, codesigning, or access production keychains.

### 7.5. A Single Pipeline Can Use Both Environments

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  custom:
    mixed-environments:
      - step:
          name: Public unit tests on Atlassian cloud
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
          artifacts:
            - "target/*.jar"

      - step:
          name: Inspect artifact on internal Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - ci.private
          script:
            - ls -la target
            - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
```

**Meaning:** `runs-on` is **per step**, not automatically applied to the entire pipeline. The first step runs cloud-hosted; the second step runs self-hosted. The JAR file is only available in the later step if the previous step publishes **artifacts** at the right path.

For a multi-module Maven project, the artifact might reside at `service/target/*.jar`; do not leave `target/*.jar` unchanged if that path does not exist. The next step cannot rely on the filesystem of the previous container.

## 8. How Do Repository Runners and Workspace Runners Differ?

### 8.1. Repository Runner

A **repository runner** is managed at the repository level and serves steps for that repository according to valid scope/labels. This is usually the easiest option to limit risk during trial phases:

- Only a single repository is authorized to use the runner.
- Resources face less contention from unrelated teams.
- Easy to correlate runner incidents with a specific repository/run.
- Permissions and auditing can be applied at a narrow scope.

Common UI path:

**Repository → More actions (…) → Settings → Pipelines → Runners → Add runner**.

### 8.2. Workspace Runner

A **workspace runner** is configured at **Workspace settings → Pipelines → Workspace runners** and can be shared across multiple repositories in the workspace according to the corresponding permissions/labels mechanism.

Advantages: shared build machines, load balancing, easier maintenance of a single set of images/toolchains. Risks: one runner receives code from **multiple repositories or different trust groups**, resulting in a larger blast radius and stricter isolation requirements.

**Security note:** Using a workspace runner does not mean every repository should run jobs with production privileges. Runner groups/labels, OS accounts, networks, secret-reading permissions, and deployment approval mechanisms must be segregated.

| Question | Repository runner | Workspace runner |
| --- | --- | --- |
| Scope | One repository | Multiple repositories in the workspace |
| Management location | Repository settings | Workspace settings |
| Who typically chooses it? | Small teams or sensitive repos needing isolation | Organizations with many repositories sharing common toolchains |
| Host-sharing risk | Limited to the repo scope (still across multiple branches/PRs) | Can mix workloads across teams if not segregated |
| Controls needed | Repo permissions, secrets, labels, host | Additionally repo grouping, access control, fairness, isolation, and auditing |

## 9. Registering a Runner: Safe Administration Process

### 9.1. Preparation Before Adding a Runner

Administrators should verify:

1. **Goal**: Why is cloud not suitable? Private network, OS toolchain, hardware, or capacity?
2. **Scope**: Does only one repository or multiple repos need to share it?
3. **Runtime type**: Linux Docker, Linux Shell, Windows, or macOS.
4. **Host**: Supported OS/architecture, RAM/disk/CPU, Docker (if Linux Docker), account/permissions.
5. **Network**: The host can connect to Bitbucket services over HTTPS, image registries/dependency registries, and required internal endpoints.
6. **Security**: Who has permission to push runnable code, what secrets might be present, and where are data/logs stored?
7. **Operations**: Who updates the runner agent, monitors offline status, handles queues, and recovers the host?
8. **Cost**: Compute/VM, storage, network, and Premium runner/concurrency if applicable.

For example, current Atlassian documentation specifies **at least around 8 GB RAM for a Linux Docker x64 host** and **Docker 19.03+**, along with requirements for shell runners. **This is a host requirement**, not the default RAM allocation of a step, and it does not replace checking the latest requirements/versions table.

### 9.2. Creating a Runner in the UI

General steps:

1. Open the appropriate **Repository settings → Pipelines → Runners** or **Workspace settings → Pipelines → Workspace runners**.
2. Select **Add runner**.
3. Select the **System and architecture** matching the host (e.g., Linux Docker x64 or Linux Shell).
4. Give the runner a meaningful name, such as `ci-linux-docker-lab`.
5. Add custom labels if needed, such as `ci.private`, adhering to the naming policy.
6. Click **Next** to view the install/startup command generated by Bitbucket.
7. **Run that command only on the authorized host.** It may contain the runner UUID and OAuth/registration credentials; **never copy it into a PR, public log, lesson, ticket, or unauthorized chat**.
8. Complete the wizard, start the runner, and verify the **online** status in the UI.
9. Only after it is online, add `runs-on` to the YAML of a test repository/branch.
10. Document credential rotation and runner agent update procedures according to organizational guidelines.

**Why does this lesson not provide a fill-in-the-blank `docker run` command?** Atlassian generates a **runner/host-specific configuration command** containing identity and credentials that must not be made public. Use the official command from the wizard; do not take UUIDs/OAuth secrets from internet examples or colleagues.

### 9.3. Linux Docker and Linux Shell Environments Are Prepared Differently

**Linux Docker:**
- Requires Docker engine on the host, pulling the Atlassian runner image, and running the runner container per the wizard command.
- Build steps use images such as `maven:3.9-eclipse-temurin-21`.
- Ensure the Docker socket/container runtime cannot be abused with excessive privileges by PR code.

**Linux Shell:**
- Requires OS, Git, Bash, and a Java runtime matching the current **runner agent** version.
- Java build tasks may require a **different JDK** (e.g., JDK 21) on the host: **the JDK that runs the runner agent is not necessarily the JDK used to compile the project**.
- The runner script/agent runs directly on the host and can be operated as a service per Atlassian documentation.
- Do not expect `services: - docker` or `pipe: ...` to work as they do in Linux Docker Pipelines.

For Windows/macOS, follow Atlassian's dedicated installation pages; do not manually translate Linux commands to PowerShell while ignoring environment differences.

## 10. Network, Permissions, and Security Isolation

### 10.1. Self-Hosted Connects to Private Networks but Does Not Grant Authorization Automatically

Suppose a team needs to download a Maven dependency from the internal registry `registry.corp.example`. Cloud-hosted might not route to this registry. A Linux Docker runner inside the corporate network **can** reach the registry if firewall, DNS, proxy, TLS, and credentials all allow it.

However, **being inside the internal network ≠ having registry permissions**. The build still needs valid authentication, minimal scope, and must not store passwords in code or caches. If traffic must go through a proxy, configure the proxy for the runner/host/Docker according to the guide for the runner type in use.

### 10.2. PR Code Is Potentially Untrusted Input

`bitbucket-pipelines.yml`, `pom.xml`, `build.gradle`, shell scripts, and dependencies can execute commands. If someone with permission to edit a branch/PR modifies a script and the Pipeline runs on a self-hosted host with internal privileges, that code can read env vars, make network calls, or write files within the process's permissions.

Risk is especially high with:
- Forks/PRs from untrusted sources.
- Shell runners shared across multiple repositories.
- Runners with a Docker socket, admin/root privileges, or private deployment credentials.
- Hosts on the same network as databases, production systems, or secret managers.
- Automated deployment steps that run merely on any branch push.

**Preventive measures:**

1. Separate **standard CI runners** from **privileged deployment runners**.
2. Allow only approved pipelines/branches to use runners with internal access; review `bitbucket-pipelines.yml` like source code.
3. Use **repository/branch permissions**, **PR approvals**, and **merge checks** to protect configuration on target branches.
4. Use **deployment permissions** to restrict release environments; do not treat custom labels as permission enforcement.
5. Keep runner hosts in minimal network segments, restricting access to databases and secrets.
6. For shell runners, create a low-privilege user, isolate the machine, and clean state; ideally use ephemeral hosts if workflows allow.
7. Verify image tags/digests and dependencies, and patch OS/Docker/runner regularly.
8. Log what is needed for auditing without leaking tokens or customer data.

### 10.3. Secrets Still Must Be Managed Separately

Common Pipelines variable levels are workspace, repository, and deployment. For sensitive values, use **secured variables** or an organization-supported secret manager. Avoid:

- Committing API tokens, SSH private keys, passwords, or certificates to the repository.
- Printing all of `env` or enabling shell tracing `set -x` when secrets are present.
- Passing production tokens into PR test jobs from untrusted sources.
- Placing secrets in `image` URLs, build artifacts, caches, or logs.

**Note on shell runners:** Bitbucket Pipelines SSH keys, Pipes, and service containers **are not supported in the same way as Linux Docker**; if SSH is required in a shell job, design a separate key issuance/revocation mechanism and control files created on the host.

### 10.4. Runner Labels Are Not Security Permissions

If a user has permission to edit YAML in their PR and specifies `runs-on: [self.hosted, linux, ci.private]`, whether it gets scheduled still depends on the organization's runners/permissions/policies. **The `ci.private` label does not check whether the user is authorized to view sensitive data.**

Do not rely solely on a label like `env.prod` to protect deployments. Combine repository access permissions, PR controls, deployment permissions, network restrictions, and service accounts.

## 11. Resource Management, Concurrency, Queues, and Cost

### 11.1. Cloud-Hosted Step Size

In cloud-hosted, step size determines the compute/memory allocated and can affect build minutes. Heavy builds needing more RAM can use `size` within current capabilities and service plan limits, for example:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Verify with more cloud memory
        size: 2x
        script:
          - mvn -B -ntp clean verify
```

Do not increase `size` merely to mask a memory leak, hanging tests, or oversized dependency downloads. Monitor CPU, memory, duration, and parallel step counts.

### 11.2. Self-Hosted Capacity

With self-hosted runners:

- An 8 GB RAM host cannot handle every type of Docker job/step size; there is also overhead from the OS, runner agent, and service containers.
- A runner only picks up steps matching its labels; lacking a matching runner can cause steps to **queue or fail**.
- Additional online runners with identical labels increase processing capacity within scheduler limits.
- A large job consuming CPU/RAM/disk can slow down or fail other jobs.
- Clean up old Docker images, build artifacts/caches on a governed schedule to avoid running out of disk space.
- Shell runners can leave state on the host; logs/artifacts and caches must have appropriate retention and file permissions.

According to Atlassian Runner documentation, steps typically have time and queue limits, such as **120 minutes/step** and a maximum wait time of **2.5 hours** at the time the documentation was referenced. Do not build SLAs solely on those figures; check current quotas, plans, and versions.

### 11.3. Premium Runners Are an Additional Feature/Billing Tier

In 2026, Atlassian describes **Premium runners** with capabilities such as priority queues, runner groups, custom storage, automatic updates, concurrency management, and extended resource limits. Some features require a newer runner agent version and may be billed based on **concurrency limit**.

Therefore, three concepts must be kept separate:

1. **Cloud-hosted build minutes** — step execution time on Atlassian infrastructure under the billing model.
2. **Self-hosted runner build minutes** — not deducted from the build-minute quota per documentation.
3. **Host costs and Premium runner/concurrency fees** — may still apply even though cloud minutes are not deducted.

## 12. Share One Pipeline or Split Steps by Environment?

You do not have to run the **entire pipeline** on the same runner type. Since `runs-on` is a **step** property, you can combine them:

| Task | Usually suitable environment | Reason |
| --- | --- | --- |
| Lint/format + unit tests without private services | Cloud-hosted | Low maintenance, reproducible environment. |
| Java/Maven build using public dependencies | Cloud-hosted or self-hosted Linux Docker | Choose based on build minutes/capacity and policy. |
| Integration test requiring VPC-only private services | Self-hosted Linux Docker on authorized network | Internal connectivity when appropriate firewall/DNS/credentials exist. |
| PowerShell/Windows toolchain tests | Self-hosted Windows | Requires Windows runtime. |
| macOS/Xcode build | Self-hosted macOS | Requires macOS/Xcode SDK. |
| Build Linux Docker image with Pipes/service containers | Cloud-hosted or self-hosted Linux Docker | Shell runners lack equivalent Docker features. |
| Production deployment | Separately controlled step/environment | Requires deployment permissions, review, and commit verification. |
| External/untrusted PR | Prefer isolated, low-privilege environment | Do not put PR code directly on sensitive hosts. |

**Strategy example:** PRs run isolated tests on the cloud; only after a PR is reviewed and merged per process is a **custom/deployment step** permitted on a self-hosted runner accessing the internal registry. Triggers, permissions, commit, and results must be verified before deploying—never assume a merge automatically authorizes deployment.

## 13. Common Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No runners online | Agent not started, crashed, network/proxy cannot reach Bitbucket | Open Runners UI, check host service, logs, and HTTPS connectivity. |
| Step reports no compatible runner found | Wrong `runs-on` label, confusing `linux` with `linux.shell`, runner in different scope | Compare each label against online runners in the actual repository/workspace. |
| Step always runs on Atlassian cloud | Missing `runs-on` on the step needing self-hosted | Place `runs-on` **at the right step level**; check pipeline selector. |
| Step queues for a long time | All matching runners are busy, concurrency/queue constraints | Check busy/queued status, host resources, and quotas. |
| Step runs on wrong OS | Missing/wrong platform label; runtime not distinguished | Specify `linux`, `linux.shell`, `windows`, or `macos` accurately. |
| `mvn: command not found` on Linux Shell | Maven not installed on host/PATH | Install approved toolchain or use a Docker runner with a Maven image. |
| `java: command not found` on shell runner | Build JDK not installed on host | Distinguish runner agent runtime from application Java; check PATH/toolchain. |
| `image` does not install tools on Windows | Windows shell does not use Linux Docker images | Install tools directly on the Windows host and adjust PowerShell script. |
| Pipes or service container fail on shell | Docker features not supported on shell runners | Move step to Linux Docker or redesign with a controlled host service. |
| Docker build container cannot read host files | Container is isolated, files not mounted/copied | Use artifacts or approved file-transfer methods; do not expose Docker socket broadly. |
| Docker image pull fails | Blocked registry, proxy, TLS, or missing credentials | Check host proxy/registry access and least-privilege token. |
| Self-hosted build fails due to full disk | Accumulated caches, images, or logs | Clean up per managed schedule without deleting active job files. |
| One shell job breaks the next job | Tools/global state altered, lingering background processes | Separate hosts, restrict permissions, and sanitize environment after steps. |
| Cloud build cannot connect to private DB | Cloud does not route into corporate network automatically | Choose self-hosted with proper network or integrate an approved secure connection. |
| Repo has an online runner, but another repo's step does not run | Runner registered at repository level only or wrong scope | Check repository runner vs. workspace runner. |
| Cloud job succeeds, self-hosted job fails | Different image/toolchain/network/cache/OS | Compare versions, DNS, auth, variables, filesystem, and runner logs. |
| PR build is green, but merge is still blocked | Missing approvals, tasks, or other merge checks; user lacks merge rights | Check PR checklist, branch restrictions, and policy enforcement. |
| Self-hosted does not deduct build minutes, yet bill increases | Compute costs or Premium runners/concurrency | Check billing settings and usage breakdown per category. |

**Troubleshooting workflow:** First determine **where this step is supposed to run**; next check **runner labels/scope/online state**; then verify **runtime, toolchain, network, permissions**; finally inspect build logs and the merge checklist. Do not react by enabling Admin or disabling TLS just to “make it work.”

## 14. Lab Exercise: Choosing an Environment per Step

### 14.1. Scenario

Assume a team has a private repository `nhom-san-pham/api-service-lab` using Java 21/Maven. There are two environments:

- **Atlassian-hosted** for unit tests that do not need internal systems.
- **Self-hosted Linux Docker** used in the lab, with labels `self.hosted`, `linux`, `ci.private` and connectivity to a test internal registry (if approved by the administrator).

Goal: demonstrate that two steps can run on **two different types of infrastructure** while both are displayed together in Bitbucket Pipelines.

### 14.2. Part A — Preparation and Reading YAML

1. Confirm you have been granted access to the lab repository.
2. Open **Repository settings → Pipelines → Runners**, and check that the lab runner is online along with its actual labels.
3. If no runner exists, do not install one on a production host; request a lab environment from the administrator.
4. Put the YAML from **Section 7.5** on a test feature branch after verifying the Maven project builds a JAR.
5. In the PR, reviewers should clearly see that step one **has no `runs-on`**, and step two has all required labels.
6. Do not add production tokens or commands accessing a private DB to the lab exercise.

### 14.3. Part B — Observing Results

1. Run the custom pipeline `mixed-environments` when authorized.
2. View **Pipelines run**: Step 1 runs unit tests on Atlassian infrastructure.
3. View Step 2: match the selected runner against the **Runners** page (runner name/labels/status).
4. Confirm the artifact is passed from step one to step two; if no JAR is present, check the `target` path.
5. Record queue wait time, logs, exit status, and differences in network/toolchain.
6. If the runner is offline or lacks the matching label, document the situation and explain it—**do not fake labels to bypass controls**.
7. Observe that the build status remains attached to the commit for reviewers to inspect, even though the two steps ran on two different infrastructures.

### 14.4. Part C — Selection Scenarios

| Scenario | What should be used? | Reason |
| --- | --- | --- |
| Java PR needing only JDK and public Maven registry | Cloud-hosted | No need to manage a host yourself. |
| Integration test needing a private package service | Self-hosted Linux Docker with proper network policy | Can reach internal services when authorized. |
| Build a Windows desktop application | Self-hosted Windows | Requires Windows tools/PowerShell. |
| Test iOS/macOS with Xcode | Self-hosted macOS | Requires macOS environment and SDK. |
| Pipeline using Docker service and Bitbucket Pipe | Cloud-hosted or self-hosted Linux Docker | Shell runners lack equivalent Docker features. |
| PR from untrusted fork, runner holds production secrets | **Do not** run directly on the privileged runner | Separate unprivileged CI and require approval after review. |

### 14.5. Evaluation Report

```text
Repository / PR: [lab name and ID]
Step 1:
  - runs-on: [none]
  - execution: Atlassian-hosted
  - image / JDK: [tag, java -version]
  - build result: [PASS/FAIL]
Step 2:
  - runs-on: [self.hosted, linux, ci.private]
  - runner scope: [repository/workspace]
  - runner name & state: [verified in UI]
  - artifact received: [yes/no, path]
Networking:
  - public dependencies: [accessible or not]
  - lab private registry: [test only if authorized]
Security:
  - secrets: [variable names if any, do not record values]
  - runner privilege: [how restricted]
  - PR/branch policy: [reviews and merge checks]
Operations:
  - queue wait, CPU/RAM/disk: [recorded]
  - cost: [cloud minutes vs. self-hosted infra]
Conclusion: [which environment for which step and why]
```

## 15. Self-Check Questions

1. Distinguish Bitbucket Pipelines from the execution environment of each step.
2. When a step does not have `runs-on`, where does it normally run?
3. Does a self-hosted runner move the repository off Bitbucket Cloud?
4. How do Linux Docker and Linux Shell differ in isolation and how JDK is provided?
5. Which runners support Pipes and service containers in Atlassian's comparison?
6. How does `runs-on: [self.hosted, linux]` differ from `runs-on: [self.hosted, linux.shell]`?
7. Why does an online runner with label `linux` still fail to pick up a step also requiring `ci.private`?
8. Does a repository-level runner automatically serve every repository in the workspace?
9. Why does self-hosted not consume cloud build minutes yet still incur costs?
10. Why should the runner label `env.prod` not be treated as permission to deploy?
11. For PRs from untrusted sources, what is the risk of running directly on a shell runner in the production network?
12. Why can a single pipeline run one step on Atlassian and another step on your own machine?
13. When moving from cloud to Linux Shell, does `image: maven:...` automatically install Maven/JDK?
14. If you run a Windows job using Bash/Linux commands, what problem will occur?
15. When a runner is offline, which layers should you check before editing YAML?
16. If merge checks have not passed, does switching to a self-hosted runner bypass them?

## 16. Completion Checklist

- [ ] I understand that Pipelines orchestrates work and runners execute each step.
- [ ] I can distinguish Atlassian-hosted and self-hosted regarding infrastructure, permissions, and operations.
- [ ] I can identify Linux Docker, Linux Shell, Windows, and macOS runners.
- [ ] I know cloud-hosted typically omits `runs-on`, while self-hosted requires `runs-on` and labels.
- [ ] I correctly use `self.hosted`, `linux`, `linux.shell`, `windows`, and `macos` labels.
- [ ] I know how a repository runner differs from a workspace runner in scope and risk.
- [ ] I know how to use Docker images in cloud/Linux Docker without relying on them to install tools for shell runners.
- [ ] I know shell runners lack the same isolation/Pipes/service containers as Docker.
- [ ] I can distinguish build minutes, host TCO, and Premium runner/concurrency billing.
- [ ] I understand how to inspect online status, labels, and runner queue errors.
- [ ] I do not use highly privileged internal runners for untrusted PR code.
- [ ] I manage secured variables, deployment permissions, and network access separately.
- [ ] I know how to pass artifacts between steps even across two different infrastructures.
- [ ] I know a green pipeline does not replace code review, branch restrictions, or merge checks.
- [ ] I can justify runner selection for at least three practical scenarios.

**Conclusion:** **Cloud-hosted** is optimal when you need standardized, easy-to-deploy CI without operating build machines. **Self-hosted** fits when you need specialized operating systems, toolchains, networks, or hardware, provided the team can manage operations and security isolation. In Bitbucket Cloud, the decision is made **per step via `runs-on`**, not by changing where the repository is stored. Choose based on **actual requirements, least privilege, reliability, and total cost**, while keeping PR reviews, merge checks, and releases under control.

## Official References

- [Runners — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Bitbucket Runners Comparison — Atlassian Support, 03/11/2026](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Adding a new runner in Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/)
- [Configure your runner in bitbucket-pipelines.yml — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Set up runners for Linux Docker — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/)
- [Set up runners for Linux Shell — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Set up runners for Windows — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Set up runners for macOS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Step options: runs-on — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Configure a runner to use a proxy — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-runner-to-use-a-proxy/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
