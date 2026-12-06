# Selecting `gather_subset` and Filtering Information to Gather in Ansible

When running a playbook to manage multiple hosts, Ansible usually gathers **facts** before executing tasks. Facts reveal each machine's operating system, CPU architecture, network details, disks, Python environment, or virtualization state. They help the playbook decide which package manager to use, which template to pick, and which configuration to apply.

However, not every playbook needs all facts. A task that only distinguishes Debian from Red Hat does not need to scan all network interfaces and storage devices. In large infrastructures, gathering excessive data can increase runtime, clutter logs, and expose unnecessary metadata.

Ansible provides two tools with different purposes: **`gather_subset` selects which information groups to gather** and **`filter` filters the fact keys returned by the `ansible.builtin.setup` module**. This lesson guides you on using both tools within their proper scopes to operate infrastructure consistently using playbooks, inventories, and Jinja2 variables.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish automatic fact gathering from calling `ansible.builtin.setup` on demand.
- Choose an appropriate `gather_subset` and understand the effects of `all`, `min`, `!all`, and `!min`.
- Use `filter` to select top-level keys in returned facts, including wildcard patterns.
- Distinguish **reducing the amount of data gathered** from **reducing the amount of data displayed**.
- Access facts properly via `ansible_facts`, check for missing fields, and handle differences across operating systems.
- Practice on localhost, validate configurations, and avoid logging sensitive facts.

## 1. What Are Facts and When Are They Gathered?

**Facts** are data discovered by Ansible from a managed host, for example:

| Information Group | Common Facts | Use Case |
| --- | --- | --- |
| Operating system | `ansible_facts['distribution']`, `ansible_facts['os_family']` | Select packages and templates suited for Debian/Red Hat. |
| Platform version | `ansible_facts['distribution_major_version']` | Apply version-specific compatibility rules. |
| Package manager | `ansible_facts['pkg_mgr']` | Help choose how software is managed. |
| Network | `ansible_facts['default_ipv4']`, `ansible_facts['interfaces']` | Identify addresses or interfaces for configuration. |
| Hardware resources | `ansible_facts['memtotal_mb']`, `ansible_facts['devices']` | Compute capacities or verify resources. |
| Virtualization | `ansible_facts['virtualization_type']` | Distinguish execution environments. |
| Python | `ansible_facts['python']` | Inspect Python on the target machine. |

Fact names and values may vary by operating system, connection account permissions, Ansible version, and helper programs installed on the target machine. Do not assume every host has every key in the table.

### Automatic Gathering at Play Start

For most playbooks targeting POSIX machines, Ansible automatically invokes the fact-gathering mechanism at the start of each play when `gather_facts` is enabled. The `ansible.builtin.gather_facts` mechanism typically uses the `ansible.builtin.setup` module as its default source.

```yaml
---
- name: Check operating system
  hosts: web
  gather_facts: true
  tasks:
    - name: Print OS family
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
```

When the play starts, Ansible needs to connect and run the fact-gathering step **before** executing the `debug` task. Thus, even a play that only displays a message may still need to reach target hosts if `gather_facts` is enabled.

If facts are not needed, disable automatic gathering:

```yaml
- name: Only display inventory host name
  hosts: web
  gather_facts: false
  tasks:
    - name: Print host name
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
```

`inventory_hostname` is a special variable derived from the host name in the inventory and does not depend on the fact-gathering step. By contrast, `ansible_facts['os_family']` may not exist if you disable gathering and no facts have been loaded from another source.

### Calling `setup` on Demand

Instead of gathering facts at the start of the play, you can specify the exact timing and scope using a task:

```yaml
- name: Retrieve system info when needed
  hosts: web
  gather_facts: false
  tasks:
    - name: Gather selected facts
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution
          - os_family

    - name: Print OS classification
      ansible.builtin.debug:
        msg: "{{ ansible_facts.get('os_family', 'no-data') }}"
```

The `setup` task returns facts and normally updates the `ansible_facts` variable for the host. The example requests only the OS distribution and OS family groups rather than all gatherable information.

