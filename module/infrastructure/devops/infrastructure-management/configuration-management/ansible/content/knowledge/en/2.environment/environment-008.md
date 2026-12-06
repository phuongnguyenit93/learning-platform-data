# Distinguishing Configuration, CLI Options, and Variable Precedence in Ansible

## 1. Why Can One Setting Have Multiple Values?

In an Ansible environment, an operator can declare a value in `ansible.cfg`, set an environment variable on the **control node** (the machine running Ansible), pass an option when invoking `ansible-playbook`, write a keyword in a playbook, or supply a variable from an inventory. If multiple sources point to **the same behavior** with different values, Ansible needs rules to decide which value takes effect.

For example, suppose you set `remote_user = automation` in `ansible.cfg`, run the playbook with `-u deploy`, yet Ansible still connects using the `ansible_user` set in the inventory. That can be the expected result of **precedence**, not necessarily Ansible ignoring the command line.

Distinguishing configuration layers is especially useful when learning to manage multiple hosts with inventories, playbooks, roles, collections, and Jinja2. It helps answer:

- **Where does Ansible get a value?** Config file, controller environment, CLI, keyword, or variable?
- **Which value wins in a conflict?** You must examine source, scope, and setting type.
- **How do you verify?** Use config inspection tools, inventory tools, and observe the actual execution context.

Important condition: compare precedence only when values **govern the exact same setting**. `forks` (parallel worker processes), `ansible_user` (connection user), and `nginx_port` (an application variable) are three distinct settings; you cannot stack them together and take the largest or highest-precedence one.

## 2. The Big Picture: Five Precedence Groups

At a high level, Ansible distinguishes the following source groups, from **lowest to highest**:

| Level | Source Group | Examples | Meaning |
|---|---|---|---|
| 1 | **Configuration settings** | `ansible.cfg`, `ANSIBLE_FORKS` | Default settings for how Ansible operates |
| 2 | **Command-line options** | `-u`, `-f`, `-b` | Options controlling the invocation session |
| 3 | **Playbook keywords** | `remote_user`, `become`, `connection` | Execution directives declared at play/block/task level |
| 4 | **Variables** | `ansible_user`, `ansible_become`, inventory/play/role variables | Data that can control both connection behavior and task content |
| 5 | **Direct assignment** | Arguments passed directly to a plugin, when supported by the plugin | Settings applied directly at a specific invocation |

~~~mermaid
flowchart BT
    A["1. Configuration settings\nansible.cfg, ANSIBLE_*"] --> B["2. Command-line options\n-u, -f, -b"]
    B --> C["3. Playbook keywords\nremote_user, become"]
    C --> D["4. Variables\nansible_user, ansible_become, ..."]
    D --> E["5. Direct assignment\ndirect parameters to a plugin"]
~~~

The diagram illustrates **general precedence across setting categories**. It does not mean every setting exists in all five groups. For example, `forks` is typically controlled via config or CLI options, whereas `nginx_port` is typically just a playbook/inventory variable. Direct assignment mainly matters when a plugin lets you pass values directly at invocation, not as a universal override mechanism for every task.

In particular, **`-e` / `--extra-vars` is a commonly misunderstood exception**: although typed on the command line, it **creates variables with very high precedence inside the variables group**, rather than behaving like regular CLI flags such as `-u`.

## 3. Order Within the Configuration Group Itself

### 3.1. Which `ansible.cfg` Does Ansible Find?

Following standard search order, Ansible uses the **first matching file**:

1. Path in the `ANSIBLE_CONFIG` environment variable, if set.
2. `ansible.cfg` in the current working directory, if permitted.
3. `~/.ansible.cfg` in the user's home directory.
4. `/etc/ansible/ansible.cfg` system-wide on common Unix systems.

Ansible does not merge all of these files into one big configuration; the selected file defines the file-based config layer in use. For security reasons, Ansible may ignore an `ansible.cfg` in a world-writable working directory.

Example `ansible.cfg` in a project directory:

~~~ini
[defaults]
inventory = ./inventory.yml
forks = 5
remote_user = automation
timeout = 20
~~~

`inventory` is the default inventory path; `forks` controls concurrency; `remote_user` is the default login user; `timeout` is a connection timeout setting. These values are starting points and can be overridden by other sources according to each setting's rules.

### 3.2. `ANSIBLE_*` Environment Variables Can Override File Contents

If a setting has a corresponding environment variable, the environment value on the control node generally takes higher precedence than that same setting in `ansible.cfg`.

