# Inspecting Configuration with `ansible-config` and Documentation with `ansible-doc`

## 1. Why Do We Need Two Lookup Tools?

When operating Ansible, two categories of questions come up frequently:

- **"How is Ansible currently configured?"** For example: which `ansible.cfg` is Ansible reading, where is the default inventory, how many parallel processes run, or which environment variable is altering settings?
- **"How is this module or plugin used?"** For example: what parameters does `ansible.builtin.copy` require, how does the `ssh` plugin work, how do you write a valid task, or what data does a lookup plugin provide?

Ansible provides two built-in commands that run on the **control node** to answer these questions directly:

| Tool | Primary Purpose | Typical Question |
| --- | --- | --- |
| `ansible-config` | Lists and inspects configuration settings, default values, current values, and sources | "What is `DEFAULT_FORKS` currently set to, and why?" |
| `ansible-doc` | Displays documentation for modules, plugins, keywords, and components available in the Ansible environment | "How does `ansible.builtin.template` expect `src` and `dest`?" |

This lesson belongs to the **Environment** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. Looking up both sources accurately forms the baseline before working with inventories, playbooks, modules, Jinja2, roles, collections, Vault, or rolling out changes across multiple machines.

> **Key takeaway:** `ansible-config` describes *the configuration of the Ansible run itself*; `ansible-doc` describes *how to use an Ansible component*. Neither tool modifies managed nodes when you only run the inspection commands covered in this lesson.

## 2. Checking the Environment Before Looking Things Up

Open a terminal **on the control node** with `ansible-core` or the `ansible` package installed, and check:

```bash
# Version and runtime environment info
ansible --version

# Help and version of the config tool
ansible-config --help
ansible-config --version

# Help and version of the documentation tool
ansible-doc --help
ansible-doc --version
```

`ansible --version` output typically includes the `ansible-core` version, recognized `config file` location, module directories, and executable path. This helps when a machine has multiple Python environments, virtual environments, or Execution Environments: running a command in a different environment can expose a **different set of configs and collections**.

Illustrative example (paths and versions vary):

```text
ansible [core X.Y.Z]
  config file = /home/operator/project/ansible.cfg
  ...
```

If `ansible` or `ansible-doc` is not recognized, check your installation environment and active `PATH` first. Do not guess parameter names for your running Ansible release based solely on guides written for another version.

## 3. Which `ansible.cfg` File Does Ansible Choose?

Ansible can read settings from INI configuration files, environment variables, CLI options, playbook keywords, and Ansible variables. Specifically for **selecting an `ansible.cfg` file**, Ansible searches in order:

1. The path specified in the `ANSIBLE_CONFIG` environment variable, if set.
2. `ansible.cfg` in the **current working directory**.
3. `~/.ansible.cfg` in the home directory.
4. `/etc/ansible/ansible.cfg`.

Ansible picks the **first file found** and does not merge the files above. One security note: under normal conditions, Ansible ignores an `ansible.cfg` located in a world-writable working directory. If you use `ANSIBLE_CONFIG` to choose a file explicitly, make sure the path and file permissions are properly controlled.

Lookup flow:

```mermaid
flowchart TD
    A["Launch Ansible on control node"] --> B{"Is ANSIBLE_CONFIG set?"}
    B -->|Yes| C["Use the specified file"]
    B -->|No| D{"Does ansible.cfg exist in CWD<br/>and is directory safe?"}
    D -->|Yes| E["Use ./ansible.cfg"]
    D -->|No| F{"Does ~/.ansible.cfg exist?"}
    F -->|Yes| G["Use ~/.ansible.cfg"]
    F -->|No| H{"Does /etc/ansible/ansible.cfg exist?"}
    H -->|Yes| I["Use /etc/ansible/ansible.cfg"]
    H -->|No| J["Use defaults<br/>and other config sources"]
```

The order above **applies only to choosing the configuration file**. Among configuration settings, relevant environment variables usually take precedence over values in `ansible.cfg`; many behaviors can also be overridden by CLI arguments, playbook keywords, or host variables. Thus, looking at `ansible.cfg` alone is not enough to conclude how every task will run.

