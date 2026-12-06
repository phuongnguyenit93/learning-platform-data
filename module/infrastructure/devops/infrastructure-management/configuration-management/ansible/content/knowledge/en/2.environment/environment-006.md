# Configuring Project-Scoped `ansible.cfg`

When starting with Ansible, you can run `ansible` or `ansible-playbook` by passing full inventory paths, concurrency counts, and other options on the command line. As a project grows, manual commands easily diverge: one teammate uses a test inventory, another uses a system inventory, and the CI pipeline runs from a different directory and loads an unexpected configuration.

**`ansible.cfg` is Ansible's configuration file on the control node.** Placing an appropriate configuration file directly in the project directory helps the team standardize defaults such as inventory, role/collection paths, parallel worker counts, and SSH key-checking behavior. The goal is not to cram every setting into one file, but to provide a **reproducible starting point**, then use inventories, variables, playbooks, and CLI options to express necessary differences across environments.

This lesson belongs to the **Environment** section of Ansible: you will learn where Ansible looks for `ansible.cfg`, how to configure it at project scope, how to verify the actually effective configuration, and how to operate safely with multiple inventories, hosts, and contributors.

## 1. Distinguishing the Scope and Role of `ansible.cfg`

Ansible uses multiple data sources for different purposes:

| Component | What It Manages | Examples |
| --- | --- | --- |
| `ansible.cfg` | Defaults for the **Ansible tool on the control node** | `inventory`, `roles_path`, `forks`, `host_key_checking` |
| Inventory and `group_vars` / `host_vars` | Managed hosts, host groups, and per-host/group variables | `ansible_host`, `ansible_user`, `ansible_port` |
| Playbooks / roles | Configuration tasks to execute | Installing Nginx, rendering Jinja2 templates, starting services |
| Collections | Extended content: packaged modules, plugins, roles, and playbooks | `community.general`, `ansible.posix` |
| Ansible Vault | Encrypting sensitive data stored in files | Passwords or tokens in encrypted variable files |

For example, `forks = 10` is a default concurrency setting for project runs. Meanwhile, which hosts use the `deploy` account should live in inventory/group vars when it varies by environment. Application config contents belong in Jinja2 templates or variables, not mixed into `ansible.cfg`.

**Project scope** here means how files, working directories, and environment variables are organized so every Ansible invocation from the project loads the right configuration. Unlike some other tools, Ansible does not automatically search parent directories of a playbook for `ansible.cfg`.

## 2. In What Order Does Ansible Search for `ansible.cfg`?

Ansible picks the **first file found** in the following precedence order:

1. The path specified by the `ANSIBLE_CONFIG` environment variable, if set.
2. `./ansible.cfg` in the **current working directory (CWD)**.
3. `~/.ansible.cfg` in the user's home directory.
4. `/etc/ansible/ansible.cfg` system-wide.

If none of these files is found, Ansible uses built-in defaults. Ansible **does not merge** multiple `ansible.cfg` files simultaneously; once one file is chosen, lower-priority files are ignored.

```text
Example standing in /home/dev/web-automation:

Is ANSIBLE_CONFIG set? ─────── Yes ──> Use the specified file
             │ No
             ▼
Does ./ansible.cfg exist? ──── Yes ──> Use the current directory's file
             │ No
             ▼
Does ~/.ansible.cfg exist? ─── Yes ──> Use the user's file
             │ No
             ▼
/etc/ansible/ansible.cfg? ──── Yes ──> Use the system file
             │ No
             ▼
        Use built-in defaults
```

**Note:** opening or referencing a playbook at `/home/dev/web-automation/playbooks/site.yml` does not cause Ansible to automatically find `/home/dev/web-automation/ansible.cfg` if you run the command from another directory. This is a common reason for running the right playbook against the wrong inventory or collection path.

To explicitly choose a file in a shell session:

```bash
export ANSIBLE_CONFIG=/home/dev/web-automation/ansible.cfg
ansible --version
ansible-config dump --only-changed
```

