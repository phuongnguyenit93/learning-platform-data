# Choosing a Control Node Environment Based on the Support Matrix

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Distinguish a **control node** (where Ansible runs) from a **managed node** (a machine or device managed by Ansible).
2. Read the support matrix to determine whether a combination of **operating system + Python + `ansible-core` version** can operate.
3. Choose between Linux, macOS, WSL, and an **Execution Environment (EE)** based on learning, development, CI/CD, or production purposes.
4. Verify with real commands which Python and version Ansible is using, and whether it can run basic tasks.
5. Record environment selection decisions in a verifiable form so the team can consistently deploy inventories, playbooks, roles, collections, and Ansible Vault later on.

> **Reference date:** The version matrix in this lesson references official Ansible documentation as of **2026-12-01**. Support schedules and versions will change; before each deployment or upgrade, check the [Ansible release and maintenance table](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html) and the documentation of the collections in use.

## 2. Why Choose the Control Node Before Writing Playbooks?

Ansible is an **agentless** automation tool: most orchestration happens on the control node, from which Ansible sends commands over SSH, WinRM/PSRP, or the appropriate connection plugin to managed nodes. A managed machine usually **does not need Ansible installed**, but it must still meet the requirements of the modules that run on it.

```text
                  CONTROL NODE
       OS + Python + ansible-core
       + collections + libraries
                    |
          inventory / playbook
                    |
         +----------+----------+
         |          |          |
        SSH       WinRM       API
         |          |          |
      Linux       Windows    Network/Cloud
        managed nodes / devices / services
```

**Two types of requirements must not be confused:**

- **Control node Python**: the Python version used to *run Ansible itself* and controller-side plugin dependencies. This is the focus of this lesson.
- **Managed node Python/PowerShell**: the runtime on the target machine for modules to execute. For example, a Windows machine is a supported managed node under its own rules, but that **does not make native Windows a supported control node**.

For example, a Linux machine with Python 3.11 can manage another Linux machine running Python 3.13, but it **cannot by default** run every version of `ansible-core`: you must separately match the **controller-side** Python against the core version you intend to use.

### Components That Make Up an Ansible Runtime Environment

| Component | Question to Answer | Example |
| --- | --- | --- |
| Control node operating system | Can Ansible run on this platform? | Linux, macOS; does not run on native Windows |
| Control node Python | Which version range does the chosen core support? | Python 3.13 for `ansible-core` 2.22 |
| Ansible package | Do you need the minimal runtime or curated collections? | `ansible-core` or the community `ansible` package |
| Collections and libraries | Which core version, Python SDK, or system tools do plugins/modules need? | Cloud collections need Python SDKs on the control node |
| Connection method | Can the control node reach the managed nodes? | SSH, WinRM/PSRP, API, network plugins |
| Operational lifecycle | Do you need reproducible environments, patches, and sharing across CI/teams? | Version-managed `venv` or an EE image |

**`ansible-core` differs from the `ansible` package:** `ansible-core` contains the runtime, playbook language, and built-in plugins/modules; the community `ansible` package adds many collections. The two packages use different versioning schemes. When reading the Python matrix, use the **actual installed `ansible-core` version**, even if you installed the `ansible` package.

## 3. Platform Matrix for the Control Node

The official installation documentation permits most Unix-like operating systems with Python, including Linux, macOS, BSD, and Linux distributions running in WSL. However, the Windows management documentation explicitly states that **WSL is not supported by Ansible for production systems**. Therefore, you must distinguish between *technically runnable* and *suitable for official production operations*.

| Platform Running Ansible | Status and Key Considerations | Practical Decision |
| --- | --- | --- |
| **Native/VM Linux** (Ubuntu, Debian, RHEL, Fedora, etc.) | Aligns with control node documentation; check Python version, OS libraries, and distro lifecycle | **Preferred** for production control nodes, CI/CD runners, or operations VMs |
| **macOS** | Listed as a Unix-like system in the docs; some collections/SDKs have specific system requirements | Suitable for personal development and testing; review carefully before running critical scheduled tasks |
| **Native Windows PowerShell/CMD** | **Not supported by Ansible as a control node** | Do not choose a native Python/Ansible environment on Windows for operations |
| **Windows + WSL (Linux distribution)** | Can install and learn Ansible inside the Linux environment; Windows docs **do not support WSL for production** | Use for **learning and development**; move production jobs to an appropriate Linux runner/VM or EE |
| **Linux container / Execution Environment (EE)** | EE packages Python, `ansible-core`, collections, and dependencies into an image; requires a container runtime and valid access configuration | Suitable for **CI/CD, AWX/Automation Controller**, and teams needing reproducibility |
| **BSD/other Unix-like systems** | Mentioned as usable Unix-like environments; package/collection compatibility depends on the specific release and libraries | Choose only after thoroughly testing the runtime and essential plugins |