## 4. Inspecting Configuration with `ansible-config`

### 4.1. Five Main Actions

General syntax:

```bash
ansible-config <action> [options]
```

| Action | Purpose | Typical Command |
| --- | --- | --- |
| `list` | View supported settings, descriptions, data types, defaults, and how to configure them | `ansible-config list` |
| `dump` | View current configuration values after processing relevant configuration sources | `ansible-config dump` |
| `view` | View contents of the selected configuration file | `ansible-config view` |
| `init` | Generate a reference configuration template | `ansible-config init --disabled` |
| `validate` | Check configuration using the validation mechanism of the active Ansible version | `ansible-config validate` |

These actions can accept `-c`/`--config` to specify a configuration file; `list`, `dump`, `init`, and `validate` support format options; some actions accept `-t`/`--type` to focus on a plugin type. Check `ansible-config <action> --help` for options supported in your current version.

### 4.2. `list`: "Which Settings Exist?"

```bash
# List Ansible settings supported by this environment
ansible-config list

# Limit to core (base) settings
ansible-config list -t base

# Focus on connection plugin types
ansible-config list -t connection
```

`list` output is useful when finding the **exact setting name**, description, default value, INI key, and corresponding environment variable. For example, the setting controlling parallel worker count has the internal name `DEFAULT_FORKS`, configured via the `forks` key under `[defaults]` or the corresponding environment variable.

The `-t` option refers to the **configuration/plugin type**, not a hostname or inventory group. Which settings appear depends on your Ansible version and installed plugins/collections.

### 4.3. `dump`: "Which Values Are Effective in the Config Layer?"

```bash
# View all loaded configuration values
ansible-config dump

# Show only items differing from defaults, convenient for debugging
ansible-config dump --only-changed

# Inspect settings based on a specific file
ansible-config dump -c ./ansible.cfg

# Inspect settings for connection plugins
ansible-config dump -t connection
```

Sample output lines might look like (**illustrative only**; values and source labels vary by version):

```text
DEFAULT_FORKS(default) = 5
DEFAULT_HOST_LIST(/path/to/ansible.cfg) = ['/path/to/inventory.ini']
```

The text in parentheses identifies the value's source, such as default, a config file, or an environment variable. Use `--only-changed` to cut noise and highlight settings differing from defaults.

**Important limitation:** `ansible-config dump` reflects the **configuration settings** layer loaded by Ansible. It **does not simulate the full context of a task or host**. For instance, `ansible_user` in an inventory can override the default login account setting, and `-i` when running a playbook can change the active inventory. To investigate per-host behavior, inspect inventories, playbooks, variables, and execution flags as well.

### 4.4. `view`: "What Is Inside the Selected Config File?"

```bash
# Display the contents of the active config file, if any
ansible-config view

# View a specific file
ansible-config view -c ./ansible.cfg
```

This command answers "what is written in the file?"; `dump` is better when you need to know "how is Ansible interpreting the config values?". If a value in the file differs from what `dump` reports, check environment variables, the selected file path, and higher-precedence config sources.

### 4.5. `init`: "How to Generate a Reference `ansible.cfg`?"

```bash
# Generate a template in a new file to inspect available options
ansible-config init --disabled > ansible-reference.cfg

# Generate a broader template including plugin-type settings
ansible-config init --disabled -t all > ansible-all-reference.cfg
```

`--disabled` comments out entries so you can read comments and choose which keys to enable. Both commands **write files in the current directory** and the shell may overwrite existing files of the same name; only target unused filenames or intentionally prepared paths. Do not copy an entire template as an active config without understanding each setting: minimal configs are easier to maintain.

Example minimal `ansible.cfg` for a project:

```ini
[defaults]
inventory = ./inventory.ini
forks = 10
roles_path = ./roles
```

For many path settings, Ansible resolves relative paths relative to the location of the selected `ansible.cfg`. Exceptions exist per setting; check specific definitions via `ansible-config list` or official docs.

