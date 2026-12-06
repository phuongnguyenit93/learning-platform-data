# Running Playbooks or Inspecting Inventories with `ansible-navigator`

## 1. What problem does `ansible-navigator` solve?

In Ansible-based infrastructure configuration management, a playbook depends on more than a YAML file. It also relies on the right `ansible-core`, collections, connection plugins, Python SDKs, system libraries, inventory, and secrets. When the same playbook runs from a laptop, a CI runner, or an operations control node, differences between those environments can change outcomes.

**`ansible-navigator`** provides a command-line interface and an **interactive text user interface (TUI)** for running playbooks, browsing inventories, reading plugin documentation, inspecting collections, and analyzing Ansible results. Navigator can execute Ansible **inside an Execution Environment (EE)**—a container image packaging Ansible and its dependencies—or run using Ansible installed directly on the control host.

Two core commands in this lesson:

```bash
# Equivalent to ansible-playbook: run a playbook
ansible-navigator run playbooks/check.yml -i inventories/lab/hosts.yml

# Equivalent to ansible-inventory: inspect an inventory
ansible-navigator inventory -i inventories/lab/hosts.yml
```

After this lesson, you will be able to:

- Choose between the **TUI (`interactive`)** for investigating results and **`stdout`** for logging or CI/CD pipelines.
- Run playbooks with `ansible-navigator run` using explicit inventory, check mode, diff, and host limits.
- Inspect inventories with `ansible-navigator inventory --graph`, `--list`, `--host` and compare with playbook `--list-hosts`.
- Run the same playbook **inside an EE** or **without an EE**, identifying differences in Python, collections, filesystems, and localhost.
- Organize Navigator configuration, protect secrets, manage artifacts, and troubleshoot common multi-host execution issues.

> **Lesson scope:** Practice examples use a **local-only lab inventory** and a playbook running only `assert`/`debug`, making no changes to production hosts. Connecting to real hosts requires proper networking, credentials, and permissions; inspecting inventory does not imply deployment authorization.

## 2. Distinguishing Navigator, Ansible, and Execution Environments

```mermaid
flowchart TD
    A[User or CI] --> B[ansible-navigator on controller]
    B --> C{Use EE?}
    C -->|Yes| D[Podman or Docker runs EE image]
    C -->|No| E[Ansible and dependencies installed on controller]
    D --> F[Read inventory and playbook]
    E --> F
    F --> G[Execute modules via connection plugins]
    G --> H[localhost or managed hosts]
```

| Component | Function | Key point to remember |
|---|---|---|
| `ansible-navigator` | Interface to run and observe Ansible content | Does not replace playbooks, inventories, or access policies |
| `ansible-core` | Engine and built-in modules/plugins | Must exist inside the EE, or on the controller if EE is disabled |
| Execution Environment | Container image holding Ansible runtime, collections, Python/system deps | Which image runs largely determines the execution environment |
| Podman/Docker | Container engine launching the EE | Must be installed and accessible to the runner |
| Inventory | Host list, groups, host/group vars | Always specify `-i` explicitly and verify the selected host set |
| Connection plugin | How modules reach hosts | `local`, `ssh`, `winrm`, `network_cli`, etc. must match target hosts |
| TUI/`stdout` | Two Navigator output modes | **Do not** determine permissions or managed hosts |

`ansible-navigator` **typically enables EE by default** and auto-detects a container engine (usually preferring Podman, then Docker). This behavior is crucial: your workstation may have `ansible-core` and collections installed locally, yet Navigator may execute a **different version inside the EE**, not the host's copy. When EE is disabled, the opposite occurs: the control host's runtime is used.

### Command mapping table

