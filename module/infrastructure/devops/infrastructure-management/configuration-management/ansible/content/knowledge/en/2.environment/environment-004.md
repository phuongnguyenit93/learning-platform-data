# Checking `ansible --version` and Identifying the Active Configuration

In Ansible infrastructure configuration management, the exact same inventory and playbook can behave differently across two control nodes. The cause often lies in the `ansible-core` version, Python environment, loaded `ansible.cfg` file, or environment variables overriding settings. Therefore, before connecting to target hosts, confirm **which Ansible is running** and **which configuration is actually in effect**.

## Learning Objectives

After this lesson, you will be able to:

- Run `ansible --version` and explain the key fields in the output.
- Distinguish the `ansible-core` version from the community `ansible` package version.
- Determine which `ansible.cfg` file Ansible selects according to its precedence order.
- Inspect effective configuration values and their sources using `ansible-config`.
- Diagnose common scenarios: wrong Python environment, running from a different directory, unpicked configuration file, and overridden settings.

## 1. Confirming Ansible Is Installed and Running

On a Linux, macOS, or supported Linux control node, open a terminal and run:

```bash
ansible --version
```

This command **only inspects the program on the control node**; it does not run playbooks, open SSH connections, or modify managed hosts.

Illustrative example output (paths and version numbers vary by machine):

```text
ansible [core 2.18.0]
  config file = /home/ops/projects/site/ansible.cfg
  configured module search path = ['/home/ops/.ansible/plugins/modules', '/usr/share/ansible/plugins/modules']
  ansible python module location = /home/ops/.venv/lib/python3.12/site-packages/ansible
  ansible collection location = /home/ops/.ansible/collections:/usr/share/ansible/collections
  executable location = /home/ops/.venv/bin/ansible
  python version = 3.12.6 (main, ...) (/home/ops/.venv/bin/python)
  jinja version = 3.1.4
  libyaml = True
```

| Output Line | How to Read and Meaning |
| --- | --- |
| `ansible [core ...]` | The **`ansible-core`** version executing the command. Check this against playbook and collection compatibility requirements. |
| `config file` | Path to the `ansible.cfg` file Ansible selected, or `None` if no file was selected. Primary clue for identifying the active configuration. |
| `configured module search path` | Directories searched for additional modules outside collection lookup mechanisms. |
| `ansible python module location` | Where Ansible's Python code is installed; helpful when spotting multiple installations. |
| `ansible collection location` | Root directories searched when loading collections. |
| `executable location` | Path of the invoked `ansible` executable; helps verify the virtual environment or installation path. |
| `python version` | Version and path of Python used to **run Ansible on the control node**; not Python on target machines. |
| `jinja version`, `libyaml` | Template engine and YAML parsing support info; these lines may vary by version/installation. |

**Distinguishing the two versions:** `ansible --version` reports the `ansible-core` version, even when you installed the community `ansible` package containing core and collections. If the community package is installed and the command is available, run `ansible-community --version` to see the **`ansible` package** version. Do not infer the community package version solely from the `ansible [core ...]` line.

If the terminal reports `ansible: command not found`, check the command path and active environment:

```bash
command -v ansible
python3 -m pip show ansible-core
```

`pip show` only reflects packages in the environment of the invoked `python3`; if `ansible` comes from `pipx`, another virtual environment, or the OS package manager, the two outputs may not belong to the same installation. Prefer cross-checking `executable location` and `ansible python module location` in `ansible --version`.

## 2. Where Does Ansible Look for `ansible.cfg`?

`ansible.cfg` is a program-level configuration file, usually in INI format with sections such as `[defaults]`, `[privilege_escalation]`, or `[ssh_connection]`.

Ansible searches for the file in the order below and **loads only the first matching file**; it does not merge multiple `ansible.cfg` files:

| Priority | Location | Common Use Case |
| --- | --- | --- |
| 1 (highest) | Path specified by the `ANSIBLE_CONFIG` environment variable | Explicitly select a file for a session or single command. |
| 2 | `./ansible.cfg` in the **current working directory** | Project-specific configuration. |
| 3 | `~/.ansible.cfg` in the user's home directory | Personal default configuration. |
| 4 | `/etc/ansible/ansible.cfg` | System-wide configuration. |

Example project structure:

```text
site-automation/
├── ansible.cfg
├── inventory/
│   └── hosts.ini
├── playbooks/
│   └── deploy.yml
└── roles/
```

When standing in `site-automation/` and running `ansible --version`, `config file` may be `.../site-automation/ansible.cfg`. If you change to another directory and invoke `ansible-playbook /path/to/site-automation/playbooks/deploy.yml`, Ansible **does not automatically pick up `ansible.cfg` next to the playbook**. Configuration file lookup still depends on your working directory and `ANSIBLE_CONFIG` at invocation time.