### 4.6. `validate`: "Are There Issues with the Config File?"

```bash
# Validate the active config
ansible-config validate

# Validate a specifically indicated file
ansible-config validate -c ./ansible.cfg
```

The `validate` action exists in current Ansible versions; if your installed version lacks this action, check `ansible-config --help` and use the validation checks your version supports. Validating config does not replace `ansible-playbook --syntax-check`, real connectivity checks, privilege verification, or dry-run testing.

## 5. Hands-On: Distinguishing Config Files from Active Values

Suppose a project has:

```ini
# ansible.cfg
[defaults]
inventory = ./inventory.ini
forks = 10
```

On Linux/macOS, run in the project directory:

```bash
# Confirm which file Ansible selects
ansible --version

# Inspect contents of the selected file
ansible-config view

# Inspect settings changed from defaults
ansible-config dump --only-changed

# Apply an environment variable value for one specific invocation
ANSIBLE_FORKS=3 ansible-config dump --only-changed
```

In the last command, `ANSIBLE_FORKS` is set for **that command process only**; the `forks` value in the file stays unchanged. This experiment demonstrates that environment variables can override file settings. Since output can be long, filter manually for `DEFAULT_FORKS`. The inline variable syntax above follows POSIX shell conventions; PowerShell and other shells use their own syntax for setting environment variables.

**Common pitfall:** `-c` in `ansible-config dump -c ./ansible.cfg` means **specify the config file**. In `ansible-playbook -c ssh`, `-c` means **connection type**. Always check `--help` for the exact command you are running.

## 6. Inspecting Documentation with `ansible-doc`

### 6.1. Looking Up Default Modules

`ansible-doc` reads documentation bundled with plugins/modules that the Ansible environment **can find**. By default, the plugin type queried is `module`:

```bash
# List modules and short descriptions
ansible-doc -l

# Equivalent, explicitly specifying type module
ansible-doc -t module -l

# Read full docs for the file-copy module
ansible-doc ansible.builtin.copy

# View a snippet suitable for inserting into a playbook
ansible-doc -s ansible.builtin.copy
```

Module documentation typically includes a description, a list of **options** (parameters), data types, required flags, defaults, notes, examples, and **return values**. Not every module has an identical output structure.

When checking a module, pay attention to:

1. **Fully Qualified Collection Name (FQCN):** `ansible.builtin.copy`, `ansible.builtin.template`, or `ansible.builtin.apt`. FQCN clarifies which collection owns the module.
2. **Required parameters:** such as `dest` for `ansible.builtin.copy`, and mutual/conditional rules between `src` and `content`.
3. **Valid types and choices:** `bool`, `path`, `list`, or choices like `present`/`absent` depending on the module.
4. **Idempotency, check mode, diff mode:** support levels are **per-module** properties; never assume all modules support them identically.
5. **Runtime requirements:** for instance, many Linux modules need Python on the managed node; some plugins run logic on the control node.

### 6.2. Reading Snippets and Writing Context-Appropriate Tasks

`ansible-doc -s` prints snippets for supported plugin types, including modules; snippets are not always complete playbooks. Example constructed after checking `ansible.builtin.copy`:

```yaml
---
- name: Manage config file on web servers
  hosts: web
  become: true
  tasks:
    - name: Deploy application config
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/myapp/app.conf
        owner: root
        group: root
        mode: '0644'
```

In this example, `src` is the source file on the control node (in task context), and `dest` is the path on the managed node. You can read `ansible-doc ansible.builtin.copy` to check options related to symlinks, backups, checksums, file permissions, and `--check`/`--diff` support. The target directory `/etc/myapp` must exist or be created by an appropriate task.

To look up the Jinja2 template rendering module:

```bash
ansible-doc ansible.builtin.template
ansible-doc -s ansible.builtin.template
```

Read `src` and `dest` and distinguish: `template` **renders Jinja2 content** into a file on the target machine; `copy` copies content as instructed by the module. Choosing the right module keeps playbooks clear and repeatable.