**Remember:** this table classifies the ability to run as a *control node*, not the list of operating systems Ansible can manage. For example, Windows Server can be a **managed node** via WinRM/PSRP or SSH even though native Windows is not supported as a control node.

### Notes When Using Windows for Learning

If you are using Windows 11, you can run Linux in WSL 2 and execute Ansible commands **inside the Linux shell**. You should place your project in the Linux filesystem, such as `~/ansible-lab`, to avoid permission and performance differences when working from a Windows mount. This is a recommendation for organizing a practice environment, **not a commitment to WSL support for production**.

If you need a machine to run automation continuously, use a Linux VM/server, a Linux CI runner, or an EE, and manage connections, credentials, and schedules on that platform.

## 4. Python Support Matrix by `ansible-core` Version

Since `ansible-core` 2.12, a core branch typically supports the **three newest Python versions at the time of release** on the control node. That rule does not mean every Python 3 version runs with a new core release.

The following table extracts the **control node Python** ranges and lifecycle milestones from the official matrix as of 2026-12-01:

| `ansible-core` | Control Node Python | Lifecycle Status as of 2026-12-01 | Selection Guidance |
| --- | --- | --- | --- |
| **2.22** | **3.13–3.15** | Released 11/2026; estimated EOL 05/2028 | Prefer for new projects if collections support it |
| **2.21** | **3.12–3.14** | Released 05/2026; estimated EOL 11/2027 | Suitable if currently on Python 3.12 or if a new collection is only verified on 2.21 |
| **2.20** | **3.12–3.14** | Entered security-fix-only phase in 11/2026; estimated EOL 05/2027 | Maintain in a controlled manner only when compatibility is required |
| **2.19** | **3.11–3.13** | EOL 11/2026 | Do not choose for new deployments; plan an upgrade |

**How to read the table:** the intersection between the core version and Python must fall within a supported cell. For example:

- **Python 3.13 + core 2.22** → within the control node support range.
- **Python 3.12 + core 2.22** → **outside** the support range; move to Python 3.13+ or choose a core branch that still supports 3.12 after checking dependencies.
- **Python 3.11 + core 2.21** → **outside** the support range; do not solve this by forcing `pip` to install it.
- **Python 3.13 + core 2.21** → within the support range; still verify collections and SDKs.

The lifecycle has multiple maintenance phases: from regular bug fixes to critical/security fixes, followed by EOL. **Being installable** does not mean the branch still receives patches. Estimated dates may be adjusted in the future.

The **target node** support matrix is a separate table: for example, core 2.22 supports Python **3.9–3.15 on targets**; do not use that range to infer that the control node can run Python 3.9. Similarly, PowerShell listed in the target table refers to **Windows managed nodes**, not a Windows control node.

## 5. Selecting Through a Verification Process

Start from operational requirements, then filter options through each compatibility layer. Any failing step requires changing the selection or fixing the issue before real-world use.

```mermaid
flowchart TD
    A["Identify environment: learning, dev, CI, or production"] --> B{"Running Ansible on native Windows?"}
    B -->|Yes| C["Choose a Linux VM/runner or suitable Linux environment"]
    B -->|No| D["Choose Linux, macOS, or EE"]
    C --> E["Pick an ansible-core version with a suitable lifecycle"]
    D --> E
    E --> F{"Is control node Python in the supported range?"}
    F -->|No| G["Change Python or use a supported core branch"]
    G --> F
    F -->|Yes| H{"Are collections and libraries compatible?"}
    H -->|No| I["Adjust collections, SDK, or core branch"]
    I --> H
    H -->|Yes| J{"Do connectivity and real checks succeed?"}
    J -->|No| K["Fix permissions, networking, configuration, and dependencies"]
    K --> J
    J -->|Yes| L["Record versions; use the verified environment"]
```

### Five Decision-Making Questions

1. **Who runs Ansible, and where?** Developer laptops, CI runners, an administrative bastion/VM, or AWX? The control node must be able to reach the required networks and resources.
2. **What are the support requirements?** Is this a short-term lab or a multi-year production system? Choose a maintained core branch and plan upgrade windows.
3. **What is the actual Python runtime?** Check the interpreter used by Ansible, not just the first `python` on `PATH`.
4. **What specific dependencies exist?** Check `requires_ansible` in collection metadata, Python SDKs used by plugins, system libraries, CPU architecture, and connection plugin requirements.
5. **Can it be reproduced and tested?** Is there a version manifest, execution environment/`venv` configuration, smoke test, access permissions, and an upgrade process?

**Distinguish two types of compatibility:** a platform may *pass the core/Python matrix* yet still *fail to run a specific playbook* if a collection, SDK, SSH/WinRM permissions, or API access is missing. The matrix is a necessary condition; testing real scenarios is the next condition.

### Selection Examples by Context