## 2. `gather_subset`: Choosing Which Fact Groups to Collect

`gather_subset` is a **list of fact group names** that the gathering mechanism is asked to collect. On POSIX hosts with `ansible.builtin.setup`, the default value is `['all']`, meaning all fact groups supported by the module under its default configuration are gathered.

Commonly used subsets:

| Subset Name | Main Information | Suitable Scenario |
| --- | --- | --- |
| `min` | The module's minimal baseline set of facts. | Only basic platform metadata is needed. |
| `distribution`, `os_family` | OS distribution and OS family details. | Choosing OS-appropriate tasks, templates, or packages. |
| `pkg_mgr` | Detected package manager. | Software installation logic. |
| `network`, `interfaces`, `default_ipv4` | Network details and interfaces. | Configuring services by IP/interface. |
| `hardware`, `devices`, `mounts` | Hardware, devices, and mounted partitions. | Checking resources or configuring disks. |
| `virtual`, `virtualization_type` | Virtualization information. | Distinguishing VMs or virtualized environments. |
| `python`, `python_version` | Python detected on the host. | Verifying the module execution environment. |
| `service_mgr` | Service management system, if detected. | Assisting with service operations. |
| `env` | A subset of process environment variables on the host. | Only when genuinely needed for environment diagnostics. |
| `local` | Custom facts in `facts.d` as configured. | Reading organization-provided metadata. |

The full list includes many other subsets and may change across Ansible versions; check `ansible-doc ansible.builtin.setup` when needed. A subset like `network` or `hardware` **does not correspond to a single key**: it can generate multiple fact keys and incur varying collection overhead across systems.

### 2.1. Syntax of `all`, `!all`, and `!min`

This is the most easily misunderstood part:

| `gather_subset` | Meaning for `setup` |
| --- | --- |
| Omitted or `['all']` | Gathers the full default set of fact groups supported by the module. |
| `['!all']` | Skips most extended groups, **still gathers the minimal subset** `min`. |
| `['!all', '!min']` | Excludes both `all` and `min`, requesting no facts from the default sets. |
| `['!all', '!min', 'distribution', 'os_family']` | Requests only the explicitly listed subsets. |
| `['network', 'virtual']` | Selects those extended groups **along with** the minimal subset per module rules. |
| `['all', '!hardware', '!network']` | Collects the broad set while excluding negated groups per module subset rules. |

When you truly want to restrict gathering to a small set of groups, use both `'!all'` and `'!min'` and then **add** the required subsets. Using only `'!all'` still collects the minimal set and may include more data than intended.

In YAML, items starting with `!` **must be quoted** so the YAML parser does not interpret them as tag notation.

```yaml
gather_subset:
  - '!all'
  - '!min'
  - distribution
  - os_family
```

Note that `'!all'` in the example is a **subset name string**, not a Jinja2 negation operator and unrelated to inventory host patterns.

### 2.2. Selecting Subsets at the Play Level

`gather_subset` is a valid keyword at the **play level** to pass options to the automatic fact-gathering plugin:

```yaml
---
- name: Gather OS facts at play start
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - '!min'
    - distribution
    - os_family
    - pkg_mgr
  tasks:
    - name: Print OS name and package manager
      ansible.builtin.debug:
        msg:
          - "OS family: {{ ansible_facts.get('os_family', 'unknown') }}"
          - "Package manager: {{ ansible_facts.get('pkg_mgr', 'unknown') }}"
```

This configuration works well when **every task in the play** needs the same initial set of facts. If `gather_facts: false`, Ansible does not perform automatic fact gathering simply because `gather_subset` is set; in that case, call `setup` explicitly in a task if you want to gather facts.

When multiple fact-gathering modules are configured or target hosts belong to specialized platforms, supported subset names may differ from `ansible.builtin.setup`. For Windows or network devices, consult the actual module/collection documentation; do not copy Linux/POSIX subset lists verbatim to other platforms.

### 2.3. Selecting Subsets in a `setup` Task