| Traditional Ansible CLI | Navigator interface | Purpose |
|---|---|---|
| `ansible-playbook site.yml -i hosts.yml` | `ansible-navigator run site.yml -i hosts.yml` | Run a playbook |
| `ansible-inventory -i hosts.yml --graph` | `ansible-navigator inventory -i hosts.yml --graph --mode stdout` | View group and host tree |
| `ansible-inventory -i hosts.yml --list` | `ansible-navigator inventory -i hosts.yml --list --mode stdout` | View full inventory data as JSON |
| `ansible-config dump` | `ansible-navigator config dump --mode stdout` | Check effective Ansible configuration |
| `ansible-doc ansible.builtin.copy` | `ansible-navigator doc ansible.builtin.copy` | View module documentation |
| `ansible-galaxy collection list` | `ansible-navigator exec -- ansible-galaxy collection list` | List collections **inside the EE** |

Commands like `inventory --list` or `--host` can expose sensitive hostvars. Run them and store outputs only in authorized environments; never treat their output as public data.

## 3. Preparing the controller before trying Navigator

### 3.1. Basic requirements

When running with an EE, you need:

1. An OS/environment supported by Navigator (such as Linux, or Windows via WSL2).
2. Python and `ansible-navigator` on the control machine.
3. **Podman or Docker** capable of running containers; initial EE image pulls typically require registry access.
4. An EE image matching the playbook's required `ansible-core`, collections, and libraries.

In a Linux lab with Python and a container engine already present, install Navigator in its own virtual environment:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ansible-navigator

ansible-navigator --version
podman --version            # If using Podman
# Or: docker --version      # If using Docker
```

You do not need `ansible-core` installed directly on the host to **run inside an EE that already contains Ansible**. However, if you pass `--execution-environment false`, the host itself must have `ansible-core` and its dependencies. In real projects, **pin Navigator versions and tested image digests** rather than running uncontrolled `latest` versions.

### 3.2. Choosing an image for lab use

Ansible Community publishes sample EE images for testing. An example from official documentation:

```text
ghcr.io/ansible-community/community-ee-minimal:latest
```

`community-ee-minimal` contains primarily `ansible-core`; `community-ee-base` adds several common collections. **The `latest` tag is fine for learning but does not provide strict reproducibility**: a future pull may retrieve newer contents. In CI/production, use an internal image or a digest reference such as `image@sha256:<verified-digest>` and record the exact Ansible/collection versions inside it.

Section 7 shows running a lab playbook with a community image. Never use an untrusted image when mounting production secrets or SSH credentials.

## 4. Building a sample project to test inventory and playbooks

Assume you are in `navigator-lab/`. Create this structure:

```text
navigator-lab/
├── ansible-navigator.yml
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── playbooks/
│   └── check.yml
└── .gitignore
```

Example inventory containing **a single local alias**:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    app:
      hosts:
        ee-lab-01:
          ansible_connection: local
```

Lab variables file:

```yaml
# inventories/lab/group_vars/all.yml
---
lab_environment: lab
lab_listen_port: 18080
lab_feature_enabled: true
```

Because `ansible_connection: local` is set, tasks run in the **active Ansible runtime**. When EE is enabled, `local` means **inside the EE container**, not on the developer machine outside the container. This distinction is critical whenever tasks inspect the filesystem, Python version, or environment variables.

Never put production IPs, passwords, or SSH keys into this inventory. Development, staging, and production hosts require separate inventories and credentials; the lab example solely demonstrates host selection and output inspection.

### 4.1. Playbook that makes no changes to real hosts

```yaml
# playbooks/check.yml
---
- name: Verify lab inventory before running automation
  hosts: app
  gather_facts: false
  become: false

  tasks:
    - name: Ensure only the single local host inventory is selected
      ansible.builtin.assert:
        that:
          - inventory_hostname == 'ee-lab-01'
          - ansible_connection == 'local'
          - groups['app'] | length == 1
          - lab_environment == 'lab'
          - lab_listen_port | int == 18080
          - lab_feature_enabled | bool
        fail_msg: 'Lab inventory or variables do not match expected data'

    - name: Report non-sensitive lab information
      ansible.builtin.debug:
        msg: >-
          Checking {{ inventory_hostname }},
          env={{ lab_environment }},
          port={{ lab_listen_port }}
```

