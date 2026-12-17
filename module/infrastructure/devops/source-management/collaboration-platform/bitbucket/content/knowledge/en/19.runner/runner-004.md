# Labeling and Routing Steps with `runs-on`

## 1. Lesson Objectives and Practical Scenario

In a repository using **Bitbucket Cloud**, a team may want to run unit tests on Atlassian-hosted machines, run integration tests requiring access to internal systems on a **self-hosted Linux Docker runner**, compile Windows applications on a **Windows runner**, and test macOS applications on a **macOS runner**. These machines differ in CPU, tools, and trust level. How does Bitbucket know **which step must go to which type of machine**?

The answer lies in the **`runs-on`** property of each `step` in `bitbucket-pipelines.yml`. You specify a set of **runner labels**, and Bitbucket finds a registered, available runner that **carries every one of those labels**. However, labels are purely a **work routing mechanism**: they do not authenticate whether someone is authorized to deploy, do not replace network isolation, and do not guarantee the machine has all dependencies the script needs.

This lesson belongs to the **Runner** chapter of the `COLLABORATION_BITBUCKET` module — organizing collaboration with workspaces, Git repositories, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and team change/release security.

After this lesson, you will be able to:

1. Distinguish Bitbucket-hosted builds from **self-hosted repository/workspace runners**.
2. Identify **platform labels** `self.hosted`, `linux`, `linux.shell`, `linux.arm64`, `windows`, `macos`; create meaningful custom labels.
3. Use `runs-on` **at the right step level** for routing, understanding **all-label matching (AND)** rather than OR or order-based priority.
4. Design hybrid pipelines: standard steps on Atlassian infrastructure and dedicated steps on lab runners.
5. Diagnose three root-cause groups: **no matching runner**, **runner offline**, and **matching runner busy/queued**.
6. Understand constraints across **Linux Docker**, **Linux Shell**, **Windows PowerShell**, **macOS Shell**, and **ARM Docker**.
7. Separate routing from authorization: a runner labeled `env.prod` **does not automatically become a security gate**.
8. Practice comparing expectations vs. observations using a lab repository without exposing runner registration tokens.

> **Scope:** Applies to **Bitbucket Cloud Pipelines** at https://bitbucket.org, not Bitbucket Data Center/Server. Workspaces, runner labels, branches, and machines in examples are illustrative. Only register runners on infrastructure you manage when authorized; you do not need to install or run a real runner to learn the lesson syntax.

## 2. What Is a Runner and Why Use Self-Hosted?

### 2.1. Two Places to Run a Step

| Mode | Execution machine | How selected | When suitable |
| --- | --- | --- | --- |
| **Bitbucket-hosted step** | Infrastructure operated by Atlassian. | Typically a step **omitting `runs-on`**. | Routine lint/test/build without specialized environment needs. |
| **Self-hosted step** | Organization-managed machine/VM/host registered as a runner. | `runs-on` contains matching runner labels, starting with `self.hosted`. | Windows/macOS builds, special hardware, internal dependencies, or infrastructure/network control requirements. |

Self-hosted runners still use the **Bitbucket Pipelines** orchestrator: YAML files, triggers, logs, and build statuses remain inside the Bitbucket workflow; **scripts execute on private infrastructure**. Atlassian currently states self-hosted runner build minutes are not billed as Bitbucket-hosted build minutes, **but the organization still pays VM/hardware, operational, security, and potential Premium/concurrency runner feature costs**. Do not equate “no build minutes billed” with “completely free.”

### 2.2. Repository-Scoped or Workspace-Scoped Runner?

| Runner type | Registration scope | Routing consequence |
| --- | --- | --- |
| **Repository runner** | Registered to a specific repository. | Serves pipelines of that repository only, limiting sharing scope. |
| **Workspace runner** | Registered to a workspace. | Can serve multiple repositories in the workspace per access and runner configuration. |

**Do not confuse:** A workspace runner is not synonymous with a **runner group**, and a custom label does not make a runner “belong exclusively” to a repository. If a single workspace runner carries `ci.general` and multiple repos use that label, the runner can accept steps from multiple repos per platform policy.

**Runner groups** and certain advanced options (such as priority queues/automation/concurrency) may belong to **Premium runners** features; depend on them only when the workspace has confirmed entitlement and runner versions per Atlassian documentation.

### 2.3. A Step Is Assigned to One Matching Runner

A runner executes one matching step per platform mechanics; you can operate multiple runners with identical labels to increase throughput. The scheduler does not guarantee picking a **specific host** when multiple machines satisfy the requirements. Therefore:

- Need a **machine type/capability** → use appropriate labels.
- Need to run on **one specific host due to data state** → design a dedicated environment/runner instead of inferring location solely from label names.
- Need to preserve data between steps → use **artifacts, caches, or managed services**, not reliance on steps landing on the same host.
- Need production authorization → use **deployment permissions, branch restrictions, cloud roles, and reviews**; labels do not grant authorization.

Source: [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/) and [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/).

## 3. Platform Labels and Custom Labels

### 3.1. Platform Labels Must Match Runner Type

When creating a runner, Bitbucket automatically attaches **`self.hosted`** and an environment-type label. Common types:

| Runner type | Core labels needed in `runs-on` | Notes |
| --- | --- | --- |
| **Linux Docker x86_64** | `self.hosted`, `linux` | Runs step inside a container using an appropriate image. |
| **Linux Docker ARM64** | `self.hosted`, `linux.arm64` | Requires ARM-compatible images; `atlassian/default-image:4` or newer supports ARM per Atlassian. |
| **Linux Shell** | `self.hosted`, `linux.shell` | Scripts run directly in shell on host, **not a Linux Docker runner**. |
| **Windows** | `self.hosted`, `windows` | Scripts run in PowerShell on the Windows runner. |
| **macOS** | `self.hosted`, `macos` | Scripts run in shell on the macOS runner. |