`ANSIBLE_CONFIG` is a **configuration-file selector variable**. Variables such as `ANSIBLE_INVENTORY`, `ANSIBLE_FORKS`, or `ANSIBLE_HOST_KEY_CHECKING`, by contrast, can **override a specific setting** read from the active file.

### Protecting the Working Directory

Ansible will not automatically load `./ansible.cfg` if the current directory is world-writable, because another user could plant a malicious configuration file there. Place your project in a directory with appropriate permissions—pay special attention to host mounts, containers, or WSL directories. Setting `ANSIBLE_CONFIG` can explicitly select a file, but it **does not make an untrusted configuration file safe**.

## 3. Creating a Project Structure to Manage Configuration

Suppose a team manages web servers over SSH. An illustrative layout:

```text
web-automation/
├── ansible.cfg
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── playbooks/
│   └── site.yml
├── roles/
├── collections/
│   └── requirements.yml
└── README.md
```

In this structure:

- `ansible.cfg` sits at the project root, where team members normally run commands.
- `inventories/dev` and `inventories/prod` hold host sources and corresponding variables; do not mix development and production hosts.
- `roles/` holds project-managed or installed roles.
- `collections/requirements.yml` declares required collections; installed collections can live under `collections/ansible_collections/<namespace>/<collection>`.
- `playbooks/site.yml` is the main entry point for deployment operations.

This is a reference layout. If your organization has its own layout conventions, adapt accordingly, as long as paths are declared explicitly and everyone can verify the active configuration.

### Example Development Environment Inventory

`inventories/dev/hosts.yml`:

```yaml
all:
  children:
    webservers:
      hosts:
        web01-dev.example.net:
          ansible_host: 192.0.2.10
        web02-dev.example.net:
          ansible_host: 192.0.2.11
```

`inventories/dev/group_vars/all.yml`:

```yaml
ansible_user: deploy
ansible_port: 22
```

IP addresses here belong to documentation-reserved ranges; substitute real test environment addresses when practicing. For `group_vars` to be loaded with the inventory, place them beside the inventory source as shown. Ansible supports other layouts, but standardizing on one makes maintenance easier.

## 4. Writing the Project's `ansible.cfg`

`ansible.cfg` uses **INI format**, not YAML. Section names sit in square brackets; each option has the form `key = value`.

Create `web-automation/ansible.cfg` with:

```ini
[defaults]
inventory = ./inventories/dev/hosts.yml
roles_path = ./roles
collections_path = ./collections
forks = 10
timeout = 20
host_key_checking = True

[privilege_escalation]
become = False
```

This is a deliberate starter configuration: it defaults to the development inventory, keeps SSH host key checking enabled, and avoids elevating privileges for every task by default. When a playbook needs elevated privileges, declare `become: true` on the appropriate play/task or pass the corresponding CLI option at runtime.

### Meaning of Each Setting

| Section / Key | Meaning | Notes |
| --- | --- | --- |
| `[defaults] inventory` | Default inventory source if none is specified | Pass `-i` when explicitly selecting an environment |
| `[defaults] roles_path` | Directories Ansible searches for roles | Path must match project organization |
| `[defaults] collections_path` | Search path for collections | Collections typically live under `ansible_collections/<namespace>/<name>` inside |
| `[defaults] forks` | Maximum number of parallel worker processes | Increase moderately based on control node resources and target load |
| `[defaults] timeout` | Default connection timeout in seconds | Not the maximum timeout for the entire playbook |
| `[defaults] host_key_checking` | Verifies SSH host identity keys | Keep `True` to help mitigate host spoofing |
| `[privilege_escalation] become` | Default privilege escalation setting | Set `False` if not every task should elevate by default |

These settings are only **defaults** for the project. For instance, `forks = 10` does not mean exactly ten machines are always processed at once; host count, execution strategy, `serial`, and active tasks all influence actual concurrency.