The playbook uses only `assert` and `debug`, installing no packages and modifying no services. The `groups['app'] | length == 1` check is handy for lab safety, yet **is not an access control mechanism**: anyone able to edit the playbook or choose another inventory can bypass it. Production systems still require credential scoping and separate job approvals.

### 4.2. Minimal `ansible.cfg`

```ini
# ansible.cfg
[defaults]
retry_files_enabled = False
host_key_checking = True
```

Because every command in these examples passes `-i`, no default inventory is configured. In real environments, **never set production as the default inventory** for testing commands. When running inside an EE, place `ansible.cfg` at the project root mounted by Navigator, or explicitly pass and mount another config file per documentation.

## 5. Configuring `ansible-navigator.yml` for a project

Navigator looks for settings via `ANSIBLE_NAVIGATOR_CONFIG`, then **`ansible-navigator.yml`/`.yaml`/`.json` in the working directory**, or a **dot-prefixed file** in the home directory. A project settings file does **not** begin with a dot (not `.ansible-navigator.yml`).

```yaml
# ansible-navigator.yml
---
ansible-navigator:
  mode: stdout
  execution-environment:
    enabled: true
    container-engine: auto
    image: ghcr.io/ansible-community/community-ee-minimal:latest
    pull:
      policy: missing
  playbook-artifact:
    enable: false
```

Explanation:

| Setting | Meaning |
|---|---|
| `mode: stdout` | Uses plain text output suitable for CI logs |
| `execution-environment.enabled: true` | Runs Ansible inside the EE container |
| `container-engine: auto` | Auto-detects available Podman/Docker |
| `image: ...` | Selects the EE image; lab uses `latest` tag |
| `pull.policy: missing` | Pulls the image only if not already cached locally |
| `playbook-artifact.enable: false` | Disables automatic JSON artifact creation in the lab to avoid clutter |

Set `playbook-artifact.enable: true` when you want to record per-task results for later review; when doing so, set a secure artifact path, retention policy, and keep secrets out of artifacts. Since the lab tasks contain no secrets, enabling artifacts to experiment is safe here.

Check effective settings, because environment variables and CLI flags can **override** the project file:

```bash
# Run from navigator-lab/ root
ansible-navigator settings --effective
ansible-navigator settings --sources
```

Precedence generally flows from internal defaults → settings file → `ANSIBLE_NAVIGATOR_*` → CLI flags → interactive TUI commands. An environment variable like `ANSIBLE_NAVIGATOR_EXECUTION_ENVIRONMENT_IMAGE` can cause Navigator to use a different image than the YAML file specifies. Inspect effective settings whenever developer machines and CI disagree.

### 5.1. When to use a config file vs. CLI flags

The project file holds **stable, peer-reviewed defaults**. CLI flags fit debugging or deliberate one-off overrides. Examples:

```bash
# Override stdout mode with TUI for an investigation session
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --mode interactive

# Override image for a single lab run
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --execution-environment-image ghcr.io/ansible-community/community-ee-minimal:latest \
  --mode stdout --graph
```

When CI requires reproducibility, do not rely on team members remembering to pass `--execution-environment-image` manually. Put the image digest in configuration or a pipeline-controlled environment variable recorded safely in logs.

## 6. Inspecting inventory with `ansible-navigator inventory`

Run this **before every deployment**: consistent infrastructure changes start with knowing exactly which hosts are targeted.

### 6.1. Viewing groups and hosts as a tree

```bash
ansible-navigator inventory \
  -i inventories/lab/hosts.yml \
  --graph --mode stdout
```

Conceptual output:

```text
@all:
  |--@ungrouped:
  |--@app:
  |  |--ee-lab-01
```

This is **illustrative output**. Formatting and spacing vary slightly across tool versions, but the `app` group containing alias `ee-lab-01` should appear. `--graph` gives a readable tree and usually omits full hostvars.