**Very common mistake:** Writing only:

~~~yaml
runs-on:
  - self.hosted
  - ci.special
~~~

...and expecting a **Windows or Linux Shell** runner. When **no platform label is specified**, the scheduler defaults to treating the step as **Linux Docker** and looks for a matching runner. Even if a Windows runner has `ci.special`, it does not match the implicitly assumed `linux`. For clarity and to avoid environment mismatches, **always explicitly declare `self.hosted`, the platform label, and custom labels**.

Labels like `linux.shell` and `linux` are not interchangeable. Changing a label in YAML **does not convert** a Linux Docker runner into a Linux Shell runner. To change runtime type, you need a runner **registered with that exact type**, meeting prerequisites and proper configuration.

Source: [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/) and [KB — No online runner matches the required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/).

### 3.2. Naming Custom Labels

**Custom labels** distinguish runners **of the same platform type** by capability, location, or operational policy:

| Example label | Team convention meaning | Note |
| --- | --- | --- |
| `ci.general` | Linux Docker runner for routine builds/tests. | Does not imply access to secrets. |
| `team.payments` | Host managed/prioritized by payments team. | Only takes effect if the runner carries the label. |
| `pool.arm` | ARM pool for CPU architecture testing. | Must still include `linux.arm64`. |
| `build.windows` | Windows host with approved toolchain. | Must still include `windows`. |
| `test.macos` | macOS host for application testing. | Must still include `macos`. |
| `network.internal` | Host has network routing to an internal dependency. | Does not grant network permissions or credentials by itself. |
| `env.staging` | Runner operated for staging tasks. | Does not replace `deployment: staging` or environment ACLs. |

According to Atlassian's runner-creation documentation, custom labels:

- Use **lowercase letters, digits, and dots (`.`)**; avoid spaces, hyphens, underscores, or accented characters.
- Can be configured up to **10 custom labels per runner** per documented limits.
- Are optional if runner type alone is sufficient distinction.
- Are **scheduler metadata**, not logical expressions, regexes, Git tags, or secrets.

Do not invent pseudo-platform labels (`linux.shell`) to “force” the scheduler onto a Windows runner; platform labels are fixed by runner type. Maintain **naming conventions, owners, capability docs, and periodic review schedules** to avoid proliferation of synonymous labels.

### 3.3. Label Based on Verifiable Capabilities

If you attach `tool.java17`, verify Java 17 actually exists in the **environment the script uses**: on Linux Docker, the toolchain may live inside the **image**, not the host; on Linux Shell, the toolchain lives on the **host**.

Therefore, a label like `tool.java17` only makes sense when the team actually manages that capability on the runner/image and verifies it with smoke tests. A `gpu` label does not conjure a GPU inside a container either; host runtimes, drivers, and container device access must be properly configured.

## 4. `runs-on` Matching Mechanics: **AND**, Never OR

### 4.1. Where to Put `runs-on`?

`runs-on` is a property of **`step`** in `bitbucket-pipelines.yml`:

~~~yaml
pipelines:
  custom:
    lab-runner-check:
      - step:
          name: Smoke on self-hosted Linux Docker
          runs-on:
            - self.hosted
            - linux
            - ci.general
          script:
            - echo "Step reached a Linux Docker runner with ci.general"
~~~

A list of labels in `runs-on` means **all of them must match**. Bitbucket searches for an **available runner holding every listed label** within the appropriate registration scope. Label ordering **does not** establish priority and does not express “try this label, and if unavailable, pick that label.”

### 4.2. Matching and Non-Matching Examples

Suppose a lab repository has three registered/online runners:

| Runner | Type | Available labels (summary) |
| --- | --- | --- |
| `R-L1` | Linux Docker | `self.hosted`, `linux`, `ci.general`, `team.payments` |
| `R-L2` | Linux Docker | `self.hosted`, `linux`, `ci.general`, `network.internal` |
| `R-W1` | Windows | `self.hosted`, `windows`, `build.windows` |

| `runs-on` in step | Eligible runner | Interpretation |
| --- | --- | --- |
| `[self.hosted, linux]` | R-L1 and R-L2. | May pick **any matching and available runner**. |
| `[self.hosted, linux, ci.general]` | R-L1 and R-L2. | Shared custom label does not pin to a single host. |
| `[self.hosted, linux, ci.general, team.payments]` | R-L1. | All requirements exist on R-L1. |
| `[self.hosted, linux, ci.general, network.internal]` | R-L2. | Requires an additional network capability. |
| `[self.hosted, linux, team.payments, network.internal]` | **None.** | Two custom labels split across **two different machines** do not form a match. |
| `[self.hosted, windows, build.windows]` | R-W1. | Exact Windows runner type. |
| `[self.hosted, linux, build.windows]` | **None.** | A Windows custom label does not turn a host into Linux Docker. |
| `[self.hosted, ci.general]` | Linux Docker via default platform label. | Avoid ambiguity; specify `linux` explicitly. |

### 4.3. No OR Operator or Fallback in the List

Wrong idea:

~~~yaml
# Does NOT mean "pick linux OR windows".
runs-on:
  - linux
  - windows
~~~

The list above requires **both** platforms simultaneously and will never match a normal runner. If cross-OS CI is needed, define **separate steps** (possibly parallel), each with its own platform label; if only one of the two is needed, design **verifiable pipeline selection or configuration conditions**, never relying on label order.

### 4.4. What If `runs-on` Is Omitted?

For a normal step:

~~~yaml
- step:
    name: Default hosted smoke
    script:
      - echo "Runs on Bitbucket-hosted infrastructure"
~~~

Omitting `runs-on` means the step **does not request a self-hosted runner** and will run on Bitbucket Cloud infrastructure per supported step/runtime settings. **It does not automatically pick an idle self-hosted runner to save costs.** Within one pipeline, you can intentionally combine hosted and self-hosted steps.