### 6.3. Selecting the Right Plugin Type with `-t`

`ansible-doc` is not limited to modules. `-t` specifies the component type you want to view:

| Lookup Type | Example Command | When to Use |
| --- | --- | --- |
| **Module** | `ansible-doc -t module ansible.builtin.copy` | Need task parameters |
| **Connection plugin** | `ansible-doc -t connection ansible.builtin.ssh` | Looking up SSH connection options |
| **Lookup plugin** | `ansible-doc -t lookup ansible.builtin.env` | Need data from the control node environment |
| **Inventory plugin** | `ansible-doc -t inventory ansible.builtin.ini` | Checking how an inventory format is parsed |
| **Keyword** | `ansible-doc -t keyword become` | Understanding a playbook keyword |
| **Filter plugin** | `ansible-doc -t filter ansible.builtin.default` | Inspecting a Jinja2 filter |

Examples when searching for plugins rather than knowing the exact name beforehand:

```bash
# List lookup plugins
ansible-doc -t lookup -l

# List connection plugins
ansible-doc -t connection -l

# Inspect a specific lookup plugin
ansible-doc -t lookup ansible.builtin.env

# Inspect a playbook keyword
ansible-doc -t keyword become
```

Other types supported by `ansible-doc` can include `become`, `callback`, `strategy`, `test`, `role`, `vars`, `shell`, `cache`, and network plugin groups. The exact list depends on your version; check `ansible-doc --help`. The `-s` option is currently documented for `module`, `lookup`, and `inventory`; do not use `-s` on every plugin type by default.

### 6.4. Filtering Lists and Exporting Data for Tooling

```bash
# List modules found by Ansible
ansible-doc -t module -l

# View plugin names alongside source file paths
ansible-doc -t module -F

# Export module documentation as JSON
ansible-doc -t module -j ansible.builtin.copy
```

`-F` is helpful when module/plugin names collide or when you need to see which installation provides it. `-j` lets other tools consume structured documentation; JSON represents module docs, not live state from a running host.

In projects using collections, short names can be ambiguous. For example, a module in `community.general` appears only when that collection is installed in a path Ansible searches. Use **FQCN** when writing playbooks and reading docs to avoid confusion across collections.

## 7. Real-World Scenario: How Config and Docs Affect Playbooks

Suppose an operations team needs to deploy two web servers via an inventory using a Jinja2 template and an Nginx installation role. One engineer sees 10 hosts running in parallel locally, while CI runs only 5; another engineer forgets whether the `template` module supports `mode`.

Troubleshooting workflow:

```mermaid
flowchart TD
    Q["Start investigating discrepancy"] --> A{"Runtime behavior differs<br/>or task syntax unclear?"}
    A -->|"Runtime behavior differs"| B["ansible --version<br/>ansible-config view"]
    B --> C["ansible-config dump --only-changed"]
    C --> D["Check file, env vars,<br/>CLI, inventory, and host vars"]
    A -->|"Task syntax unclear"| E["ansible-doc -t module ansible.builtin.template"]
    E --> F["Check options, examples, return values"]
    F --> G["Write task with FQCN and<br/>validate playbook"]
    D --> H["Verify results in the target environment"]
    G --> H
```

Combining the lookup results:

- For concurrency, `ansible-config dump` reveals the `forks` value in the configuration layer and its source; also check `-f`/`--forks` passed to `ansible-playbook`, since CLI flags can override config.
- For the template module, `ansible-doc ansible.builtin.template` shows parameters and usage limits; the engineer can write a task rendering files under `/etc/...` with proper `become` privileges.
- For roles and collections, if a required module is missing from `ansible-doc -l`, inspect which collections are installed in the control environment. Modules in another collection may have different FQCNs and runtime requirements.
- For sensitive data, `ansible-doc` can point out parameters accepting passwords; manage secrets via Vault or a secret store and use `no_log: true` on appropriate tasks. Never put secrets in examples or public log outputs.

## 8. Common Errors and Root-Cause Diagnosis