### 6.2. Viewing full inventory data

```bash
ansible-navigator inventory \
  -i inventories/lab/hosts.yml \
  --list --mode stdout
```

JSON output displays groups, hosts, and hostvars such as `ansible_connection`, `lab_environment`, and `lab_listen_port`. CI can parse this to verify host counts and non-sensitive values. **Never upload raw `--list` JSON of a production inventory to public artifacts**: it may expose accounts, internal hostnames, or hostvar secrets.

### 6.3. Viewing variables for a single host

```bash
ansible-navigator inventory \
  -i inventories/lab/hosts.yml \
  --host ee-lab-01 --mode stdout
```

`--host` confirms the final resolved variables for one host, catching misplaced `group_vars`/`host_vars` or unexpected overrides. For the lab inventory, expect `ansible_connection: local`, `lab_environment: lab`, and `lab_listen_port: 18080`.

If these variables are missing, verify the `inventories/lab/group_vars/all.yml` path, variable names, and selected inventory file. If unexpected secret variables appear in output, **stop logging or publishing artifacts** and review your secret management setup.

### 6.4. Opening the TUI to browse inventory

```bash
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --mode interactive
```

Inside the TUI, press `Enter` or the displayed number to drill into groups/hosts, `Esc` to go back, `/` to filter, and `:help` for guidance. Use `:inventory <path>` to open another inventory source interactively. Only do this in environments authorized to read that inventory, and never treat the TUI as an isolated safe viewer for secrets.

## 7. Running playbooks with `ansible-navigator run`

### 7.1. Running directly with stdout output

From the `navigator-lab/` root:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout
```

Per Section 5 configuration, Navigator launches the EE image, mounts the playbook/inventory from the project, and runs the two `assert`/`debug` tasks. A passing run shows `ok` tasks and a recap with `failed=0`. **Do not treat a passing lab run as authorization or proof for production deployment**: this example performs no SSH, WinRM, or real service operations.

If the image has not been cached yet, `pull.policy: missing` pulls it from the registry. For internal or digest-pinned images, verify the runner has registry credentials and the image source is approved.

### 7.2. Inspecting results in interactive mode

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode interactive
```

The TUI shows plays, per-host outcomes, and individual tasks; you can drill down into task details. Common controls:

| Key/command | Action |
|---|---|
| `Enter`, item number | Drill into the highlighted item |
| `Esc` or `:back` | Return to previous view |
| `/` or `:filter` | Filter displayed lines |
| `:help` | Open command and shortcut reference |
| `:log` | View Navigator logs |
| `:quit` | Exit session |
| `:rr` | Re-run the last playbook (use intentionally) |

**Be careful with `:rr`:** on playbooks that modify real infrastructure, re-running can trigger unintended actions. Use it only when fully certain of the active playbook, inventory, variables, and permissions.

### 7.3. Checking targeted hosts before running

`ansible-navigator inventory --graph` shows **what the inventory contains**; it does not tell you which hosts a playbook's `hosts: ...`, `--limit`, `when`, and patterns will select. Verify with `--list-hosts`:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout -- --list-hosts
```

In Navigator CLI syntax, **`--`** separates Navigator flags from **arguments passed straight to `ansible-playbook`**. With `--list-hosts`, Navigator prints only the hosts matched by the plays without applying changes. In the lab example, only alias `ee-lab-01` is selected.

### 7.4. Checking syntax before execution

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout -- --syntax-check
```

`--syntax-check` catches syntax errors, structural issues, and certain Ansible content loading bugs. It **does not execute full logic** or prove tasks will succeed on target OSes. Pair it with `yamllint`, `ansible-lint`, lab tests, and integration tests per project standards.

### 7.5. Previewing changes and limiting hosts

For playbooks containing state-changing tasks supported by check mode:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout \
  --check --diff --limit ee-lab-01