Example:

~~~bash
# Example for Bash shell on the control node
export ANSIBLE_FORKS=10
ansible-config dump --only-changed
~~~

In this example, `forks = 5` in `ansible.cfg` is replaced by `ANSIBLE_FORKS=10` for the session. If you also run with `-f 20`, the CLI flag sets forks to 20:

~~~bash
ansible-playbook -i inventory.yml site.yml -f 20
~~~

| Active `forks` Sources | Effective Value |
|---|---:|
| Only `ansible.cfg`: `forks = 5` | 5 |
| Add `ANSIBLE_FORKS=10` | 10 |
| Also add CLI flag `-f 20` | 20 |

Keep two easily confused environment variables separate:

- `ANSIBLE_CONFIG` **selects the config file path**, not `forks` or SSH accounts directly.
- `ANSIBLE_FORKS` **sets a specific config value**, not which config file is loaded.

In PowerShell, setting environment variables differs from Bash:

~~~powershell
$env:ANSIBLE_FORKS = '10'
~~~

The PowerShell command above only illustrates environment-variable syntax; Ansible is normally run on Linux, WSL, or another supported control node environment.

## 4. CLI Options: Distinguishing Session Control from Variable Injection

Many CLI options override the corresponding config values for the current run:

| Option | Primary Effect | Key Notes |
|---|---|---|
| `-i inventory.yml` | Specifies inventory source | Selects host/group data for the run |
| `-u deploy` | Specifies connection user | Can be overridden by `remote_user` and higher-precedence connection variables |
| `-f 20` | Sets concurrency (`forks`) | Overrides values from config file and corresponding environment variable |
| `-b` / `--become` | Enables privilege escalation request | Related keywords and variables can further control privilege escalation |
| `--limit web01` | Narrows target host set | Filters hosts; does not rewrite inventory |
| `--check`, `--diff` | Requests change prediction and diff output | Not treated as "variables outranking play variables" |
| `-e @override.yml` | Loads extra variables | Enters the variables group with very high precedence |

Do not equate "option written last on the command line" with "always beats every source." For many repeated single-value options in one invocation, the later value may win; however, a keyword or variable governing the same behavior can still override it. Options like `-i` and `-e` can accumulate multiple sources, so they also do not follow a simple "last item only" rule for all inputs.

Example:

~~~bash
ansible-playbook \
  -i inventory.yml \
  site.yml \
  -u cli_user \
  --limit web01 \
  --check \
  --diff
~~~

This command selects the inventory, limits execution to `web01`, and requests check/diff output; `-u cli_user` is just one source for the connection user. If the inventory defines `ansible_user`, the final login user may differ from `cli_user`.

## 5. Playbook Keywords Sit Above Regular CLI Flags and Below Variables

A playbook can declare keywords controlling how Ansible operates:

~~~yaml
- name: Configure web servers
  hosts: web
  remote_user: play_user
  become: true
  connection: ssh
  tasks:
    - name: Show host being configured
      ansible.builtin.debug:
        msg: "Host: {{ inventory_hostname }}"
~~~

In a standard SSH connection, the `remote_user: play_user` keyword has higher precedence than `-u cli_user`. However, if a host defines the connection variable `ansible_user: inventory_user`, that variable can beat both prior sources.

Keywords have **scope**: play-level values can be inherited by blocks/tasks; if the same keyword is set again closer to a task, that local value can replace the inherited one. For instance, a task inside a `become: true` play with `become: false` will not request privilege escalation for that task alone, unless a higher-precedence variable overrides `become`.

Do not mechanically assume "variables always override every keyword" when they **do not control the same behavior**: the `nginx_port` variable does not conflict with the `remote_user` keyword.

## 6. Variables Have Their Own Precedence Hierarchy

Variables are dynamic data used in Jinja2 expressions, modules, templates, and connection parameters mapped through special Ansible variables. Common variable sources include:

- **Role defaults**, such as `roles/nginx/defaults/main.yml`: suited for customizable values; low precedence.
- **Inventory group vars and host vars**: data scoped to a specific group or host.
- **Play vars, task/block vars**, role parameters, and runtime variable sources.
- **Registered vars, facts created by `set_fact`**, variables from includes, and other sources: evaluated with detailed internal ordering.
- **Extra vars**, passed via `-e` / `--extra-vars`: highest precedence in the variable system.