```yaml
- name: Gather network facts and default IPv4 address
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
      - default_ipv4
```

This pattern can be used in a play with automatic `gather_facts` disabled to query network info only when genuinely needed. Network-related facts depend on the OS, system commands (such as `ip` on some Linux distributions), and permissions. Verify the key exists before reading the IPv4 address from the result.

## 3. `filter`: Filtering Returned Fact Keys

In the `ansible.builtin.setup` module, `filter` accepts a string or list of shell-style wildcard patterns (*fnmatch*). It **filters the top-level subkeys** directly under `ansible_facts` in the returned result.

Example:

```yaml
- name: Return only OS distribution facts
  ansible.builtin.setup:
    filter:
      - 'ansible_distribution'
      - 'ansible_distribution_*'
      - 'ansible_os_family'
```

In raw `setup` output, you may see keys like `ansible_distribution`, `ansible_distribution_version`, `ansible_distribution_major_version`, and `ansible_os_family`, depending on the target machine.

**Key point:** `filter` only determines which keys **are returned**; it does not tell the module to skip gathering other fact groups. Calling `setup` with default `all` and setting only `filter: 'ansible_distribution*'` may still cause the module to perform many system inspection steps before filtering the output.

### 3.1. Some Common `filter` Patterns

| Filter Pattern | Meaning |
| --- | --- |
| `'ansible_distribution'` | Only the key named exactly `ansible_distribution`. |
| `'ansible_distribution*'` | Keys starting with `ansible_distribution`. |
| `'ansible_*_mb'` | Size-related keys ending in `_mb`, if present. |
| `'ansible_default_ipv4'` | The entire dictionary value of the default IPv4 key, if present. |
| `'ansible_env'` | The entire environment dictionary of the fact-gathering process, if present. |

The pattern `'ansible_default_ipv4.address'` does **not** reach into the nested `address` property inside `ansible_default_ipv4`. `filter` only matches top-level key names; to extract a nested value, access it with Jinja2 after receiving the fact:

```yaml
- name: Get default IPv4 address if available
  ansible.builtin.debug:
    msg: "{{ ansible_facts.get('default_ipv4', {}).get('address', 'no-ipv4') }}"
```

The result depends on whether the relevant subset was gathered and whether the system has an appropriate route/interface. Using `get` with a fallback avoids errors caused by an absent field.

### 3.2. Combining `gather_subset` and `filter`

When the goal is both reducing inspection work and trimming returned data, combine both parameters:

```yaml
- name: Gather right group and return only OS info
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
      - os_family
    filter:
      - 'ansible_distribution*'
      - 'ansible_os_family'
```

The subsets instruct the module to focus on OS info; the filter ensures the result contains only the keys you want to inspect. Some auxiliary facts may still be collected internally to compute the requested facts.

| Tool | What Does It Control? | Helps Reduce Gathering Work? | Filters Deeply Inside Dictionaries? |
| --- | --- | --- | --- |
| `gather_subset` | Information groups the module attempts to gather. | **Can**, when excluding expensive groups. | No, selects by fact group. |
| `setup` `filter` | Top-level key names in returned facts. | **Not** a mechanism to reduce inspection work. | No. |
| Jinja2 expressions | Values read or displayed in tasks/templates. | Does not alter prior gathering. | Yes, once data is present. |
| `gather_facts: false` | Skips automatic fact gathering at play start. | Yes, because the automatic step is skipped. | Not applicable. |

One additional distinction: `filter` is a parameter of the **`setup` module**, not a standalone `filter:` keyword at the play level. To filter output at gathering time, use an `ansible.builtin.setup` task or read only the needed fields in subsequent tasks.

## 4. Accessing Facts After Gathering

Raw output from the `setup` module contains an `ansible_facts` dictionary whose keys normally carry the `ansible_` prefix, such as `ansible_distribution`. However, once Ansible populates the host's `ansible_facts` variable for use in a playbook, the recommended way to reference them is by the name **without** the prefix:

```yaml
tasks:
  - name: Print gathered operating system
    ansible.builtin.debug:
      msg: "{{ ansible_facts['distribution'] }}"
```