```

`--check` simulates changes, `--diff` shows before/after differences when supported by the module, and `--limit` **narrows** the hosts selected from `-i`. Since the lab playbook has only `assert`/`debug`, no diff is produced; the command simply shows the flags. For configs holding secrets, `--diff` can leak values: set `no_log: true` and/or `diff: false` on sensitive tasks and restrict output access.

**Do not confuse `--limit` with selecting an environment:** if `-i` points to production, `--limit app` still targets production `app` hosts. Always verify the inventory file first before limiting hosts or rollout batches.

## 8. Running Navigator without an EE

In environments without a container engine, or when testing a controller-installed `ansible-core`, disable EE explicitly:

```bash
# Works only when the controller already has required ansible-core/collections
ansible-navigator inventory -i inventories/lab/hosts.yml \
  --execution-environment false --graph --mode stdout

ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --execution-environment false --mode stdout
```

With EE disabled, installing `ansible-navigator` **does not automatically provide** `ansible-core`, collections, or plugin SDKs. Set up an appropriate virtual environment or system installation:

```bash
# Development example only; real projects must pin versions
python -m pip install ansible-core
ansible --version
ansible-galaxy collection list
```

Comparison of the two modes:

| Criterion | `--execution-environment true` | `--execution-environment false` |
|---|---|---|
| Ansible runtime | Inside the EE image | In the controller host's Python/environment |
| Container engine | Requires compatible Podman/Docker | No container engine needed |
| Collections | Primarily from image contents and mounted paths | From controller installation and paths |
| Files visible to `localhost` | Container filesystem (plus mounts) | Controller host filesystem |
| Python libraries for modules/plugins | From EE Python environment | From host Python environment |
| CI/CD reproducibility | Strong when image digest and inputs are controlled | Depends on dependency locking and host control |

A subtle pitfall is **installing a collection onto the host while still running inside an EE**, so Navigator cannot find the plugin. Installing Python SDKs on the host likewise does not fix missing libraries **inside the EE**. Use `ansible-navigator collections`, `images`, `config`, or `exec` to inspect the active execution environment.

## 9. Inspecting EE contents, configuration, and collections

Diagnostic commands that inspect without running a playbook:

```bash
# List container images available in the environment
ansible-navigator images --mode stdout

# List collections in the runtime used by Navigator
ansible-navigator collections --mode stdout

# Dump active Ansible configuration inside the runtime
ansible-navigator config dump --mode stdout

# View documentation for a built-in module
ansible-navigator doc ansible.builtin.debug --mode stdout

# Check Ansible version info from inside the EE
ansible-navigator exec --mode stdout -- ansible --version
```

`exec` executes commands **inside the EE**; do not use it to run untrusted shell scripts or print environments containing secrets. When EE is disabled, `exec` is not a host-equivalent wrapper; inspect local environments by running `ansible --version` and `ansible-galaxy collection list` directly on the controller.

### Collections and paths inside an EE

Navigator mounts the project path so playbooks and inventories are readable inside the EE, yet **not every host path exists inside the container**. If roles, collections, or custom plugins sit outside the project, or `ansible.cfg` points to an absolute host path, the container may not see them and the playbook will fail. Three common solutions:

1. Package collections, roles, and Python dependencies into a built and tested EE image.
2. Place required files inside the project directory mounted by Navigator and verify paths from inside the EE.
3. Configure authorized volume mounts for genuinely external resources with minimal read/write permissions.

For production, prefer digest-pinned EE images with fixed contents rather than dynamically installing packages from the network on every `run`. That ensures CI and controllers share identical modules and SDKs.

## 10. Managing artifacts and replaying a session

Navigator can write a **JSON playbook artifact** capturing plays, tasks, hosts, and outputs. Artifacts help review runs afterward or share results within a team, though not all captured data is safe for broad visibility.

To enable artifacts for a **secret-free lab run**:

```bash
ansible-navigator run playbooks/check.yml \
  -i inventories/lab/hosts.yml \
  --mode stdout \
  --playbook-artifact-enable true