| Context | Environment to Choose | Rationale and Verification Steps |
| --- | --- | --- |
| Learner using Windows 11 | WSL 2 with a Linux distribution and compatible Python | Suitable for labs; run commands inside Linux, do not use for production jobs |
| Dev team using macOS and Linux | Individual `venv` per user, with the same core branch and pinned collection versions | Minimizes environment drift; run smoke tests on both OSes |
| Pipeline configuring multiple Linux machines | Linux runner/VM with compatible Python, or a fixed EE image | Schedulable and auditable; verify SSH access and update policy |
| AWX needing shared environments across jobs | Execution Environment built with `ansible-builder`, binding vetted images to jobs | Bundles Python/core/collections/SDKs into one reproducible runtime |
| Control machine currently only has Python 3.12, wants core 2.22 | Install a compatible Python 3.13+ and test in a `venv`/EE; if unable to upgrade yet, consider core 2.21 and its lifecycle | Python 3.12 is outside the control node range for core 2.22 |

## 6. Hands-On: Create and Verify a Control Node

**Assumptions:** you are on **Linux or macOS** (or a WSL Linux shell for learning), with Python **3.13**, `venv`, `pip`, and directory creation permissions. This is an illustrative example with the core 2.22 branch; if your Python/core pair differs, re-select from the matrix before running.

### Step 1: Confirm the Operating System and Python

```bash
uname -s
python3.13 --version
command -v python3.13
```

Expected: the machine returns a Unix-like OS and Python 3.13.x. If `python3.13` does not exist, install a compatible Python version using your OS package manager; **do not assume** an existing `python3` is 3.13.

### Step 2: Isolate the Runtime Per Project

```bash
mkdir -p ~/ansible-lab
cd ~/ansible-lab

python3.13 -m venv .venv
source .venv/bin/activate

python --version
python -m pip install --upgrade pip
python -m pip install 'ansible-core>=2.22,<2.23'
```

`venv` isolates exercise dependencies from system Python. The constraint `>=2.22,<2.23` stays within the same core branch, but **does not strictly pin the patch version**; production should pin exact tested versions, dependencies/collections, and image sources or deployment artifacts.

If you need many common collections, you can use the community `ansible` package and check the **`ansible-core` version it pulls in**, rather than assuming the two packages share the same version number.

### Step 3: Verify the Interpreter and Ansible Configuration

```bash
ansible --version
ansible-playbook --version
ansible-config dump --only-changed
```

In the `ansible --version` output, look for:

- `ansible [core 2.22.x]`: the actual core version.
- `python version = 3.13.x` and `python executable` pointing to the expected `.venv`.
- `config file`, `module search path`, and `collection location` to see which resources Ansible is reading.

The `ansible-config dump --only-changed` command helps identify configuration values changed from defaults. If the interpreter or collection locations are not as expected, fix the environment before running against real machines.

### Step 4: Run a Smoke Test Without Affecting Remote Machines

```bash
ansible localhost -i 'localhost,' -c local -m ansible.builtin.ping
```

Expected output includes `SUCCESS` and `"ping": "pong"`. This is Ansible's `ping` module to test Python and module execution capability, **not an ICMP ping**. `-c local` runs directly on the control node without needing SSH login to another machine.

This smoke test only proves that the minimal local runtime works; it **does not prove** that connections to managed nodes, external collections, or system-changing permissions are valid. Before applying a real playbook, check the inventory, connectivity, privileges, and appropriate dry-run mode.

### Step 5: Record a Reproducible Configuration

Example environment record stored in project documentation:

```yaml
control_node:
  runtime: linux_vm
  purpose: ci
  os: "Ubuntu LTS (specify exact version)"
  python: "3.13.x (record exact patch version)"
  ansible_core: "2.22.x (record exact patch version)"
  dependencies: "requirements/lock or EE image digest"
  connection_types: ["ssh"]
  checks:
    core_python_matrix: passed
    collection_compatibility: passed
    local_smoke_test: passed
    remote_connectivity: pending
  reviewed_at: "2026-12-01"
```

The `x` placeholders and descriptive strings here are **fields to fill in with actual measured results**, not a record auto-generated by a command. For an EE, replace `venv` details with the tested image name **and digest**; ensure the image carries the right Python/core/collections/SDKs.

## 7. When to Choose an Execution Environment?

An **Execution Environment (EE)** is a container image that packages the Ansible runtime. It avoids situations where a laptop uses one set of libraries while CI or AWX runs another. According to Ansible Builder documentation, an EE can provide Python, `ansible-core`, collections, Python SDKs, and required system packages.

Deployment model:

```text
Playbook code + requirements / EE definition
                    |
             ansible-builder
                    |
        Image containing Python + core
          + collections + SDK
                    |
       CI / ansible-navigator / AWX
                    |
          connect to managed nodes
```