| Symptom | Potential Cause | Check Step |
| --- | --- | --- |
| `ansible-config view` shows an unexpected file | `ANSIBLE_CONFIG` points elsewhere; working directory changed | `ansible --version` to see `config file`; inspect execution environment |
| Editing `ansible.cfg` does not change behavior | Editing an unselected file, or a higher-precedence source overrides the value | `ansible-config dump --only-changed`; compare env vars, CLI, and host vars |
| `ansible-config dump` does not show the expected SSH user | Account comes from `ansible_user` in inventory/playbook, not just core config | Inspect inventory and Ansible variables for the active host |
| `ansible-doc <name>` cannot find module | Wrong FQCN, missing collection, different Python environment, or wrong collection path | `ansible --version`, `ansible-doc -l`, collection name to install |
| `ansible-doc -s` reports invalid option | Plugin type does not support snippets or invalid flag combination | `ansible-doc --help`, run full `ansible-doc -t <type> <name>` |
| Parameters work on laptop but fail in CI | Different `ansible-core`, collection, or runtime versions | Compare versions, `ansible-doc` output, and plugin paths in both environments |
| `ansible-config validate` not recognized | Older Ansible version or different CLI build | `ansible-config --help`, upgrade carefully or use checks supported by that version |

### Misconceptions to Avoid

**"Reading `ansible.cfg` tells you every effective setting."** Distinguish the selected file, environment variables, CLI flags, keywords, and host variables; they have different precedence levels.

**"`ansible-config dump` reports every playbook variable."** `dump` covers tool-level configuration settings. Inventory variables, `hostvars`, `extra-vars`, and module-specific parameters must be checked in their respective sources.

**"`ansible-doc` lists every module on the Internet."** It reads documentation for plugins/modules found in the current installation. Website docs may list collections not yet installed on your control node.

**"`ansible-doc -s` produces a ready-to-run playbook."** A snippet is only a parameter skeleton; you still need `hosts`, task placement, variables, permissions, associated files/templates, and actual testing.

**"Checking config is enough to deploy safely."** You still need to verify inventories, use `--syntax-check`, run `--check`/`--diff` where supported, limit scope, and verify outcomes.

## 9. Self-Verification Practice Exercise

Practice in a test directory on a control node with Ansible installed. Each step yields observable evidence:

1. Run `ansible --version` and note the `config file` path and `ansible-core` version.
2. Use `ansible-config list` to locate `DEFAULT_FORKS`; identify its INI key and corresponding environment variable.
3. Prepare a small `ansible.cfg` with `forks = 10`; run `ansible-config dump -c ./ansible.cfg --only-changed` to observe the resolved value. Do not overwrite your active project's file.
4. Re-run with `ANSIBLE_FORKS` set differently from the file value and observe the source and value printed by `dump`.
5. Use `ansible-doc ansible.builtin.copy` and `ansible-doc -s ansible.builtin.copy` to identify `src`, `dest`, and `mode`, then write a task deploying a file with explicit permissions.
6. Run `ansible-doc -t lookup ansible.builtin.env` and explain why this lookup reads the **control node** environment rather than automatically reading environment variables on managed nodes.
7. Run `ansible-doc -t keyword become` and distinguish this keyword from module parameters and initial login privileges.

**Completion criteria:** you can show where Ansible obtains its config file, distinguish default values from overridden values, read module/plugin docs by FQCN, and explain why two control nodes running the same playbook can produce different outcomes when configs, collections, or versions diverge.

## Official References

- [Ansible — ansible-config CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html): `list`, `dump`, `view`, `init`, `validate` actions and options.
- [Ansible — ansible-doc CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-doc.html): inspecting modules, plugins, keywords, snippets, paths, and JSON format.
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): settings catalog and configuration mechanisms.
- [Ansible — Precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence of config, CLI, playbooks, and variables.
- [Ansible — Configuring Ansible](https://docs.ansible.com/projects/ansible/latest/intro_configuration.html): creating and organizing `ansible.cfg`.