```

The artifact file is normally written alongside the playbook with a timestamped name per default settings. Locate the path from output or configuration, then reopen it:

```bash
# Replace with the actual JSON file path generated by Navigator
ansible-navigator replay path/to/actual-artifact.json
```

`replay` **reads the artifact** for analysis; it does not re-execute the playbook. Inside the TUI, `:replay <path>` opens an artifact to inspect tasks. This is completely distinct from `:rr`, which **re-runs the playbook**.

**Protecting artifacts:** files may contain system details, debugged variables, task outputs, and potentially secrets if playbooks or logging are careless. For pass/fail pipelines, keep `playbook-artifact.enable: false`; if audit logs are needed, write them to access-controlled storage with retention and deletion policies. `no_log: true` lowers secret exposure in task results, though it does not replace auditing callbacks, plugins, and all log sinks.

## 11. Secrets, Vault, SSH, and accessing real devices

When moving from local labs to Linux, Windows, or network targets, Navigator must receive proper credentials. An EE does not automatically carry your controller's environment variables, Vault files, or files outside the project.

### 11.1. Using Vault or a secret manager

In real inventories and playbooks, encrypt secrets with **Ansible Vault** or fetch them from a secret manager; never pass `-e db_password=...` on the command line. When interactive password entry is needed, Navigator offers `--enable-prompts`, which per current documentation **switches to stdout** and **disables playbook artifact creation** to handle prompts.

```bash
# Illustrative syntax; use only on authorized lab/staging inventories
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --enable-prompts --mode stdout \
  -- --ask-vault-pass
```

This snippet requires `playbooks/site.yml`, a staging inventory, and **authorized credentials**; it is not part of the Section 4 local lab. Non-interactive CI jobs usually supply decryption keys via secret managers, credential injection, or securely mounted files/commands into the EE instead of prompts. Never commit password files to Git or enable verbose flags that print secrets.

### 11.2. SSH keys and volume mounts

Navigator supports SSH agent forwarding and mounting SSH details per runtime policy, though behavior varies by Navigator/engine version and runner permissions. If a playbook needs SSH keys outside the project, secret files, or custom CAs, configure least-privilege mounts and **verify paths inside the container**—never disable host key or TLS verification to bypass errors.

When accessing production systems, never mount your entire home directory or secret store into the EE when only one key is needed. Any container image or code able to read that mount can access all exposed files. Separate dev, staging, and production jobs with distinct credentials and approval gates.

### 11.3. Running preflight checks before real changes

A practical sequence once a staging inventory exists:

```bash
# Inspect hosts loaded by inventory
ansible-navigator inventory -i inventories/staging/hosts.yml \
  --graph --mode stdout

# Check which hosts the playbook will target
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout -- --list-hosts

# Validate playbook syntax
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout -- --syntax-check

# Preview changes on a small targeted group
ansible-navigator run playbooks/site.yml \
  -i inventories/staging/hosts.yml \
  --mode stdout --check --diff --limit app
```

Run these only with proper project files, credentials, and authorization; `--check` still connects to target hosts and some modules simulate imperfectly. Production requires approvals, health checks, and rollback—never auto-apply changes just because syntax check passed.

## 12. CI/CD workflow using `ansible-navigator`

`stdout` mode fits pipelines cleanly because it produces plain logs and exit codes. A **read-only inventory and harmless assert/debug** lab pipeline can follow this flow:

```mermaid
flowchart TD
    A[Checkout a commit] --> B[Prepare Navigator and verified EE image]
    B --> C[Inspect settings and image info]
    C --> D[Check lab inventory with graph]
    D --> E[Check list-hosts]
    E --> F[Syntax check playbook]
    F --> G[Run assert and debug playbook]
    G --> H{Result has failed=0?}
    H -->|No| I[Fail job and investigate]
    H -->|Yes| J[Proceed to separate integration testing step]