The complete precedence list across all variable sources is quite long, especially with roles, includes, fact caching, and variable plugins. To avoid confusion, remember that **source precedence** and **variable scope/availability** are two separate aspects. For example, `task vars` apply only within that task's context; `host_vars` attach to a host; `register` data depends on the task having executed.

### Example: Same Variable Name, Multiple Sources

The `nginx` role has a default:

~~~yaml
# roles/nginx/defaults/main.yml
nginx_port: 80
~~~

Inventory has a group value:

~~~yaml
# group_vars/web.yml
nginx_port: 8080
~~~

Host-specific override:

~~~yaml
# host_vars/web01.yml
nginx_port: 9090
~~~

In the playbook:

~~~yaml
# site.yml
- name: Configure web servers
  hosts: web
  vars:
    nginx_port: 8000
  roles:
    - nginx
  tasks:
    - name: Show selected port
      ansible.builtin.debug:
        msg: "Nginx port = {{ nginx_port }}"
~~~

Assuming the `nginx` role and variable files are loaded properly in standard layout, play `vars` beats the `role defaults` and `host_vars` examples above. For `web01`, the debug task prints **8000**, not 80, 8080, or 9090.

If you need a special value for a single run, create:

~~~yaml
# override.yml
nginx_port: 7070
~~~

and run:

~~~bash
ansible-playbook -i inventory.yml site.yml -e @override.yml
~~~

Now `nginx_port` is **7070** because extra vars beats play `vars` in this case.

| Source Considered | `nginx_port` Value | Result If No Higher Source Exists |
|---|---:|---|
| Role defaults | 80 | 80 |
| `web` group vars | 8080 | 8080 |
| `web01` host vars | 9090 | 9090 |
| Play vars | 8000 | 8000 |
| Extra vars (`-e @override.yml`) | 7070 | **7070** |

This is a controlled illustrative chain and does not cover every variable source in Ansible. In real systems, also account for task vars, role vars, role parameters, `set_fact`, `include_vars`, and related sources.

### Note on Data Types with `-e`

When passing `-e "nginx_port=8080"`, `key=value` inputs are normally parsed by Ansible as **strings**. When you need explicit numbers, booleans, lists, or nested structures, pass a YAML/JSON file or a properly shell-escaped JSON string.

Example:

~~~yaml
# override.yml
nginx_port: 8080
nginx_enabled: true
nginx_allowed_cidrs:
  - 192.0.2.0/24
  - 198.51.100.0/24
~~~

Using `-e` also does not make it safe to type secrets directly on the command line: arguments can show up in shell history or process listings. For sensitive data, use Ansible Vault and proper secret management workflows.

## 7. Most Common Confusion: Why Doesn't `-u` Change the SSH User?

Consider four sources all governing the connection user:

**1. `ansible.cfg`:**

~~~ini
[defaults]
remote_user = config_user
~~~

**2. Inventory:**

~~~yaml
# inventory.yml
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.10
          ansible_user: inventory_user
~~~

**3. Playbook:**

~~~yaml
# site.yml
- name: Test connection
  hosts: web
  remote_user: play_user
  gather_facts: false
  tasks:
    - name: Verify connection session
      ansible.builtin.ping:
~~~

**4. Command:**

~~~bash
ansible-playbook -i inventory.yml site.yml -u cli_user
~~~

Over standard SSH, Ansible selects **`inventory_user`** for `web01`, because `ansible_user` is a connection variable with higher precedence than the `remote_user` keyword, the `-u` flag, and the initial config setting.

Now add extra vars:

~~~bash
ansible-playbook -i inventory.yml site.yml \
  -u cli_user \
  -e ansible_user=extra_user
~~~

Now Ansible selects **`extra_user`** from extra vars. Account names and IP addresses are illustrative; real connections require valid accounts, keys, or credentials on the target host.

| Connection User Source | Value | Illustrative Order |
|---|---|---|
| Default config | `config_user` | Lowest |
| `-u` option | `cli_user` | Higher than config |
| `remote_user` keyword in play | `play_user` | Higher than `-u` |
| `ansible_user` variable in inventory | `inventory_user` | Higher than keyword |
| Extra vars `-e ansible_user=...` | `extra_user` | Highest among variables |

Similar variables like `ansible_connection`, `ansible_port`, or `ansible_become` can likewise alter execution behavior. Evaluate each against its corresponding setting rather than generalizing SSH user precedence blindly to unrelated parameters.

## 8. Layer-by-Layer Verification When Behavior Defies Expectations

### Step 1: Determine Which Config Ansible Actually Loads