> **Security note:** Because of the risk of loading configuration written by others, Ansible will not automatically use `ansible.cfg` in a working directory that is world-writable. This can happen in some shared folders or mounts in WSL. Fix the directory permissions on your project rather than ignoring this warning.

To explicitly choose a configuration file when running from elsewhere, set the environment variable inline with the command:

```bash
ANSIBLE_CONFIG=/home/ops/projects/site/ansible.cfg ansible --version
ANSIBLE_CONFIG=/home/ops/projects/site/ansible.cfg ansible-config dump --only-changed
```

To keep it for the entire Bash/Zsh shell session:

```bash
export ANSIBLE_CONFIG=/home/ops/projects/site/ansible.cfg
ansible --version
unset ANSIBLE_CONFIG
```

Replace the illustrative paths with real paths. `ANSIBLE_CONFIG` affects **which file is selected**, whereas other variables such as `ANSIBLE_FORKS` can override **a specific configuration value** inside the chosen file.

## 3. Identifying the Effective Configuration

`ansible --version` tells you which file was chosen, but **not all final effective values**. Some settings may come from environment variables or be overridden by commands, playbooks, or Ansible variables. Use the built-in tool:

```bash
# List all configuration values the tool can report.
ansible-config dump

# Show only values differing from defaults.
ansible-config dump --only-changed

# View the contents of the currently selected ansible.cfg file.
ansible-config view

# View available options, data types, and how to configure them.
ansible-config list
```

Illustrative example output of `ansible-config dump --only-changed`:

```text
DEFAULT_FORKS(/home/ops/projects/site/ansible.cfg) = 7
DEFAULT_HOST_LIST(/home/ops/projects/site/ansible.cfg) = ['/home/ops/projects/site/inventory/hosts.ini']
```

In this output format, the part in parentheses shows the **source of the value** (for example, a file path or environment variable); the part after `=` is the effective value within the scope `ansible-config` inspects. Printed option names, sources, and paths may vary by version and environment.

| Command | Question Answered | Limitations to Remember |
| --- | --- | --- |
| `ansible --version` | Which Ansible/Python is running and which config file is chosen? | Does not list individual effective settings. |
| `ansible-config view` | What is written in the selected config file? | Does not show values overridden by environment variables. |
| `ansible-config dump --only-changed` | Which settings differ from defaults and from what source? | Does not show settings still at defaults; does not represent all host/playbook-level variables. |
| `ansible-config dump` | What are the configuration values currently known to the tool? | Long output; filter to the item under investigation. |
| `ansible-config list` | How is an option declared and configured? | Reference documentation, not a report of active runtime values. |

When you want to inspect a specific file directly, you can pass `-c` **to `ansible-config`**:

```bash
ansible-config dump -c /home/ops/projects/site/ansible.cfg --only-changed
ansible-config view -c /home/ops/projects/site/ansible.cfg
```

Here `-c` is a flag on **`ansible-config` to inspect a config file**; it does not mean subsequent `ansible` or `ansible-playbook` runs will automatically use that file. Do not mechanically pass `-c` to `ansible`: on `ansible`, `-c` selects the *connection* type.

### 3.1. Understanding Override Precedence

For **configuration settings**, the corresponding `ANSIBLE_*` environment variable generally takes precedence over the value in `ansible.cfg`. When a behavior can be specified at multiple levels, Ansible also evaluates command-line options, playbook keywords, and variables; certain host/group variables or `-e` variables can determine the final result. Therefore, never assume `inventory = ...` or `remote_user = ...` in `ansible.cfg` is always the value used in every run.

Example:

```ini
# ansible.cfg
[defaults]
forks = 7
inventory = ./inventory/hosts.ini
```

```bash
# Inspect project settings.
ansible-config dump --only-changed

# Override concurrency only for this command invocation.
ANSIBLE_FORKS=10 ansible-config dump --only-changed
```

In the second invocation, `DEFAULT_FORKS` may show source `env: ANSIBLE_FORKS` and value `10`, even though `ansible.cfg` still says `forks = 7`. If you then run `ansible-playbook -f 20 ...`, the `-f` CLI option takes effect for that run's fork count. Note that `ansible-config` inspects configuration settings; to investigate a playbook's final behavior, also inspect CLI arguments and variables passed at execution time.

### 3.2. Watch Relative Paths

For many path-style options, Ansible resolves relative paths based on the directory containing the **selected config file**, not necessarily the current directory. Thus, putting `inventory = ./inventory/hosts.ini` in `site-automation/ansible.cfg` points to the project's inventory even when that config file is selected from another directory. Always run `ansible-config dump --only-changed` to verify how paths resolve in the actual environment.

## 4. Hands-On: Observing Config Files and Environment Variables

The following experiment operates solely on the control node; no target hosts or SSH connections are needed. Commands assume a Bash/Zsh shell with Ansible installed.