```

Example Linux/CI script run from `navigator-lab` root once Navigator and container engine are installed and the image is approved:

```bash
#!/usr/bin/env bash
set -euo pipefail

INVENTORY='inventories/lab/hosts.yml'
PLAYBOOK='playbooks/check.yml'

# Read-only inspections and pre-checks before executing playbook
ansible-navigator settings --effective
ansible-navigator inventory -i "$INVENTORY" --graph --mode stdout
ansible-navigator run "$PLAYBOOK" -i "$INVENTORY" \
  --mode stdout -- --list-hosts
ansible-navigator run "$PLAYBOOK" -i "$INVENTORY" \
  --mode stdout -- --syntax-check

# Lab playbook uses only assert/debug with no become
ansible-navigator run "$PLAYBOOK" -i "$INVENTORY" --mode stdout
```

This script still requires verifying the **working directory** and effective Navigator configuration: if `ANSIBLE_NAVIGATOR_CONFIG` points elsewhere or an environment variable overrides the image, outcomes may diverge. Strict pipelines pin image **digests**, lock Navigator/engine versions, and log Ansible/collection versions from inside the EE. Avoid `--pull-policy always` with mutable tags when strict reproducibility is required.

Add quality gates such as `yamllint`, `ansible-lint`, staging role tests, and check mode per policy. `ansible-navigator` is an execution and inspection tool, **not a substitute for software testing or infrastructure change governance**.

## 13. Common errors when using `ansible-navigator`

| Symptom | Common cause | Remediation |
|---|---|---|
| `ansible-navigator: command not found` | Navigator not installed or virtual environment not activated | Install in venv and verify `ansible-navigator --version` |
| Podman/Docker not found | EE enabled but container engine missing or inaccessible | Install/configure engine, or pass `--execution-environment false` when host has Ansible & deps |
| Cannot pull image | Wrong image name, restricted registry, unauthenticated, or `never` policy | Verify reference, registry credentials, pull policy, and approved image |
| Playbook runs `localhost` but misses host files | `local` operates inside the **EE container** filesystem | Place files inside project mount, add scoped mounts, or disable EE when appropriate |
| `couldn't resolve module/action` | Collection installed on host instead of EE, or path mismatch | Check `ansible-navigator collections`, `exec -- ansible-galaxy collection list`, image, and collection paths |
| `No inventory was parsed` or no hosts matched | Wrong `-i` path, unmounted file, or missing plugin | Run `inventory --graph`, verify paths/EE/collections and inventory syntax |
| Playbook misses group vars | Wrong `group_vars` directory or unexpected inventory | Check `--host` and `--list`; place vars alongside inventory per convention |
| TUI fails in CI | Job terminal lacks interactive TTY | Use `--mode stdout` and avoid interactive-only commands |
| `--check` still hits network or fails | Module lacks full check-mode support or requires connectivity | Test in lab/staging, understand module behavior, verify `--list-hosts` first |
| `--list` prints sensitive data | Hostvars contain secrets or connection details | Never store/print production inventory JSON in logs; use `--graph` when only listing groups |
| Dev and CI produce different outcomes | Different image, config, Python, collections, or pull policy | Pin image digest, versions, inspect `settings --sources`, and check runtime inside EE |
| Many JSON artifacts accumulate | Navigator creates playbook artifacts by default | Set `playbook-artifact.enable: false` or configure an artifact folder with retention |
| Missing Vault password inside EE | Key file/env var unmounted or not passed into container | Use scoped secret injection/volume mount, `--enable-prompts` interactively, or approved key manager |

When troubleshooting, inspect **four layers in order**: (1) Navigator settings, (2) active image/runtime, (3) loaded inventory & variables, (4) playbook/modules and host access permissions. This is far faster than randomly tweaking flags until tasks stop failing.

## 14. Hands-on exercises

### Exercise 1 — Set up the lab and compare two inventory views