~~~bash
ansible --version
ansible-config view
ansible-config dump --only-changed
~~~

`ansible --version` shows version info and the recognized config path. `ansible-config view` shows the file in use; `ansible-config dump --only-changed` shows settings differing from defaults along with sources when available. These commands **do not resolve variable values coming from hosts, plays, or tasks**.

If you suspect `ANSIBLE_CONFIG` points elsewhere, inspect environment variables on the control node first. If you suspect `forks`, compare `ansible.cfg`, `ANSIBLE_FORKS`, and `-f`.

### Step 2: Inspect the Loaded Inventory

~~~bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
~~~

`--graph` checks group membership; `--host` shows parsed inventory data for the selected host. This output **is not a snapshot of the final variable context for every playbook task**: play vars, task vars, or runtime variables can still change values during execution.

### Step 3: Confirm the Right Hosts and Plays

~~~bash
ansible-playbook -i inventory.yml site.yml --list-hosts
ansible-playbook -i inventory.yml site.yml --list-tasks
~~~

Both commands show which hosts a play targets and which tasks Ansible can statically list. If `--limit` is used, factor in that filter; it restricts target hosts without changing inventory variable precedence.

### Step 4: Observe Values Inside the Exact Task

When inspecting a non-sensitive application variable, place a debug task where the variable is used:

~~~yaml
- name: Check port value in play context
  ansible.builtin.debug:
    msg: "nginx_port={{ nginx_port }}"
~~~

For connection or privilege-escalation values, inspect the relevant variable sources and run logs (such as `-vvv` in a test environment). Limit exposure of secrets; careless use of `debug` and verbose logs can leak sensitive values.

### Step 5: Preview Changes Before Broad Rollout

~~~bash
ansible-playbook -i inventory.yml site.yml \
  --limit web01 \
  --check \
  --diff
~~~

`--check` and `--diff` help assess impact depending on module and plugin support; they do not guarantee exact prediction for arbitrary commands or operations with side effects. Test on a single host or staging environment before rolling out to an entire group.

## 9. Common Misconceptions and Corrections

| Misconception | Accurate Understanding |
|---|---|
| "Passing `-u` always wins." | The `ansible_user` variable or `remote_user` keyword can determine the login user. |
| "Everything passed on the CLI has equal precedence." | `-e` creates extra vars with different precedence from `-u` or `-f`; `--limit` is a host filter. |
| "All `ansible.cfg` files add together." | Ansible picks one config file by search order; env vars and CLI options can override corresponding settings. |
| "Group vars always beat host vars." | With matching sources and scope, host vars normally override group vars; higher-precedence sources also exist. |
| "Role defaults win because the role runs later." | Role defaults have low precedence by design so callers can easily override them. |
| "`-e` variables apply only to the first task." | Extra vars apply across the run in their variable scope, not just to one task. |
| "`environment:` in a playbook is equivalent to `ANSIBLE_FORKS`." | `environment:` sets environment variables for the task process on the target host; `ANSIBLE_FORKS` configures Ansible on the control node. |
| "`ansible-inventory --host` definitively shows all final values." | It inspects the inventory layer, not variable evaluation in play/task context. |
| "`--syntax-check` validates SSH permissions and variable precedence." | Syntax checking does not validate connectivity or runtime behavior. |
| "If two variables share a name, just look at whichever file is read last." | Precedence depends on source type and scope, not merely file-reading order. |

## 10. Practical Guidelines When Designing an Ansible Environment

When a project has multiple inventories for `dev`, `staging`, and `production`, clearly assign where each kind of value belongs:

- Put shared operational settings like `forks`, timeouts, and sensible defaults in the control node or CI configuration.
- Put host details and environment differences in inventories with `group_vars` / `host_vars`; avoid defining the same value in too many places.
- Use playbook keywords for clear execution intent such as `become`, `connection`, and play/task-level options.
- Put customizable role values in `defaults/main.yml`; use higher-precedence variable sources only with clear justification.
- Use `-e` intentionally for runs or pipelines needing overrides; store structured variable files to preserve data types.
- Before concluding a value was ignored, identify the **exact setting name**, **all sources currently defining it**, and **the scope where it is evaluated**.

From there, resolve Ansible conflicts along this chain: **identify the setting → list active sources → compare precedence groups → compare ordering within variables if needed → verify the value in runtime context**. Following this chain ensures consistent multi-host operations and avoids changing CLI flags only to get unexpected runtime behavior.