Choose an EE when multiple runners execute playbooks, when there are complex system dependencies, or when maintaining a stable environment across dev/test/prod. An EE does not automatically guarantee everything is compatible: you must still choose a **base image with Python in the right range**, verify core/collection versions, connectivity, and inject secrets at runtime. Avoid baking SSH private keys or Vault passwords into the image.

**Key point about dependencies:** plugins and tasks executing on the controller side (such as lookups, inventory plugins, API connections, `delegate_to: localhost` tasks) need libraries inside the EE/control node itself. Modules transferred to a managed node may need libraries *on the managed node itself*. Placing SDKs in the right location determines execution success.

## 8. Common Selection Mistakes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Installing new `ansible-core` results in Python errors | Control node Python is outside the supported range | Check `ansible --version`; use a compatible Python in a `venv`/EE |
| `python --version` is right, but Ansible uses a different Python | `PATH`, `pipx`, `venv`, or shell points to another executable | Compare `command -v ansible` and `ansible --version`; fix the runtime |
| Playbook works on laptop but fails in CI | Core/collection/SDK/OS versions differ | Align versions and dependencies; consider a pinned EE image |
| Windows works as a managed node, but running `ansible-playbook` in PowerShell fails | Confusing managed node role with control node role | Move the control node to Linux/macOS or an appropriate Linux environment |
| WSL works locally so it is pushed straight to production | Confusing lab capability with production support | Move production jobs to a Linux VM/runner or EE |
| Cloud/API module cannot find Python SDK | Dependency needed on the control node or EE, missing from the active runtime | Read collection/plugin docs and install the SDK in the right environment |
| Local `ansible.builtin.ping` succeeds, but remote tasks fail | Local smoke test does not check network, SSH, WinRM, credentials, or privileges | Test connectivity to target hosts and verify privileges with a safe task |
| Using an EOL core branch because "it still installs" | Ignoring lifecycle and patch availability | Plan upgrades for core/Python/collections and test before upgrading |

## 9. Applied Exercise: Make a Well-Grounded Control Node Choice

For each scenario below, identify the **platform**, **control node Python**, **core branch**, **verification method**, and **risks to address**.

**Scenario A.** A learner has Windows 11 and wants to write an inventory and run a playbook configuring a test Linux machine. The learner is considering running Ansible directly in PowerShell.

**Suggested answer:** choose Linux in WSL 2 for the lab; use Python 3.13 + core 2.22 as in the hands-on example, check the interpreter and local `ansible.builtin.ping`, then verify SSH to the test machine. Avoid native Windows as a control node. When moving to production systems, use a Linux runner/VM or EE.

**Scenario B.** A CI machine currently has Python 3.12. The team plans to install core 2.22 because it is the newest branch in the December 2026 matrix.

**Suggested answer:** the combination **fails the matrix** because core 2.22 requires Python 3.13–3.15 on the control node. Add a compatible Python in a `venv`/EE and re-run tests; if 3.12 must be kept temporarily, evaluate core 2.21 along with its lifecycle and collection compatibility before approving.

**Scenario C.** A team uses macOS for developers, Linux for CI, and AWX for scheduled jobs. Cloud plugins require specific Python libraries, and environments currently drift in versions.

**Suggested answer:** standardize on an EE image with compatible Python/core/collections/SDKs, and use the tested image in CI/AWX and, where appropriate, in development as well. Pin versions, review OS/CPU architecture requirements, test API access, and manage credentials outside the image.

### Self-Assessment Criteria

A control node selection decision is considered **well-grounded** when you can answer all four questions:

- Is there evidence from the **official matrix** that the control node Python falls within the range of the chosen core?
- Is the actual runtime platform appropriate for **lab or production** purposes?
- Have the **collections, SDKs, connection plugins**, and network connectivity paths been verified?
- Can someone else **reproduce the environment and re-run the smoke test** from the information you documented?

## 10. Official Reference Documentation

1. [Ansible – Releases and maintenance](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html): `ansible-core` version tables, Python ranges for control/target nodes, and maintenance lifecycles.
2. [Ansible – Installing Ansible](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html): control/managed node requirements, differences between `ansible` and `ansible-core`, and installation methods.
3. [Ansible – Managing Windows hosts](https://docs.ansible.com/projects/ansible/latest/os_guide/intro_windows.html): Windows as a managed node, limitations of native Windows and WSL when running a control node.
4. [Ansible – Getting started with Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/index.html): how an EE operates as a packaged control node.
5. [Ansible Builder – Introduction](https://docs.ansible.com/projects/builder/en/stable/): building EEs with Python, Ansible, collections, and dependencies.

**Practical takeaway:** before automating infrastructure configuration, choose a supported control node by **platform + Python version + core branch**, verify all dependencies and connectivity, and document the verified environment so your team can reuse it safely.