Source: [Atlassian — Step options: Runs-on](https://support.atlassian.com/bitbucket-cloud/docs/step-options/).

## 5. Registering and Labeling a Runner via the Bitbucket UI

### 5.1. Pre-Registration Checks

- Hold repository/workspace admin rights matching the runner scope.
- Have an **organization-managed machine/VM** with adequate OS, CPU/RAM, and Docker/Git/Java/PowerShell/Bash for the **runner type**.
- Plan network egress, proxy/firewall, and runner runtime updates.
- Designate runner operators, patching schedule, offline recovery, and log retention.
- Prepare the list of **required labels** and their justification; never attach production labels to lab hosts.
- Determine whether untrusted PR code can execute, and if so, ensure **this runner holds no production secrets or high-privilege network access**.
- For workspace runners, understand which repos are authorized to share the host before granting access.

### 5.2. Creating a Repository Runner

1. Open the lab repository on Bitbucket Cloud.
2. Go to **Repository settings → Pipelines → Runners**.
3. Select **Add runner**.
4. Choose **OS/runtime type**, e.g., **Linux Docker x86_64**; do not select Linux Shell if the host is prepared for Docker runtime.
5. Give it an operationally clear name, e.g., `runner-lab-linux-01`. **The display name does not automatically become a custom label.**
6. Enter valid custom labels, e.g., `training.ci`; Bitbucket adds `self.hosted` and the appropriate platform label.
7. Use the install/start instructions **generated by Bitbucket right inside that UI** for that runner type; keep registration tokens/credentials secret.
8. Start the runner on an approved machine and confirm **Online** status in the Runners list.
9. Run a smoke pipeline with matching `runs-on`; inspect logs and verify it actually executed in the lab environment.

Never copy a **runner startup command with a real token** into Markdown, PRs, Slack, or public docs. Runner registration/authentication tokens are sensitive data; all examples in this lesson intentionally omit credential-bearing registration commands.

### 5.3. Creating a Workspace Runner

1. Go to **Workspace settings → Pipelines → Workspace runners**.
2. Select **Add runner**, runtime type, name, and custom labels.
3. Install on the host per Bitbucket's generated command, storing secrets in a secret manager.
4. Verify status and review **which repositories can dispatch steps** to the runner.
5. Only assign labels/scopes matching the trust level of those repos; never use a workspace runner holding production secrets to process all PRs.

**Do not treat repository runners and workspace runners as identical in permissions or scope.** Decide which to use based on operational ownership, resource sharing, and trust boundaries.

### 5.4. Notes on Runner Version and Premium Features

Features such as runner groups or flexible concurrency levels may require **Premium runners** and a minimum runner version specified by Atlassian at the time of use. If a project only uses standard `runs-on`/labels, **you do not need to create a group just to run learning examples**. Before upgrading, review changelogs, runtime support, and version consistency across the pool.

Source: [Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/) and [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 6. YAML Example Routing Linux Docker and Cloud in the Same Pipeline

### 6.1. A Two-Step PR Workflow

~~~yaml
image: atlassian/default-image:5

pipelines:
  pull-requests:
    '**':
      - step:
          name: Public-code smoke on Bitbucket-hosted infrastructure
          script:
            - test -s README.md
            - echo "Hosted PR check complete"

      - step:
          name: Integration smoke on lab Linux Docker runner
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - test -s README.md
            - echo "Self-hosted integration smoke complete"
~~~

**Prerequisites:** The lab repo has a non-empty `README.md`, Pipelines is enabled, an **Online Linux Docker runner** carries custom label `training.ci`, and the image supports the runner's architecture. Step one runs on Atlassian infrastructure; step two requires **all labels** and runs on the private runner.

**Do not use this machine for PRs from untrusted sources** if the host holds secrets/internal network access. Routing execution via `runs-on` does not make scripts safe by itself.

### 6.2. Manual Custom Pipeline for Label Testing

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    check-runner-routing:
      - step:
          name: Confirm Linux Docker runner selection
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - echo "Selected a compatible lab runner"
            - uname -s
            - uname -m
            - test -s README.md
~~~

`custom` is suitable if you do not want label tests running on every push. Users with appropriate **Write** permission can launch it from **Pipelines → Run pipeline** and select the lab branch. **A custom pipeline is not automatically a PR pipeline**: it does not inherently carry merge-result context or PR variables like `BITBUCKET_PR_ID` in all cases.

Do not print all environment variables to “verify which host it ran on”; log OS/architecture or non-sensitive metadata. If you need to identify the exact physical runner, check run/runner details in the UI and authorized host management tools.

## 7. Routing Examples by Platform Type

### 7.1. Linux Shell Runner

~~~yaml
pipelines:
  custom:
    linux-shell-smoke:
      - step:
          name: Linux Shell only
          runs-on:
            - self.hosted
            - linux.shell
            - training.shell
          script:
            - echo "Linux Shell runner"
            - uname -s
            - test -s README.md
~~~

**Note:** `linux.shell` runs **in the host's shell**; do not rely on a Docker image to supply dependencies. Git, Bash, and the right Java/runtime version per current runner docs are required.

### 7.2. Linux Docker ARM64 Runner

~~~yaml
image: atlassian/default-image:4

pipelines:
  custom:
    arm64-smoke:
      - step:
          name: Linux ARM64 Docker
          runs-on:
            - self.hosted
            - linux.arm64
            - training.arm
          script:
            - uname -m
            - echo "ARM64 runner selected"
~~~

Run only when an ARM64 runner is registered and the image has an ARM build. Atlassian recommends `atlassian/default-image:4` **or newer** for ARM. Never assume an x86_64 Docker image runs unmodified on ARM; verify manifests and dependencies.

### 7.3. Windows PowerShell Runner

~~~yaml
pipelines:
  custom:
    windows-smoke:
      - step:
          name: Windows runner only
          runs-on:
            - self.hosted
            - windows
            - training.win
          script:
            - >-
              Write-Host 'Windows PowerShell step';
              Write-Host $env:COMPUTERNAME
~~~

Windows runners execute with PowerShell, not Bash `uname`. Atlassian suggests **folded YAML style** when PowerShell commands contain special characters. Verify the Windows runner has PowerShell/Git and suitable permissions. Windows file paths/scripts may differ from Linux.

### 7.4. macOS Shell Runner

~~~yaml
pipelines:
  custom:
    macos-smoke:
      - step:
          name: macOS runner only
          runs-on:
            - self.hosted
            - macos
            - training.macos
          script:
            - echo "macOS shell runner"
            - uname -s
            - uname -m
~~~

A macOS runner is useful for toolchain/platform-specific testing, but having the `macos` label does not automatically install Xcode or guarantee licenses/SDKs. Operators must manage the host and permissions per policy.

### 7.5. Do Not Assume Linux Docker Features Work on Every Runner

| Capability | Linux Docker runner | Linux Shell / Windows / macOS Shell |
| --- | --- | --- |
| Runs inside the step's Docker image | Yes, per supported platform/image. | **Does not run the step in a Docker container via the same mechanism**. |
| Pipes and service containers | Yes per supported features. | Not supported like Linux Docker per Atlassian docs. |
| Bitbucket Pipelines SSH keys | Yes per supported features. | Unsupported per shell runner limitations list. |
| `size` memory/CPU allocation | Effective within Docker runtime scope. | Does not cap host RAM via `size` like containers; governed by host. |
| State across steps | Corresponding container isolation. | Shared host shell environment; system-wide changes can affect later steps. |
| `uname` / PowerShell tools | Linux shell inside container. | Differs by OS/shell; do not copy commands across all platforms. |

**Safety:** Direct shell runners can leave side effects on the host, such as installing global packages or modifying files outside the build directory. The runner attempts to clean the build area, but **does not guarantee removing all system changes**. Restrict untrusted PRs and use dedicated hosts.

Source: [Set up Linux Shell runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/), [Set up Windows runners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/), and [Bitbucket runners comparison](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/).

## 8. What Happens When a Runner Is Busy, Offline, or Unmatched?

### 8.1. Scheduler Decision Flow

~~~mermaid
flowchart TD
    STEP["Pipeline step with runs-on"] --> NORM["Normalize label set: self.hosted + platform + custom"]
    NORM --> AVAILABLE{"Does any runner in repo/workspace scope carry ALL labels?"}
    AVAILABLE -- "No" --> BAD["No matching runner: routing error"]
    AVAILABLE -- "Yes" --> ONLINE{"Is a matching runner Online?"}
    ONLINE -- "No" --> OFF["Runner offline: check host/agent/network"]
    ONLINE -- "Yes" --> FREE{"Does a matching runner have capacity for work?"}
    FREE -- "No" --> QUEUE["Step queues, waiting for capacity/concurrency"]
    FREE -- "Yes" --> EXEC["Assigned to a matching runner"]
    QUEUE --> FREE
    EXEC --> LOG["Script runs; build status/logs saved"]
~~~

**Distinguish two messages:**

- **No online runner matches the required labels**: verify runner registration, label spelling, platform, scope, and Online status. Per Atlassian docs, the step can **fail** if no matching online runner exists.
- **Matching runner Online but busy / concurrency limited**: the step can **enter the queue** to wait for a matching runner to become free.

Never address “no matching runner” by increasing `max-time`; likewise, never resolve busy queues by randomly editing labels and ignoring the actually required platform type.

### 8.2. Operational Limits to Know

Atlassian documentation notes several runner limits:

| Factor | Practical meaning |
| --- | --- |
| **Step execution time** | Maximum limit of **120 minutes/step** per runner docs. |
| **Queue wait time** | A step can queue up to **2.5 hours** per published limits. |
| **Workspace queue capacity** | Self-hosted runner step queue has a cap, e.g., **1,000 steps** per docs; when full, new steps may fail. |
| **Concurrency** | Depends on available runners, host resources, runner plan, and configured concurrency limits. |
| **Premium runners** | May offer runner groups and advanced concurrency/priority queues, requiring matching config/plan/runner version. |
| **Host capacity** | CPU, RAM, disk, Docker daemon, network, and dependency reachability determine stability. |

Limits/entitlements can change across releases and plans. **Consult the admin page and latest Cloud docs** before calculating capacity or promising SLAs; avoid relying on fixed numbers in a study guide for production sizing.

### 8.3. Observing Queues and Runner Load

1. Go to **Workspace settings → Pipelines → Workspace runners** if authorized.
2. Check **Queue analytics / Steps in queue** where UI and plan support them.
3. Record runner Online/Offline status, waiting step count, and wait duration.
4. Correlate runner/host logs (only when authorized), CPU, RAM, disk, and network connectivity.
5. Check runner version, concurrency limits, and whether multiple repos share the workspace runner.
6. Compare build numbers and commit SHAs of queued steps; **never** claim an old build tested a new commit.

**Note:** If a runner carries a very narrow custom label and is busy, other runners **lacking all labels** cannot pick up that step. To improve throughput, add runners with the **exact needed capability and trust level** rather than adding inaccurate labels to trick the scheduler.

Source: [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/) and [Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/).

## 9. Design Labels Around Capabilities, Not Script Wishes

### 9.1. Manageable Grouping Pattern

A workspace running multiple CI styles can select labels along **three independent dimensions**:

| Dimension | Example | How to verify |
| --- | --- | --- |
| **Platform (mandatory)** | `linux`, `windows`, `macos`. | Runner type registered in Bitbucket. |
| **Purpose/pool** | `ci.general`, `pool.arm`, `test.ui`. | Host/image capabilities and owner. |
| **Network/environment boundary** | `network.internal`, `env.staging`. | Actual routes, firewalls, and policies; labels alone do not enforce ACLs. |

Suppose Linux Docker Runners:

~~~text
Runner A:
  labels = self.hosted, linux, ci.general, team.checkout
  image/runtime = Docker x86_64
  allowed network = isolated lab

Runner B:
  labels = self.hosted, linux, ci.general, network.internal
  image/runtime = Docker x86_64
  allowed network = approved integration environment

Runner C:
  labels = self.hosted, linux.arm64, pool.arm
  image/runtime = Docker ARM64
  allowed network = isolated lab
~~~

**Do not** attach `network.internal` to Runner A just to make YAML pass if A actually lacks that route; likewise, do not attach `linux` to Runner C when its real runner type is ARM and its platform label is `linux.arm64`.

### 9.2. Avoid Overly Generic Labels

When every runner carries `ci.general`, writing:

~~~yaml
runs-on:
  - self.hosted
  - linux
  - ci.general
~~~

...can pick any available Linux Docker runner bearing that label. This works for a **fully interchangeable pool** in terms of capability and trust boundary. However, if only one machine has access to a private dependency, **do not** use a generic label for integration tests needing that network path; create a runner group with equivalent environments and the right custom label.

### 9.3. Avoid Hostname-Bound Labels Unless Truly Necessary

A label like `host01` limits CI scalability: every step requesting it waits on `host01` even when other capable machines sit idle. If a step **must** run on a single host to operate special hardware, document the single-point-of-failure risk. Otherwise, use **capability labels** like `test.macos` or `ci.general` to form an interchangeable pool.

### 9.4. Maintain a Label Registry

| Attribute | What to document |
| --- | --- |
| Label | `training.ci`. |
| Runner type | Linux Docker x86_64. |
| Scope | Repository or workspace. |
| Owner | DevOps/CI team. |
| Guaranteed capabilities | Toolchains, Docker/image compatibility, RAM/network. |
| Trust level | Whose PRs can run, what internal rights exist? |
| Runner count/HA | How many machines match, and what redundancy exists? |
| Routing verification | Smoke YAML, build ID, expected host platform. |
| Review date | On runner upgrades, host changes, network or policy updates. |

Consistent label names make YAML code reviews clear: reviewers understand why a step demands `network.internal` or `build.windows` instead of trusting an arbitrary string.

## 10. Separate Routing from Access Control and Security Gates

### 10.1. Runner Labels Are **Not ACLs**

Suppose a runner carries:

~~~text
self.hosted, linux, env.prod
~~~

A step requesting those three labels can be **routed** to that runner. Yet **`env.prod` itself does not prove**:

- The PR author has permission to deploy to production.
- The branch has been reviewed/merged per policy.
- Production secrets exist only in authorized steps.
- The host has been sandboxed/scanned for malware.
- A user allowed to trigger this runner cannot reach other resources.
- The build artifact matches the approved revision.

**Separate controls required:** Plan-supported deployment permissions, branch restrictions, PR merge checks, service identities/short-lived credentials, cloud-side IAM/roles, network segmentation, and logging/auditing. Labels place **work onto the right machine type**; they do not replace those policy layers.

### 10.2. Risk Model When Sharing a Workspace Runner

~~~mermaid
flowchart LR
    R1["Repo A: trusted release code"] --> Shared["Workspace runner with ci.general"]
    R2["Repo B: untrusted PR code"] --> Shared
    Shared --> Host["Host / cache / network / credential context"]
    Host --> Risk["Risk if isolation is weak"]
    Control["Repo scope, segregated runners, IAM, network policy"] --> Host
~~~

If a runner has network access to production systems, **never** place it in a pool shared with untrusted PRs. Running Linux Docker containers isolates build environments to some degree, but should not be treated as an **absolute isolation guarantee**. On shell runners, steps execute on the host, so file/process/network impact needs even stricter control.

### 10.3. PR Pipelines and Release Branches Should Use Different Pools

Example responsibility matrix:

| Job | Runner / environment | Secrets passed to step |
| --- | --- | --- |
| PR lint/unit tests | Bitbucket-hosted or self-hosted lab `ci.general`. | No production secrets. |
| Staging integration tests | Runner labeled `network.staging` inside test network. | Short-lived staging credentials if needed. |
| Build release artifact | Controlled runner on reviewed code. | Repo-scoped registry push credential. |
| Production deploy | Dedicated runner/step and `deployment: production` per policy. | Target production role, least privilege/OIDC. |

**Do not provide automatic production deployment examples in lab exercises.** Only illustrate routing and highlight how review requirements differ across jobs.

### 10.4. Registration Token and Credential Risks

Bitbucket's runner startup command holds credentials **used to register/authenticate the runner**. Never:

- Commit the raw command with secrets into `README.md` or `bitbucket-pipelines.yml`.
- Paste it into PRs, Jira issues, public support tickets, or crowded Slack channels.
- Bake registration tokens into unprotected VM/image templates.
- Use a runner host holding production keys to execute code altered by untrusted contributors.
- Let users log directly into runner hosts with elevated rights unnecessarily.

When runner credentials are suspected exposed, coordinate **revoking/rotating/re-registering the runner per official docs and internal procedures**, audit target service permissions, and review logs. Deleting a build log alone does not invalidate already copied credentials.

## 11. Combining `runs-on` with Pipeline Triggers, Parallel Steps, and Artifacts

### 11.1. `runs-on` Decides **Where**, Not **When**

| YAML | Question answered |
| --- | --- |
| `pipelines.pull-requests` / `pipelines.branches` | When does the workflow run? |
| `step.runs-on` | **Which labels** must the runner have for this step? |
| `step.condition.changesets` | Should this step run for these changed files? |
| `trigger: manual` or `pipelines.custom` | Who/which workflow triggers it? |
| `deployment: staging` | Which deployment environment does this step belong to? |
| `size` on Docker runtime | Allocates resources where supported; **does not turn a label into a stronger machine**. |

If a pipeline is **not triggered**, `runs-on` never gets a chance to pick a runner. If a step is `SKIPPED` due to a condition, that does **not** mean the runner is offline. Read step logs and states accurately.

### 11.2. Parallel Multi-Platform Routing

Example pipeline **for a lab having both Linux Docker and Windows runners**:

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    multi-platform-check:
      - parallel:
          steps:
            - step:
                name: Linux Docker check
                runs-on:
                  - self.hosted
                  - linux
                  - training.ci
                script:
                  - echo "Linux CI"
                  - test -s README.md

            - step:
                name: Windows check
                runs-on:
                  - self.hosted
                  - windows
                  - training.win
                script:
                  - >-
                    Write-Host 'Windows CI';
                    if (-not (Test-Path 'README.md')) {
                      throw 'README.md missing'
                    }
~~~

**Two steps** request **two different runner types**, not one step OR-ing Windows/Linux. Both can execute concurrently if runners and concurrency allow. In multi-platform pipelines, ensure **tools, shells, and paths** fit each OS.

**Do not assume two steps will always start simultaneously or in a fixed order**: runners may be busy; queues and concurrency limits govern real timing.

### 11.3. Passing Data Between Steps

Because steps can run on **different hosts**:

- Use **artifacts** for approved output files.
- Use caches for non-sensitive dependencies matching key/arch/runtime.
- Use registries/object storage when sharing large artifacts across stages or releases.
- Never rely on an absolute path on one runner host expecting another step to read it.
- Never put secrets/credentials into artifacts or shared pipeline outputs just to cross pools.

Pay special attention to CPU/OS architecture: a cache holding Linux x86_64 binaries will not work natively on Windows or ARM64. **A correct label cannot fix a wrong-architecture artifact.**

## 12. Observing Which Runner Picked Up a Step

### 12.1. In the Pipelines UI

1. Open the lab repository and go to **Pipelines**.
2. Select the exact build/run; record build number, PR ID (if any), and triggering commit SHA.
3. Open the step with `runs-on`; inspect **Pending/Queued/Running/Failed/Successful** status and logs.
4. Cross-check runner type/labels in **Repository settings → Runners** or **Workspace settings → Workspace runners**, depending on registration scope.
5. To identify the host, use runner/host details available to admins; **never print hostnames, internal IPs, full environment variables, or tokens** into public logs for debugging.
6. Record the YAML at the **build's commit**; if you just edited `runs-on` on a branch while viewing an older run, the old run reflects old YAML.

### 12.2. Minimum Information for a Record

~~~text
Workspace / repository: ...
Pipeline run/build number: ...
Trigger (PR / branch / custom): ...
Commit SHA: ...
Step name: ...
Requested labels: ...
Runner scope (repo/workspace): ...
Matching runner(s): ...
Runner Online? ...
Actual platform observed: ...
Result / queue duration: ...
Evidence link (no credentials): ...
~~~

### 12.3. Do Not Confuse “Queued” with “Passed”

A step may be waiting for a runner, not yet having run `script` or produced test results. When PR merge checks require a passing build, `Pending` or missing builds for the latest commit **do not equal `Successful`**. If an older run passed on commit `A` and the PR just pushed `B`, verify results for **B**—never use stale CI to justify merging.

## 13. Troubleshooting Table for `runs-on` Routing

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Currently no online runner available that matches the required labels` | Wrong/missing label, different platform, runner Offline, or outside repo scope. | Verify every label and status in the Runners UI. |
| Linux Shell runner is Online yet does not pick up step | YAML omits `linux.shell`, scheduler defaults to Linux Docker. | Declare `self.hosted` + `linux.shell` + custom labels. |
| Windows runner does not pick up step | YAML specifies `linux` or omits `windows`. | Specify `windows` accurately and verify runner type. |
| ARM runner does not pick up step | YAML uses `linux` instead of `linux.arm64`, or wrong custom label. | Use the ARM label and check the image has an ARM manifest. |
| One runner carries `ci.general` yet step still fails | Step also asks for `team.payments` or `network.internal` missing on that runner. | Check the **intersection** of all labels, not just one label. |
| Step requests both `linux` and `windows` | Confused AND with OR. | Split into two independent steps. |
| Step unexpectedly runs on Atlassian-hosted | `runs-on` missing on that exact step. | Add `runs-on` at the `step` level; inspect effective YAML. |
| Step lands on unintended Linux Docker runner | Multiple runners match all labels. | Narrow using real capability labels, not host names/ordering. |
| Runner has matching labels yet step waits | Matching runners busy or concurrency limit hit. | Check queue/capacity; scale the right pool or optimize workload. |
| Runner shows Offline in UI | Host/agent stopped, token/network/proxy error, or runtime version issue. | Inspect host, runner process, network, and logs as authorized. |
| Runner is Online yet repo cannot use it | Runner registered to another repo; wrong scope. | Use a repository runner for that repo or a valid workspace runner. |
| `The Docker feature is not supported on this self-hosted runner's platform` | Docker features used on a shell runner or wrong platform selected. | Switch to a matching Linux Docker runner/step; do not merely tweak YAML strings. |
| Windows PowerShell step reports `command not found` | Bash commands copied to PowerShell. | Use PowerShell cmdlets and `$env:...` variable syntax. |
| Linux Docker image fails on ARM64 | Image lacks compatible architecture. | Pick a verified ARM64/multi-arch image. |
| Linux Shell package install breaks next job | Host shared across steps. | Use dedicated hosts, avoid system-wide mutations, reset environment. |
| Untrusted PR deploy runs on production runner | `env.prod` label treated as permission. | Separate pools/runners/networks and enforce deployment/IAM controls. |
| Old run still visible after changing labels | Earlier run used YAML/runner state from that point in time. | Trigger a new run on the current commit/config; keep SHA evidence. |
| No runner matches labels after rename | YAML and registration out of sync; label character constraints. | Update config under review and verify exact spelling. |
| Pool has many machines yet builds stay slow | CPU/RAM/IO bottleneck, queues, shared workspace, or heavy pipeline. | Measure runner capacity, tool caches, and queues; do not add labels. |
| Step has `runs-on` yet is skipped | `condition`/manual trigger or prior step failed. | Check pipeline step state; routing was never invoked. |
| Two steps write to the same host folder | Shell runner shared state or scripts using shared paths. | Isolate working directories/permissions; avoid relying on host state. |
| Runner registration token exposed in docs | Startup command copied verbatim from UI. | Revoke per runbook, replace credentials, scrub docs/logs. |

Source: [Atlassian — No online runner matching required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/) and [Troubleshooting self-hosted runner configuration](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-build-error-with-respect-to-self-hosted-runners-configuration/).

## 14. Lab Exercise: Routing Steps to the Right Lab Runner

**Scenario:** A hypothetical private lab repo `training-team/runner-lab` has a `main` branch and a non-empty `README.md`. Learners can view Runners/Pipelines and create branches/PRs per policy. CI operators may have provided:

~~~text
Runner L1: Linux Docker, repository-scoped
  labels = self.hosted, linux, training.ci

Runner L2: Linux Docker, repository-scoped
  labels = self.hosted, linux, training.docs

Runner W1 (optional): Windows, repository-scoped
  labels = self.hosted, windows, training.win
~~~

If **no lab runner is Online yet**, perform the **YAML analysis and expected results table** and record `NOT RUN — no authorized runner`. Never register a runner on someone else's host or generate real tokens solely for the exercise.

### 14.1. Part A — Label Inventory

1. Open **Repository settings → Pipelines → Runners** and/or workspace runners if permitted.
2. Record the platform and every label of L1/L2/W1 from the UI.
3. Confirm exact platform/capability names; do not guess from hostnames.
4. Record Online/Offline status and owner.
5. Decide which steps should run on Atlassian-hosted, L1, L2, or W1.

### 14.2. Part B — Prepare Two-Step YAML

On a lab branch, create `bitbucket-pipelines.yml` (or edit the existing lab file) as follows:

~~~yaml
image: atlassian/default-image:5

pipelines:
  custom:
    routing-lab:
      - step:
          name: Hosted smoke
          script:
            - test -s README.md
            - echo "Hosted check complete"

      - step:
          name: Linux Docker lab checks
          runs-on:
            - self.hosted
            - linux
            - training.ci
          script:
            - test -s README.md
            - echo "Runner selection worked"
            - uname -m
~~~

1. Review the YAML in a lab PR; confirm only the second step has `runs-on`.
2. When permitted, run **Pipelines → Run pipeline → routing-lab** on the lab branch.
3. Observe the hosted step and L1 step; record run ID, commit, result, and safe log metadata.
4. If the runner is busy, observe the queue; do not cancel or alter labels before knowing the cause.
5. If no matching runner exists, record the error and compare against real labels.

### 14.3. Part C — Test AND Logic on Paper First, Then in the Lab If Permitted

From the L1/L2 list at the start of the lab, predict:

| `runs-on` | Expected runner | Expected result |
| --- | --- | --- |
| `[self.hosted, linux, training.ci]` | L1. | Runs if L1 is Online/free and script is valid. |
| `[self.hosted, linux, training.docs]` | L2. | Runs if L2 is Online/free. |
| `[self.hosted, linux, training.ci, training.docs]` | None. | No matching runner; does **not** pick L1 then L2. |
| `[self.hosted, windows, training.win]` | W1 if configured. | Runs with **PowerShell**, not Bash. |
| `[self.hosted, linux.shell, training.ci]` | None under assumptions. | Platform mismatch: L1 is Linux Docker. |

To test a **no-runner** scenario, run it only on a **custom lab pipeline** if the instructor permits an expected-failure run. If the lab must conserve resources or enforces required checks, **do not trigger a failure test**—mark `EXPECTED ONLY` and explain.

### 14.4. Part D — Add Windows or ARM Routing (Optional)

1. If Windows runner `W1` is available and permitted, add a step as in Section 7.3.
2. Do not run Linux `uname` inside the Windows step.
3. If a Linux Docker ARM runner exists, use `self.hosted` + `linux.arm64` + the real custom label; confirm the image supports ARM.
4. Compare OS/CPU and queue behavior; record **NOT RUN** for platforms lacking a runner.

### 14.5. Part E — Security Review

1. Verify the lab repo contains no production secrets; never print env/tokens.
2. Determine whether a PR from another repo/fork could dispatch code to the runner; never run untrusted code on privileged hosts.
3. Explain why the `env.prod` label is not an authorization permission.
4. Propose measures to separate **CI lab** and **deployment** pools.
5. Verify branch restrictions/merge checks remain respected; never treat a prior commit's `Successful` status as proof for new source code.

### 14.6. Report Template

~~~text
Workspace / Repository: ...
Branch / PR / source commit: ...
Runner scope: Repository / Workspace / Unknown
Runner names, types, labels (no tokens): ...
Expected selected runner by step: ...
YAML step names and runs-on: ...
Pipeline run/build number: ...
Actual platform / runner: ...
Runner Online / Queue / Offline: ...
Smoke test: PASS / FAIL / NOT RUN
AND-label mismatch check: PASS / EXPECTED ONLY / NOT RUN
Windows/ARM optional: PASS / FAIL / NOT RUN
Secret, PR/fork and network boundary reviewed: ...
Merge checks/build status: ...
Root cause if routing failed: ...
Owner / action / next verification: ...
~~~

### 14.7. Completion Criteria

| Criterion | Met when |
| --- | --- |
| **Correct labels** | Understands platform labels and custom label naming rules. |
| **Correct YAML level** | `runs-on` placed in `step`; hosted steps omit self-hosted labels. |
| **Correct logic** | All-label AND matching, not misconstrued as OR/fallback. |
| **Correct runtime type** | Distinguishes Linux Docker, Linux Shell, ARM, Windows, and macOS. |
| **Correct scope** | Understands repository runners vs. workspace runners. |
| **Accurate diagnosis** | Separates no matching runner, offline, queue/busy, and wrong shell errors. |
| **Proper security** | Never treats labels as access control or broadly exposes secrets. |
| **Verifiable evidence** | Records build ID, SHA, actual/expected; never claims executed when NOT RUN. |

## 15. Routing Design Process for a Real Team

Before adding new labels, fill out this table:

| Question | Decision to document |
| --- | --- |
| Which platform must the step run on? | Linux Docker x86_64, ARM64, Linux Shell, Windows, or macOS? |
| Why not use Atlassian-hosted? | Toolchain, network, OS, resources, policy, or data? |
| Repository or workspace runner? | Sharing scope, owner, and trust level. |
| Which capabilities must be present together? | Smallest AND label set that remains exact. |
| How many identical runners? | High availability, queue wait time, concurrency. |
| Could the step run untrusted PRs? | Sandbox, network segmentation, secrets/no-secrets. |
| Are deployment permissions required? | Configured on target environment; never treat `env.prod` as a gate. |
| Specialized software/architecture? | Image/toolchain/OS/driver and actual smoke check. |
| How do steps share data? | Appropriate artifacts/caches/registries; never rely on host state. |
| What if the runner goes offline? | Owner, alerts, standby capacity, retry workflow on same SHA. |
| When renaming a custom label? | Review YAML across dependent repos and plan migration. |
| When runner version changes? | Smoke tests, changelog review, and environment rollback plan. |

**Practical tip:** Start with **one platform label + one custom capability** per pool, adding labels only when concrete routing needs arise. Too many labels make matching brittle and increase “no matching runner” failures.

## 16. Operations and Pre-Merge YAML Review Checklist

- [ ] `runs-on` sits on the right **`step`** with accurate indentation.
- [ ] `self.hosted` and the **exact platform label** exist on every self-hosted step.
- [ ] Every custom label exists on at least one authorized, **Online** runner.
- [ ] Two platform labels are not used as an OR condition.
- [ ] Runner belongs to the right repository or an authorized workspace.
- [ ] If containerized, the Docker image supports the OS/architecture.
- [ ] If running directly in shell, the host has dependencies and scripts avoid unintended system-wide mutations.
- [ ] `runs-on` is not used as a substitute for deployment ACLs, branch restrictions, or reviews.
- [ ] Untrusted PRs never run with production secrets or privileged runners.
- [ ] Sufficient capacity/concurrency exists so required checks do not stall in queues.
- [ ] Logs and build status inspected on the **current PR commit SHA**.
- [ ] Secrets are never exposed in artifacts, caches, hostname dumps, or registration commands.
- [ ] Runner owner, runtime update schedule, and Offline response procedure exist.
- [ ] Smoke test executed or explicitly marked `NOT RUN` with reason.

## 17. Key Takeaways

- **`runs-on` is a per-step runner selector**, not a pipeline trigger or authorization mechanism.
- Requested labels match using **AND**: the runner must hold **all** labels; there is no OR/order-based fallback.
- Use `self.hosted` plus the **standard platform label**: `linux`, `linux.shell`, `linux.arm64`, `windows`, or `macos`. Omitting the platform label can default to Linux Docker and miss shell/Windows/macOS runners.
- Custom labels describe pools/capabilities, must follow lowercase/digit/dot syntax, and must exist on real runners.
- Runners can register at **repository** or **workspace** scope; identical custom labels do not guarantee two runners share permissions or networks.
- **Steps without `runs-on`** normally execute on Atlassian infrastructure; a pipeline can mix hosted and self-hosted steps.
- If **no matching runner is online**, the step may fail; if **matching runners are busy**, the step may queue. Both require different fixes.
- Linux Docker differs from **Linux Shell/Windows/macOS Shell** in images, runtimes, toolchains, shared host state, and supported features.
- **Runner labels are not security boundaries**: production environments must be guarded by permissions, IAM/roles, network isolation, secrets handling, and review/merge checks.
- To verify routing, record **runner type/labels, run ID, source SHA, queue, and logs**. Never infer which runner executed solely from label names in YAML.

## Official References

- [Atlassian — Runners (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
- [Atlassian — Adding a new runner in Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/adding-a-new-runner-in-bitbucket/)
- [Atlassian — Configure your runner in bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-runner-in-bitbucket-pipelines-yml/)
- [Atlassian — Step options: runs-on](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Atlassian — Configure runner concurrency and inspect step queue](https://support.atlassian.com/bitbucket-cloud/docs/configure-runner-concurrency-and-inspect-step-queue/)
- [Atlassian — Set up and use runners for Linux Docker](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-runners-for-linux/)
- [Atlassian — Set up runners for Linux Shell](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-linux-shell/)
- [Atlassian — Set up runners for Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-windows/)
- [Atlassian — Set up runners for macOS](https://support.atlassian.com/bitbucket-cloud/docs/set-up-runners-for-macos/)
- [Atlassian — Bitbucket runners comparison](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-runners-comparison/)
- [Atlassian — No online runner matches the required labels](https://support.atlassian.com/bitbucket-cloud/kb/pipeline-build-failed-with-currently-no-online-runner-available-that-matches/)
- [Atlassian — Self-hosted runner configuration error](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipeline-build-error-with-respect-to-self-hosted-runners-configuration/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