Some facts may also be exposed by Ansible as top-level variables like `ansible_distribution`, but that mechanism depends on the `INJECT_FACTS_AS_VARS` setting. Using `ansible_facts['distribution']` consistently makes the data source clear.

If you call `setup` and want to inspect **the exact keys returned by that call**, register the result into a variable:

```yaml
- name: Gather and register result
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
    filter:
      - 'ansible_distribution*'
  register: os_setup_result

- name: List key names in the setup result just executed
  ansible.builtin.debug:
    msg: "{{ os_setup_result.ansible_facts.keys() | list }}"
```

**Note on pre-existing fact state:** re-gathering with a narrower subset or using `filter` **does not automatically delete** facts already present from an earlier gathering step, a fact cache, or another data source. If you want to compare the exact amount of data returned by two invocations, inspect each call's `register` variable rather than inferring from the full `ansible_facts` currently on the host.

### Facts Differ from Inventory Variables

`inventory_hostname`, `groups`, and `group_names` are special variables tied to inventory/Ansible; they can exist without `setup`. By contrast, `ansible_facts['distribution']` usually needs to be gathered or loaded from cache.

Do not confuse `ansible_host` (the connection address from inventory) with `ansible_facts['default_ipv4']['address']` (the default address discovered on the target host). These two values can differ when a machine has multiple NICs, NAT, or is accessed through a bastion.

## 5. Testing via Ad Hoc Commands

You can use the `ansible` command to call `setup` directly without creating a playbook. The examples below run **only on localhost** on a POSIX machine without SSHing to other hosts:

```bash
# Gather facts by default.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup

# Gather only the minimal subset.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all'

# Exclude min, gather only OS distribution info.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all,!min,distribution,os_family'

# Select both subset and filter returned keys.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all,!min,distribution,os_family filter=ansible_distribution*'
```

In the `-a` argument, subsets are comma-separated; single quotes on the outside keep Bash/Zsh from expanding `!` and `*`. This is POSIX-style shell syntax; PowerShell has its own quoting rules.

Compare the outputs to see that the default command normally returns extensive information, whereas limiting the subset and filter displays only the selected keys. **Do not assume runtime will strictly decrease by a fixed ratio**: cost depends on the OS, installed tools, connection, fact plugins, and cached data.

## 6. Repeatable Practice Exercise with a Playbook

This exercise uses `localhost` so learners can verify syntax and data access without setting up remote target machines. Ansible must be installed in a POSIX environment with compatible Python to run `ansible.builtin.setup`.

### Step 1 — Create a Playbook Gathering Only the OS Group

```bash
mkdir -p ~/ansible-facts-lab
cd ~/ansible-facts-lab

cat > limited-facts.yml <<'EOF'
---
- name: Practice gather_subset and filter
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Gather only OS subset
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution
          - os_family
        filter:
          - 'ansible_distribution*'
          - 'ansible_os_family'
      register: setup_result

    - name: Print keys from newly gathered result
      ansible.builtin.debug:
        msg: "{{ setup_result.ansible_facts.keys() | list | sort }}"

    - name: Display selected values
      ansible.builtin.debug:
        msg:
          - "Distribution: {{ ansible_facts.get('distribution', 'unknown') }}"
          - "OS family: {{ ansible_facts.get('os_family', 'unknown') }}"

    - name: Verify OS info is present
      ansible.builtin.assert:
        that:
          - ansible_facts.get('os_family') is not none
        fail_msg: "Failed to gather OS family on this host"
EOF
```

The play sets `gather_facts: false` so fact gathering happens only at the explicit `setup` task. The first task registers the raw result, the next lists the keys actually returned, and the remaining tasks read data via the host's `ansible_facts` variable.

### Step 2 — Check and Run

```bash
ansible-playbook -i 'localhost,' limited-facts.yml --syntax-check
ansible-playbook -i 'localhost,' limited-facts.yml
```