Create the directory tree from Section 4. Run `ansible-navigator inventory -i inventories/lab/hosts.yml --graph --mode stdout`, then `--host ee-lab-01 --mode stdout`. Explain the difference between the **group/host tree** and **effective variables for a single host**. Confirm alias `ee-lab-01`, `ansible_connection: local`, and `lab_environment: lab`.

### Exercise 2 — Run a playbook in stdout and TUI modes

Run `playbooks/check.yml` with `--mode stdout` and note `ok` and `failed` counts. Run again with `--mode interactive`, navigating with `Enter`/`Esc`/`:help` to inspect task details. Explain why CI prefers stdout over TUI and why both modes still select **the exact same inventory**.

### Exercise 3 — Catching a command targeting the wrong hosts

Given:

```bash
ansible-navigator run playbooks/site.yml \
  -i inventories/production/hosts.yml \
  --mode stdout --check --limit app
```

Answer: which environment is targeted? Does `--limit app` switch to lab? Which steps are required **before** running this command?

**Hint:** `-i` still selects **production**; `--limit` only narrows hosts within production. First verify authorization, inventory with `--graph`, playbook targets with `--list-hosts`, and approval policies. Never treat `--check` as an absolute safety barrier.

### Exercise 4 — Comparing EE vs. local execution

In an authorized lab environment, run with a community EE image, then test the same playbook with `--execution-environment false` **after installing ansible-core on the controller**. Use `ansible-navigator config dump`, `collections`, and `ansible --version` to trace where runtime/collections come from. Explain why a collection present on your laptop may not exist in the EE.

### Exercise 5 — Designing a CI preflight validation job

Design a job validating staging inventory and playbooks: pin image digest, inspect effective config, run `--graph`, `--list-hosts`, syntax check, and `--check --diff` on an authorized host, then archive a secret-free report. State clearly when manual approval is mandatory before real execution.

## 15. Checklist before using Navigator for multi-host deployments

- [ ] Know whether `ansible-navigator` runs via an EE or controller runtime; never confuse Ansible versions.
- [ ] EE image, `ansible-core`, collections, and Python/system dependencies are selected and tested together.
- [ ] CI/production images are pinned by trusted digest, not a shifting `latest` tag.
- [ ] `ansible-navigator.yml` is reviewed; effective settings and override sources are verified.
- [ ] Run `inventory --graph` and `run -- --list-hosts` against **exactly one environment inventory**.
- [ ] Understand that `ansible_connection: local` in an EE runs **inside the container**, not on the host outside.
- [ ] Syntax checks, linting, check mode, and suitable tests run prior to real deployment.
- [ ] `--diff`, `inventory --list`, `--host`, TUI, and playbook artifacts do not expose secrets to logs or unauthorized users.
- [ ] Credentials, SSH keys, Vault IDs, and mounts follow least privilege and isolate lab/staging/production.
- [ ] Production enforces approvals, batched rollouts, health checks, and rollback—never relying on Navigator alone as a safety boundary.

## Official references

- [Ansible Navigator — Overview and examples](https://github.com/ansible/ansible-navigator): TUI/stdout modes, `run`, `inventory`, `config`, `collections` subcommands, and EEs.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): config filenames, precedence, and EE, inventory, and artifact options.
- [Ansible Navigator — Subcommands](https://docs.ansible.com/projects/navigator/subcommands/): mapping `ansible-playbook`/`ansible-inventory` to `run`/`inventory`.
- [Ansible Developer Tools — Navigator reference](https://ansible.github.io/vscode-ansible/python-tools/ansible-navigator/reference/): `--graph`, `--host`, check/diff, `--` passthrough, TUI shortcuts, and secrets/volume mounts.
- [Ansible — Running an Execution Environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): running local/remote playbooks via EE and `localhost` caveats.
- [Ansible — Community EE images](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_community_ee_image.html): `community-ee-minimal` and `community-ee-base` test images.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation limits and data exposure risks in diff output.