Depending on your `ansible-core` version, supported keys and values may change. Run `ansible-config list` to look up valid keys in your exact environment. In current releases, the INI option for collection paths is `collections_path`; avoid copying legacy examples with outdated names without checking.

### Where Are Relative Paths Resolved From?

For **many** path-style options in `ansible.cfg`, Ansible resolves relative paths relative to the **directory containing the loaded config file**. Thus, if the file is at `/home/dev/web-automation/ansible.cfg`, `roles_path = ./roles` normally points to `/home/dev/web-automation/roles`.

This rule does not mean *every* path you pass on the CLI, in playbooks, or in inventories is resolved relative to `ansible.cfg`. Other path types follow their own rules. When uncertain, inspect effective values with `ansible-config dump` and test commands from the actual execution directory.

Some configurations support the `{{CWD}}` macro to reference the working directory, though overusing it can make the same command produce different results when called from elsewhere. Project configs should favor stable anchored paths.

### Generating a Reference Config File for Your Installed Ansible Version

Ansible can generate a reference template listing supported options:

```bash
ansible-config init --disabled
ansible-config list
```

`init --disabled` prints a template to standard output; when you genuinely need a new file, redirect output to a **nonexistent** path. In projects, start with a small config like the example above rather than carrying hundreds of unnecessary default settings.

## 5. Confirming Ansible Loads the Right Configuration

After saving `ansible.cfg`, change to the **project root directory** and run:

```bash
cd /home/dev/web-automation
ansible --version
ansible-config view
ansible-config dump --only-changed
ansible-inventory --graph
```

Purpose of each command:

1. `ansible --version`: prints version, executable path, and the *config file* Ansible is using. Usually the first check when Ansible appears not to read the project's `ansible.cfg`.
2. `ansible-config view`: prints the contents of the selected config file so you can compare it with what you edited.
3. `ansible-config dump --only-changed`: shows effective non-default settings along with their source, useful when environment variables override values.
4. `ansible-inventory --graph`: verifies Ansible can parse the inventory and expected host groups without running a playbook on target hosts.

To check playbook syntax and preview changes:

```bash
ansible-playbook playbooks/site.yml --syntax-check
ansible-playbook playbooks/site.yml --check --diff --limit webservers
```

These two commands assume `playbooks/site.yml` already exists. `--check` and `--diff` only give complete results for modules that support them; they do not replace real testing. When handling files with secrets, prevent `--diff` from leaking contents to terminals or CI logs; consider `no_log` on sensitive tasks.

### Most Important Evidence: Effective Configuration

Reading `ansible.cfg` directly tells you **configuration intent**. `ansible-config dump --only-changed` tells you **the values Ansible actually selected**. The two can differ due to environment variables, so visually inspecting the file alone is insufficient when troubleshooting.

Example in the same terminal:

```bash
export ANSIBLE_FORKS=3
ansible-config dump --only-changed
```

Here, `forks = 10` in the file can be overridden to `3` at the environment-variable layer. When finished testing, run `unset ANSIBLE_FORKS` to restore the terminal state.

## 6. Precedence Between Configuration Sources

There are two distinct questions:

- **Which file is selected?** Follows `ANSIBLE_CONFIG` → `./ansible.cfg` → `~/.ansible.cfg` → `/etc/ansible/ansible.cfg`.
- **Which value takes effect?** For multi-source settings, environment variables, CLI options, playbook keywords, and inventory/playbook variables also apply.

Under Ansible's general precedence rules, when multiple sources control the **exact same behavior**, order generally goes from lowest to highest:

```text
ansible.cfg
    ↓
ANSIBLE_* environment variables
    ↓
Corresponding CLI options
    ↓
Playbook keywords
    ↓
Variables (e.g., connection variables in inventory)
    ↓
Direct assignment (when supported by a plugin/API)
```

Not every setting has all these layers. Some options can be overridden on the CLI, while others exist only as configuration settings or variables; rules within a single layer can have their own details.

Examples:

- `inventory = ./inventories/dev/hosts.yml` in `ansible.cfg` can be overridden with `ansible-playbook -i inventories/prod/hosts.yml ...`.
- `remote_user = deploy` (if set in `[defaults]`) may not determine the final login user if the inventory sets `ansible_user` on the host.
- `become = False` in `[privilege_escalation]` can be overridden in a playbook via `become: true` at the appropriate play or task.

Therefore, when troubleshooting SSH or permission issues, do not inspect only `ansible.cfg`: also check connection variables in inventory, CLI flags, and playbook contents.

## 7. Sharing One Project Across Dev, Staging, and Production

A single `ansible.cfg` can serve multiple environments with **an explicitly chosen inventory at runtime**. Assuming the default points to dev, when deploying to production:

```bash
cd /home/dev/web-automation
ansible-inventory -i inventories/prod/hosts.yml --graph
ansible-playbook -i inventories/prod/hosts.yml playbooks/site.yml \
  --limit webservers --check --diff
```

After previewing and verifying, the real run must follow your team's deployment workflow, with the exact inventory and host scope specified. You can separate production runs into dedicated entry points to prevent operators from accidentally forgetting `-i`.

If a CI job must always use the right config file even if the runner starts in another directory, set `ANSIBLE_CONFIG` to an absolute path or `cd` into the project directory:

```bash
export ANSIBLE_CONFIG=/workspace/web-automation/ansible.cfg
ansible --version
ansible-config dump --only-changed
ansible-inventory -i /workspace/web-automation/inventories/prod/hosts.yml --graph
```

This example assumes the project is located at `/workspace/web-automation` on a Linux runner; the real path depends on your CI system. For paths passed directly on the CLI like `-i`, use absolute paths or control the job's working directory to avoid mismatches.

**Do not treat `ansible.cfg` as an absolute environment-isolation mechanism.** What matters is verifying the full combination: active config file, selected inventory, loaded environment variables, host limits, and playbook arguments.

### Pinning Ansible and Collection Dependencies

Setting `collections_path = ./collections` only defines a **search location** for collection content. It does not download dependencies or ensure teammates run the same versions. To reproduce environments:

- Declare required collections and accepted versions in `collections/requirements.yml`.
- Install dependencies in local or CI environments with `ansible-galaxy collection install -r collections/requirements.yml -p ./collections`.
- Align `ansible-core` / Python versions across dev machines and pipelines using appropriate environment management tools.

Collections installed via `-p ./collections` normally reside under `./collections/ansible_collections/`. To catch missing-module errors, run `ansible-galaxy collection list` and `ansible-doc <namespace.collection.module>`. Using Fully Qualified Collection Names (*FQCN*) in playbooks reduces ambiguity between collections.

## 8. Security-Sensitive Configuration Choices

`ansible.cfg` strongly influences how Ansible locates plugins, connects to remote machines, and displays logs. Only use config files from trusted sources and keep them under version control alongside automation code.

**Keep SSH host key checking enabled:** disabling `host_key_checking` may silence initial connection prompts, but weakens protection against host spoofing. Keep `host_key_checking = True`, manage `known_hosts`, and verify host fingerprints properly.

**Never commit secrets into config files pushed to Git:** SSH passwords, privilege-escalation passwords, API tokens, or Vault decryption keys must never appear in plaintext inside `ansible.cfg` or public `group_vars`. Use Ansible Vault to encrypt stored data and an organization-approved secret delivery mechanism. Vault protects data **at rest**, so still prevent secrets from leaking through output, callbacks, or runtime logs.

**Do not disable change visibility just for shorter output:** `--check` and `--diff` help forecast impact but have limits. For sensitive changes, carefully inspect tasks with `no_log`, modules lacking check-mode support, or behavior dependent on runtime data.

**Watch project directory permissions:** even without passwords, a tampered `ansible.cfg` can redirect Ansible to untrusted plugins or paths. Never run projects from public world-writable directories.

**Avoid enabling global privilege escalation unnecessarily:** `become = True` may suit dedicated sysadmin projects, but makes every playbook in default scope potentially run with elevated privileges. Specifying `become: true` only where needed is easier to control and audit.