Expected result: the output key list includes names such as `ansible_distribution`, `ansible_distribution_version`, or `ansible_os_family`, depending on the system. The second message displays the distribution name and OS family. The `assert` task succeeds if `os_family` is detected.

Values like `Ubuntu`, `Debian`, `RedHat`, or `Darwin` are examples only; do not expect fixed output across all machines. If a field is missing, check the subset, fact-gathering capability, and module errors before using that value in deployment conditionals.

### Step 3 — Change Only `filter` and Observe

Keep `gather_subset` unchanged, and replace the `filter` list with:

```yaml
filter:
  - 'ansible_distribution'
```

Re-run the playbook: `setup_result.ansible_facts` will contain only keys matching the filter; `ansible_os_family` may no longer be in the returned result of this call. However, that **does not prove** the module avoided inspecting the OS family to determine the distribution. The `assert` task written against `ansible_facts['os_family']` may fail because the filter excluded that key from injected data, unless the host already had a value from another source.

Restore the original filter before proceeding so the verification task works consistently.

### Step 4 — Change the Subset, Keep the Filter

Try replacing the subset with:

```yaml
gather_subset:
  - '!all'
```

When using only `'!all'`, Ansible may still return facts belonging to `min` if they match the filter. Afterward, restore `'!all'`, `'!min'`, `distribution`, and `os_family` to compare. Whether a key appears or is absent depends on the gathering group and what the OS supports.

### Step 5 — Extend to the Network Group (Optional)

On a Linux machine with suitable network details, try requesting `network` and `default_ipv4`:

```yaml
- name: Read default IPv4 if available
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
      - default_ipv4
    filter:
      - 'ansible_default_ipv4'
```

This is a standalone task for exploration; if you add it to the practice playbook, place it in the `tasks` list at the same level as the other tasks. Do not assume the `default_ipv4` dictionary always contains `address`: the host may lack a default IPv4 route, lack OS utilities, or lack permissions to read network details.

## 7. Performance, Correctness, and Security When Optimizing Facts

### Limit Subsets to Actual Needs

Across many hosts, gathering full facts on each machine can take significant time. If you only need to pick a package manager and OS family, configuring the corresponding subset avoids unrelated gathering groups. To evaluate effectiveness, measure runtime in a realistic environment with a representative host count and network, then compare **the same playbook** before and after the change.

Do not use `filter` as a time-optimization measure in place of `gather_subset`: `filter` only selects returned keys. If the rest of the playbook still accesses `network` or `hardware` facts, narrowing subsets too tightly can cause tasks to fail. Before optimizing, audit all references to `ansible_facts` across conditionals, templates, and active roles.

### Cached Data May Differ from Freshly Gathered Data

By default, Ansible can keep facts in memory for the current run; many systems enable longer-lived fact caching to improve speed. A fact may come from cache or from an earlier gathering task. Meanwhile, `gather_subset` only controls the gathering operation currently being executed.

Do not treat changing from `all` to `distribution` as an operation that erases all other existing facts. When investigating issues, check fact cache settings and compare against the `register` output of the latest `setup` task. Cached data can be stale if host state changed since the previous collection.

### `filter` Is Not a Mechanism to Hide Sensitive Data

Subsets such as `env`, `network`, and `hardware` can contain environment variables, IPs, device info, system identifiers, or internal metadata. Some environments may inadvertently store tokens in environment variables. **Do not print full `ansible_facts` to CI logs or public tickets** without reviewing the data.

`filter` only reduces the output scope of a single `setup` invocation; it is not an access-control boundary and does not guarantee that data already in the fact cache, other task outputs, or old logs will be removed. Restrict unnecessary gathering, protect the fact cache, control log permissions, and consider `no_log: true` for tasks that could expose secrets. `no_log` protects task output via Ansible's logging mechanism, but does not replace secrets management policies such as Ansible Vault.

### Platform and Version Differences

`gather_subset` in `ansible.builtin.setup` is not a universal list across all fact modules. Network devices may use different subset names for operational facts; Windows specifically uses a module with different capabilities, and the `ansible.builtin.setup` documentation notes that `filter` is not supported in the same manner on Windows. When managing diverse device types, consult the actual module documentation and test each group separately.