**Step 1 — Create a dedicated lab directory.**

```bash
mkdir -p ~/ansible-config-lab
cd ~/ansible-config-lab

cat > ansible.cfg <<'EOF'
[defaults]
inventory = ./hosts.ini
forks = 7
EOF

cat > hosts.ini <<'EOF'
[lab]
localhost ansible_connection=local
EOF
```

**Step 2 — Identify the selected file and its values.**

```bash
pwd
ansible --version
ansible-config view
ansible-config dump --only-changed
```

Expected:

1. `config file` points to `~/ansible-config-lab/ansible.cfg` (the real path normally has `~` expanded).
2. `ansible-config view` displays the two settings `inventory` and `forks`.
3. `ansible-config dump --only-changed` shows the corresponding settings, typically named `DEFAULT_HOST_LIST` and `DEFAULT_FORKS`, along with their config-file source.

**Step 3 — Test environment variable precedence.**

```bash
ANSIBLE_FORKS=10 ansible-config dump --only-changed
ansible-config dump --only-changed
```

In the first command, `DEFAULT_FORKS` is `10`; in the next, it returns to `7` because `ANSIBLE_FORKS=10` applies only to **that single command**. This helps separate errors caused by shell/CI environment variables from the contents of `ansible.cfg`.

**Step 4 — Observe the effect of the working directory.**

```bash
cd ~
ansible --version
ANSIBLE_CONFIG="$HOME/ansible-config-lab/ansible.cfg" ansible --version
```

The first call no longer finds `ansible.cfg` in the lab directory by default; Ansible may pick `~/.ansible.cfg`, `/etc/ansible/ansible.cfg`, or report `None`, depending on the machine. The second call selects the lab file via `ANSIBLE_CONFIG`. If `ANSIBLE_CONFIG` was already exported in your environment, inspect and unset it when testing default lookup behavior:

```bash
printf 'ANSIBLE_CONFIG=%s\n' "${ANSIBLE_CONFIG:-<unset>}"
# Run unset only if you want to clear an exported value in this shell.
unset ANSIBLE_CONFIG
```

## 5. Troubleshooting Common Issues

| Symptom | Cause to Check | Verification and Resolution |
| --- | --- | --- |
| `ansible: command not found` | Not installed, virtual environment not activated, or `PATH` missing the command. | Check `command -v ansible`, Python environment, and installation method. |
| Different Ansible versions across terminals | Each terminal uses a different virtual environment, `pipx`, or `PATH`. | Compare `executable location`, `python version`, and `ansible python module location`. |
| `config file = None` | No matching file found, or file at the expected location was not selected. | Check `pwd`, `ANSIBLE_CONFIG`, filename, read permissions, and lookup order. `None` does not mean Ansible has no defaults. |
| Ansible loads the "wrong" `ansible.cfg` | Command run from a different directory, `ANSIBLE_CONFIG` is set, or a higher-priority file exists. | Run `pwd`, `ansible --version`, check `ANSIBLE_CONFIG`; explicitly select the project file when needed. |
| `./ansible.cfg` exists but is not loaded | Working directory is world-writable. | Check directory permissions, fix permissions or mount options, and re-run. |
| File lists one value, Ansible uses another | Overridden by environment variable or execution-level arguments/data; or misunderstood relative path. | Compare `ansible-config view` with `ansible-config dump --only-changed`, inspect CLI args and playbook/inventory variables. |
| `--only-changed` omits an expected setting | Setting is still at its default, or you are inspecting a different config than intended. | Run `ansible --version`, then `ansible-config dump` and filter for the setting name. |

When collecting evidence for an automation run (CI/CD or multi-host operations), save **`ansible --version` output**, the **selected config path**, and **relevant entries from `ansible-config dump --only-changed`**. Do not expose passwords, tokens, or sensitive environment/config contents in public logs; Ansible secrets should be managed via an appropriate mechanism such as Ansible Vault.

## 6. Knowledge Self-Check

1. Why can two people running `ansible-playbook` from the same repository still load two different `ansible.cfg` files?
2. If `ansible --version` shows `config file = None`, can Ansible still use default values and environment variables?
3. Which command should you use to determine whether the active `forks` value comes from a file or from `ANSIBLE_FORKS`?
4. Why is `ansible-config view` insufficient to determine the final inventory or SSH account used when running a playbook?

**Answer hints:** (1) Different working directories, `ANSIBLE_CONFIG` variable, or a higher-priority file; (2) Yes; (3) `ansible-config dump --only-changed` (or `dump` if checking defaults); (4) Because environment variables, CLI options, and playbook or inventory variables/keywords can also alter behavior.

## References

- [Ansible — Installing Ansible: Confirming your installation](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html)
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — `ansible-config` CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html)