## 9. Common Errors and How to Investigate

| Symptom | Likely Cause | Verification / Fix |
| --- | --- | --- |
| Edited `ansible.cfg` but behavior didn't change | Ansible is loading a different file | Run `ansible --version` and `ansible-config view`; check CWD and `ANSIBLE_CONFIG` |
| Command works in terminal, CI uses wrong inventory | Runner has a different working directory or environment variable | Specify `ANSIBLE_CONFIG`, `-i`, and print `ansible --version` and inventory graph in preflight |
| `roles_path` or `collections_path` finds nothing | Wrong folder layout or config path; dependencies not installed | Check `ansible-config dump --only-changed`, role/collection lists, and install path |
| Project sits in a mount with broad permissions | Ansible ignores `./ansible.cfg` because directory is world-writable | Fix permissions or mount options, or move the project to a trusted location |
| Raised `forks`, but execution still runs few hosts concurrently | `ANSIBLE_FORKS`, CLI flag, or playbook restriction active | Check effective value, `--forks` flag, and `serial` |
| SSH fails even though `remote_user` is right | Inventory sets a different `ansible_user`, or host/key info is wrong | Cross-check host vars, allowed user accounts, and connection logs |
| `--check` shows no changes, real run makes changes | Module has limited check-mode support or depends on state created by prior task | Test on staging, inspect actual results and per-task conditions |
| One host in a group misses new settings | Host vars/group vars differ from assumptions | Check inventory, variable sources, `when` conditions, and `--limit` |

When investigating, follow this sequence: **loaded config file → effective values → inventory and host vars → playbook/role → execution results**. This prevents editing the wrong configuration layer when the effective value originates from another layer.

## 10. Short Hands-On Exercise

Assuming two host groups—development and production—practice against test machines you manage.

1. Create a `web-automation` directory and add `ansible.cfg` with `inventory = ./inventories/dev/hosts.yml`, `forks = 5`, and `host_key_checking = True`.
2. Create a development inventory containing a `webservers` group, then run `ansible-inventory --graph` to inspect the layout.
3. Run `ansible --version` and `ansible-config dump --only-changed`; record the selected config file and `forks` value.
4. Temporarily export `ANSIBLE_FORKS=2` and re-run `ansible-config dump --only-changed`. Explain why the file's value didn't change while the effective value did. Unset the variable afterward.
5. Move to a different directory, run `ansible --version`, and check whether the project file is still selected. Then point `ANSIBLE_CONFIG` to the project file and check again.
6. Create a mock production inventory and use `-i` to inspect the right host group without executing a playbook against real machines.

**Self-check questions**

- A machine has `~/.ansible.cfg` and the project has `./ansible.cfg`. When standing at the project root, which file takes precedence? → `./ansible.cfg`, provided no valid `ANSIBLE_CONFIG` overrides it and the directory is sufficiently secure.
- Set `ANSIBLE_CONFIG` to another file, then run a playbook from the project directory. Which file does Ansible read? → The file specified by `ANSIBLE_CONFIG`.
- Add `forks = 20` to `ansible.cfg`, then export `ANSIBLE_FORKS=4`. Which value usually takes effect? → `4`, because the environment variable overrides the setting in the file.
- Why check `ansible --version` before a production run? → To verify the right config file is loaded, reducing the risk of running with defaults or another environment's configuration.
- Does `ansible.cfg` automatically encrypt passwords in inventories? → No. Use Vault or an appropriate secret management mechanism.

When configuring Ansible at project scope, what matters most is **keeping defaults stored with the project, making environment selection deliberate, and keeping effective configuration state verifiable**. This is the foundation for teams to share inventories, playbooks, roles, collections, Vault, and change-verification workflows while deploying consistently across many machines.

## Official References

- [Ansible — Configuring Ansible](https://docs.ansible.com/projects/ansible/latest/intro_configuration.html)
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — ansible-config command](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html)