If a fact module does not support a parameter you pass, automatic fact gathering may fail with an error. When multiple fact modules are configured, options passed via `gather_facts` must be supported by those respective modules.

## 8. Common Troubleshooting

| Symptom | Common Cause | How to Check / Handle |
| --- | --- | --- |
| Fact `os_family` does not exist | Facts not gathered yet, subset excludes it, or filter removed the key. | Check `gather_facts`, `gather_subset`, `filter`; test `setup` with `os_family`. |
| `'!all'` still returns many keys | The `min` subset is still being collected. | Try adding `'!min'` and specifying only the genuinely needed groups. |
| `filter` reduces printed data, yet runtime barely changes | Module still gathers the `all` group, then filters results. | Choose an appropriate `gather_subset` and re-measure. |
| Cannot filter `default_ipv4.address` | `filter` only checks top-level key names. | Filter `ansible_default_ipv4`, then safely read `ansible_facts['default_ipv4']['address']` via `get`. |
| YAML reports an error with `!all` | Unquoted `!` is interpreted as a YAML tag. | Write `'!all'` and `'!min'`. |
| Network facts missing despite choosing `network` | Missing default route, `ip` command, or helper tools; OS differences. | Check the system, tools, and actual keys; use `get`/fallback. |
| Facts still appear after narrowing subset | Pre-existing facts from cache, prior `setup`, or another source. | Inspect fact cache and `register` the result of the current call. |
| Play hangs or is slow at `Gathering Facts` | Broad subset, many hosts, slow network, or costly module/platform gathering. | Reduce subset, verify connectivity; consider `gather_timeout` and measure in a test environment. |
| `gather_facts: false` but reading `ansible_facts['distribution']` fails | No corresponding facts or cache present yet. | Call `ansible.builtin.setup` before using, or check `is defined`. |
| Facts exist, yet playbook reads wrong key name | Confused raw `ansible_distribution` with `ansible_facts['distribution']`. | Inspect `setup` output and how Ansible injects data into host vars. |
| Examples fail on Windows or network devices | Subset names and `filter` support differ from the POSIX module. | Read the platform's fact plugin documentation before applying. |

When investigating on a target machine, start with a read-only command `ansible -i ... HOST -m ansible.builtin.setup -a 'gather_subset=...'`, then limit the output and inspect the exact returned keys. Do not increase log verbosity indiscriminately in environments containing sensitive data.

## 9. Self-Check Questions

1. A play only needs to know the operating system, yet `setup` is gathering `all`. Should you prioritize `gather_subset` or `filter` to reduce gathering work?
2. What is the difference between `gather_subset: ['!all']` and `gather_subset: ['!all', '!min']`?
3. If you want to request only `distribution` and `os_family`, how should the subset list be written?
4. Why does `filter: ['ansible_distribution*']` not prove that Ansible avoided inspecting hardware info?
5. Can you use `filter: ['ansible_default_ipv4.address']` to return only the nested `address` key?
6. With `gather_facts: false`, how do `inventory_hostname` and `ansible_facts['os_family']` differ in availability?
7. Why might old facts still be referenced after changing the subset?
8. Why is filtering facts insufficient to ensure sensitive data is not stored in logs or caches?

**Answer Hints:** (1) `gather_subset`; (2) `!all` still keeps `min`, while `!all,!min` drops the minimal set as well; (3) `['!all', '!min', 'distribution', 'os_family']`; (4) `filter` only filters returned keys; (5) no, filter the top-level key and use Jinja2 for nested access; (6) host name from inventory is immediately available, whereas OS family usually requires gathering/cache; (7) data may remain from an earlier collection or cache; (8) other sources and outputs can still store data, so collection, permissions, and logging must be controlled.

## References

- [Ansible — `ansible.builtin.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — `ansible.builtin.gather_facts` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/gather_facts_module.html)
- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Playbook keywords: `gather_facts`, `gather_subset`, `gather_timeout`](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Fact caching](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
