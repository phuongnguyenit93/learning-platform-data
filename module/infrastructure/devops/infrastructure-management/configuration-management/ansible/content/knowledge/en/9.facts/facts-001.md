# Gathering Target Host Information with gather_facts and setup

## 1. Lesson Objectives

An Ansible playbook often needs to know **which operating system, architecture, network interfaces, and service manager a target host is running** before making configuration decisions. Ansible can gather that information automatically instead of requiring manual entries in the inventory.

In the **Facts** chapter of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module, this lesson connects inventory, connections, playbooks, modules, and Jinja2 variables to infrastructure configuration automation based on the actual state of each host. Facts also help design roles, collections, and change-verification workflows consistently across multiple environments.

After completing this lesson, you will be able to:

1. Explain what **facts** are and how they differ from **inventory variables** and **magic variables**.
2. Understand how the `gather_facts` play keyword starts the fact-gathering process and the role of the `ansible.builtin.setup` module.
3. Run `setup` using an ad hoc command, inspect facts in `ansible_facts`, and use them in Jinja2, `when`, or `debug` tasks.
4. Select the gathering scope using `gather_subset`, distinguish it from `filter`, and decide when to use `gather_facts: false`.
5. Recognize missing facts, stale facts, gathering overhead across many hosts, and how to use fact caching in a controlled manner.

> **Lab Scope:** Examples can run on `localhost` on a Linux/macOS control node with compatible Ansible and Python. When moving to real managed nodes, you must have compatible inventory, connectivity, and Python/module runtime. Windows and network device examples require platform-specific facts modules.

## 2. What Are Facts?

**Ansible facts** are data describing the observable state of a managed node at the time of gathering, such as:

- Operating system: `distribution`, `distribution_major_version`, `os_family`.
- System: `architecture`, `kernel`, `hostname`, `python`.
- Network: `interfaces`, `default_ipv4`, observable addresses and routes.
- Resources: `devices`, `mounts`, memory, CPU, or virtualization environment information.
- Services: the service management system type `service_mgr`, used to select appropriate modules and parameters.

Depending on the operating system, access permissions, and dependent packages, not every fact is available. A minimal Linux machine might lack the `ip` utility required for some network facts; a restricted account might not be able to read certain system information.

### Distinguishing Three Data Groups

| Data Group | Source | Example | Meaning |
| --- | --- | --- | --- |
| **Fact** | Gathered from target host via facts module | `ansible_facts['os_family']` | Describes host state at the time of gathering |
| **Inventory variable** | Inventory, `host_vars`, `group_vars`, inventory plugin | `ansible_host`, `ansible_user`, `app_env` | Declares how to connect, groups, and intended configuration |
| **Magic variable** | Provided by the Ansible engine | `inventory_hostname`, `groups`, `hostvars` | Describes execution context or host set |

For example, a host has the alias `app01` in the inventory and the variable `ansible_host=192.0.2.11`. If the actual OS reports hostname `app-prod-01`, then:

- `inventory_hostname` is `app01`, even before facts are gathered.
- `ansible_host` is the address Ansible connects to, provided by the inventory.
- `ansible_facts['hostname']` after gathering may be `app-prod-01`.

These variables are **not three ways of writing the same value**. Using the wrong data type can cause templates, monitoring configurations, or playbook branching to produce unexpected results.

## 3. Automatic Fact Gathering Flow

In a typical Ansible play, automatic fact gathering is enabled by default. Before running the tasks under `tasks:`, Ansible performs a `Gathering Facts` step on the play's hosts.

Structurally, **`gather_facts` is a play keyword**; when enabled, Ansible uses the `ansible.builtin.gather_facts` action/module to run the configured fact modules. In standard environments, **the default module is `ansible.builtin.setup`**. This allows customizing fact modules for specific platforms while keeping the `gather_facts: true` interface at the play level.

```mermaid
flowchart TD
    A["Read inventory and hosts pattern"] --> B["Select managed nodes"]
    B --> C{"Is gather_facts enabled on the play?"}
    C -->|Yes| D["gather_facts action"]
    D --> E["Configured fact modules; default setup"]
    E --> F["Connect and gather info on target host"]
    F --> G["Store facts per host in ansible_facts"]
    C -->|No| H["Skip automatic gathering"]
    G --> I["Execute play tasks"]
    H --> I
    I --> J["Can call setup manually to add/refresh facts"]
```

Example play that only reads operating system information:

```yaml
---
- name: View operating system information
  hosts: linux
  gather_facts: true

  tasks:
    - name: Print operating system and version
      ansible.builtin.debug:
        msg: >-
          {{ ansible_facts['distribution'] }}
          {{ ansible_facts['distribution_version'] }}
```

Here `gather_facts: true` sits at the **same level** as `hosts:` and `tasks:`, not as a task or a parameter of `debug`. Gathering occurs before the `debug` task, so relevant facts can be read right in the first task.

### How Do `gather_facts` and `setup` Differ?

| Component | Usage Level | Primary Role |
| --- | --- | --- |
| `gather_facts: true/false` | **Play keyword** | Enables/disables **automatic** fact gathering **before tasks** |
| `ansible.builtin.gather_facts` | Module/action | Coordinates one or more configured fact modules |
| `ansible.builtin.setup` | Module | Gathers common system facts on target host; supports `gather_subset`, `filter`, `gather_timeout` |
| `ansible_facts` | Per-host dictionary | Where playbooks can read most gathered facts |
| `gather_subset`, `gather_timeout` at play level | **Play keywords** | Passes gathering options to the corresponding fact plugin/action |

Do not confuse `ansible.builtin.setup` with an OS `setup` utility or the Ansible installation process. It is a **data-gathering module** and normally does not actively modify target host configuration.

## 4. Requirements for Successful Fact Gathering

On Linux/Unix with a standard SSH connection, ensure:

1. The control node has compatible Ansible and Python. Check with `ansible --version`.
2. The host appears in the inventory and Ansible resolves the correct alias, address, user, port, and connection plugin.
3. The target host allows Ansible to connect/authenticate, e.g., via SSH.
4. The managed node has a Python version supported by `ansible-core`; the interpreter must be able to execute modules.
5. The account has access to the system information required by the fact subsets; some specific details may require privilege escalation or additional system tools.

`ansible.builtin.ping` is typically a baseline check for connectivity and Python module execution capability before gathering a large set of facts:

```bash
ansible -i 'localhost,' localhost -c local -m ansible.builtin.ping
```

A `"ping": "pong"` response confirms Ansible can run a module on the test target. It is **not an ICMP ping** and does not prove all facts will be gathered. `setup` may require reading additional information sources and can still encounter errors or return missing fields.

## 5. Lab 1: Running `setup` via Ad Hoc Command

You can explore facts right in a Linux/macOS control node shell (or a Linux shell used for practice):

```bash
ansible --version

# Print all facts for localhost (output can be very long)
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup
```

Explanation:

- `-i 'localhost,'` passes a host directly into the inventory inline; the trailing comma indicates a host list rather than a file path.
- `localhost` is the target host pattern.
- `-c local` requests a local connection rather than SSH.
- `-m ansible.builtin.setup` invokes the facts module from the `ansible.builtin` collection.

Illustrative abbreviated output:

```text
localhost | SUCCESS => {
    "ansible_facts": {
        "ansible_architecture": "x86_64",
        "ansible_distribution": "Ubuntu",
        "ansible_distribution_major_version": "24",
        "ansible_os_family": "Debian",
        "ansible_python_version": "3.12.3"
    },
    "changed": false
}
```

The Ubuntu/architecture/Python values here are **examples only**, not assumed configurations for the learner's machine. Actual facts depend on the machine, OS distribution, and gathering options. The `changed: false` result shows that the `setup` module does not report modifying system configuration.

### Reading Returned Keys Correctly

In the **raw output of the `setup` module** when called ad hoc, you typically see:

```text
ansible_facts:
  ansible_distribution: Ubuntu
  ansible_os_family: Debian
  ansible_hostname: lab01
```

However, inside a **playbook after Ansible injects facts into host variables**, you can access:

```jinja2
{{ ansible_facts['distribution'] }}
{{ ansible_facts['os_family'] }}
{{ ansible_facts['hostname'] }}
```

This is how you access the **`ansible_facts` dictionary after Ansible processes facts**, where key names normally have the `ansible_` prefix stripped. By default, Ansible may also expose some facts as top-level variables like `ansible_distribution`, though that behavior can be disabled via `INJECT_FACTS_AS_VARS`. For playbook clarity, prefer `ansible_facts['distribution']` and look up the actual key name.

**Avoid guessing:** not every fact seen in `setup` output exists on every platform. Check `is defined` or use `default(...)` when system conditions may vary.

### Narrowing Printed Output

When you only need the Linux distribution:

```bash
ansible -i 'localhost,' localhost -c local \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'
```

The output will focus on fact keys matching `ansible_distribution*`, such as the OS name and version. The filter pattern is a **shell-style wildcard** (using `fnmatch`), unlike standard regular expressions.

## 6. Lab 2: Playbook with Automatic Fact Gathering

Create `facts-auto.yml` with the following content:

```yaml
---
- name: Test gather_facts on the control node itself
  hosts: localhost
  connection: local
  gather_facts: true

  tasks:
    - name: Verify OS facts are present
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
          - ansible_facts['distribution'] is defined
        fail_msg: "Missing OS facts from setup"

    - name: Print hostname and OS
      ansible.builtin.debug:
        msg: >-
          Inventory alias={{ inventory_hostname }},
          system hostname={{ ansible_facts['hostname'] | default('unknown') }},
          OS={{ ansible_facts['distribution'] }},
          family={{ ansible_facts['os_family'] }}

    - name: Test conditional based on family
      ansible.builtin.debug:
        msg: "This is a Debian OS family host"
      when: ansible_facts['os_family'] == 'Debian'
```

Run syntax and host checks first:

```bash
ansible-playbook -i 'localhost,' facts-auto.yml --syntax-check
ansible-playbook -i 'localhost,' facts-auto.yml --list-hosts
```

Then execute:

```bash
ansible-playbook -i 'localhost,' facts-auto.yml
```

You will see a `Gathering Facts` step before `TASK [Verify OS facts are present]`. The outcome of the `when` clause depends on the host running it: if it is not in the `Debian` family, the task will be marked `skipped`. This is expected behavior.

### Distinguishing Inventory Alias from System Hostname

In the lab, both values may be `localhost` or differ. `inventory_hostname` comes from the host name in the inventory and **does not require running `setup`**; `ansible_facts['hostname']` is retrieved from the actual OS after gathering. With dynamic inventories, the alias may be based on an instance ID or cloud-provided name, differing from the OS hostname.

## 7. Lab 3: Disabling Automatic Gathering and Calling `setup` When Needed

Sometimes a play only needs inventory information or a few very simple tasks. In such cases, you can disable `gather_facts` to avoid spending time on automatic gathering:

```yaml
---
- name: Gather facts on demand only
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Inventory alias is still available
      ansible.builtin.debug:
        msg: "Host in inventory: {{ inventory_hostname }}"

    - name: Gather only distribution info
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution
        filter:
          - 'ansible_distribution*'

    - name: Print newly gathered info
      ansible.builtin.debug:
        msg: >-
          Distro={{ ansible_facts['distribution'] | default('unknown') }},
          version={{ ansible_facts['distribution_version'] | default('unknown') }}
```

Save this file as `facts-on-demand.yml` and run it in a **separate command** to avoid confusing facts left over from the previous playbook:

```bash
ansible-playbook -i 'localhost,' facts-on-demand.yml --syntax-check
ansible-playbook -i 'localhost,' facts-on-demand.yml
```

Unlike `facts-auto.yml`, this play does not automatically run a `Gathering Facts` step at the beginning. The `ansible.builtin.setup` module runs only **at the declared task position**, and the corresponding facts are then updated for subsequent tasks.

**Key takeaway:** `gather_facts: false` only disables **the play's automatic gathering**. It does not prevent you from explicitly running `setup` or another facts module. Nor does it clear facts already present from an earlier play in the same run or loaded from cache; therefore, do not take "still seeing a fact" as proof that the play gathered fresh facts.

### When to Use Each Approach?

| Need | Approach | Benefits / Trade-offs |
| --- | --- | --- |
| Standard configuration playbook needing lots of system data | `gather_facts: true` | Facts ready before tasks; incurs gathering time |
| Need facts after the play starts or after the system changed | Call `ansible.builtin.setup:` in `tasks` | Can gather/refresh at the desired point |
| Job only needs inventory variables, not OS state | `gather_facts: false` | Reduces initial overhead, but cannot rely on unavailable facts |
| Large fleet needing only a few fact types | Choose an appropriate `gather_subset` | Reduces gathering workload; must verify required facts remain available |
| Only want to inspect a few fact keys on CLI | `setup` with `filter` | Reduces returned/displayed data; does not necessarily reduce gathering work |

## 8. `gather_subset` and `filter` Are Not Substitutes

Both options are supported by the `ansible.builtin.setup` module, but they act at **two different stages**.

| Option | Primary Effect | Example | Notes |
| --- | --- | --- | --- |
| `gather_subset` | Limits **which information groups to gather** | `['!all', '!min', 'distribution']` | Helps avoid unnecessary gathering steps |
| `filter` | Filters **returned fact keys** by name pattern | `['ansible_distribution*']` | Only filters top-level keys under `ansible_facts`; does not query deeply nested objects |

### 8.1. Commonly Used `gather_subset` Values

| Value | Meaning |
| --- | --- |
| `all` | Gathers all subsets the module supports by default |
| `'!all'` | Gathers only the default **min** set, excluding additional subsets |
| `'!all', '!min'` | Excludes the `min` set as well; required subsets can be added afterward |
| `distribution` | OS distribution data group |
| `network` | Network info group; results depend on tools, permissions, and platform |
| `hardware` | Hardware, memory, and devices group depending on platform |
| `'!hardware'` | Excludes the hardware group when used with a broader gathering set |

Example **selecting only the distribution group and excluding min**:

```yaml
- name: Gather distribution fact group
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
```

Example **gathering the min set**:

```yaml
- name: Gather minimal fact set
  ansible.builtin.setup:
    gather_subset:
      - '!all'
```

Example **gathering the min set plus network**:

```yaml
- name: Gather a subset of network facts
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - network
```

You can also apply `gather_subset` directly at the **play level** for automatic gathering:

```yaml
---
- name: Gather only needed fact groups at play start
  hosts: linux
  gather_facts: true
  gather_subset:
    - '!all'
    - network
  gather_timeout: 20

  tasks:
    - name: Print network fact if gathered
      ansible.builtin.debug:
        msg: >-
          {{ ansible_facts.get('default_ipv4', {}).get('address', 'unavailable') }}
```

`gather_timeout` at the play level adjusts the timeout passed to fact gathering. It does not replace the SSH connection timeout and is not guaranteed to fix unreachable errors. Different fact modules may support different subsets and timeouts; choose options matching the documentation of the actual fact module in use.

### 8.2. Example Combining `filter` and `gather_subset`

```yaml
- name: Gather distribution and return only keys starting with ansible_distribution
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
    filter:
      - 'ansible_distribution*'
```

If you only add `filter: ['ansible_distribution*']` while keeping the default `gather_subset`, the module may still have to **gather many fact groups** before filtering the result. Therefore, to reduce execution overhead, prioritize adjusting `gather_subset` first.

For Windows, the `ansible.builtin.setup` documentation notes that **`filter` is not supported in the same way as on POSIX**. Do not use Linux filter test results as assumptions for Windows.

## 9. Using Facts in Conditionals, Templates, and Roles

A common application is configuring systems by OS family:

```yaml
---
- name: Select path based on OS family
  hosts: linux
  gather_facts: true

  tasks:
    - name: For Debian family hosts
      ansible.builtin.debug:
        msg: "Will use Debian configuration conventions"
      when: ansible_facts.get('os_family') == 'Debian'

    - name: For RedHat family hosts
      ansible.builtin.debug:
        msg: "Will use RedHat configuration conventions"
      when: ansible_facts.get('os_family') == 'RedHat'
```

This example **only prints messages**; it does not install packages or modify machines. In real roles, you can use facts to pick the appropriate package name, template file, or service manager, then run the matching module.

Using facts in Jinja2 strings:

```yaml
- name: Print host summary
  ansible.builtin.debug:
    msg: >-
      {{ inventory_hostname }} runs
      {{ ansible_facts.get('distribution', 'unknown') }}
      on {{ ansible_facts.get('architecture', 'unknown') }} architecture
```

An example conditional that checks facts first:

```yaml
- name: Only perform check when IPv4 route info is available
  ansible.builtin.debug:
    msg: "{{ ansible_facts['default_ipv4']['address'] }}"
  when:
    - ansible_facts['default_ipv4'] is defined
    - ansible_facts['default_ipv4']['address'] is defined
```

**Note:** container networks, hosts without a default route, or hosts missing system tools may not have a valid `default_ipv4`. Without handling missing fields, templates may fail or tasks may be mis-evaluated.

### Other Hosts' Facts via `hostvars`

In a multi-host system, you can reference facts from another host:

```jinja2
{{ hostvars['db01']['ansible_facts']['os_family'] }}
```

This expression is safe only when **`db01` is in the inventory** and its facts **have already been gathered in an earlier play or exist in cache**. `hostvars` itself does not trigger connections to gather facts for every host. When relying on data across multiple plays, you must order gathering properly, check fact existence, and account for cache staleness.

## 10. Fact Caching: Conditional Optimization

Facts are normally kept in **memory** for the current Ansible run. By default, the `memory` cache plugin does not persist across separate runs. With hundreds or thousands of hosts, repeatedly gathering all facts can significantly increase runtime and load on target hosts.

Ansible supports **fact cache plugins** such as `ansible.builtin.jsonfile` to retain facts between runs:

```ini
# ansible.cfg - example for a Linux runner with a managed cache directory
[defaults]
fact_caching = ansible.builtin.jsonfile
fact_caching_connection = /var/lib/ansible/fact-cache
fact_caching_timeout = 3600
```

This is an example configuration; **it does not automatically create the cache directory**. Before using it, you must grant appropriate permissions for the runner on the chosen path and understand how Ansible reads `ansible.cfg`. Do not place cache files in public directories or inside committed repository directories.

Meaning:

- `fact_caching` selects the storage plugin.
- `fact_caching_connection` specifies where data is stored—in the example, a path on the **control node/runner**.
- `fact_caching_timeout` is the expiration time in seconds, here `3600` seconds.

**Trade-off:** caching reduces gathering frequency, but facts can become **stale** after a machine changes its IP, upgrades its OS, adds volumes, or changes network configuration. For tasks requiring fresh state, explicitly invoke `setup` at the needed point and verify the result. Do not treat the cache as a real-time monitoring database.

**Fact cache differs from inventory cache:** fact cache stores information obtained *from managed nodes*; inventory cache stores *host discovery results from dynamic inventory sources*. They may use similar plugins, but their purposes and refresh policies differ.

Be careful with stored data: facts can contain hostnames, network addresses, mount points, environment information, or internal infrastructure details. Enforce permissions, control retention periods, and avoid printing full `ansible_facts` to public logs.

## 11. Refreshing Facts When a Machine Changes

A long playbook may alter network configuration, install packages, change the hostname, or mount filesystems after the initial play `Gathering Facts` has completed. Initially gathered facts reflect **the state at an earlier point in time**.

You can invoke `setup` again after changes:

```yaml
- name: Refresh network facts after configuration update
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - network

- name: Observe new default IPv4 address
  ansible.builtin.debug:
    msg: >-
      {{ ansible_facts.get('default_ipv4', {}).get('address', 'unavailable') }}
```

This is strictly a step to **re-read information**; it does not configure routes or IPs. When changing connectivity on real machines, follow a dedicated procedure to avoid losing SSH/WinRM mid-run.

Another example is `ansible_facts['date_time']`: this value represents the time **when facts were gathered**, which may no longer be current at the end of a multi-hour playbook. When you need the actual time at execution, use an appropriate method to fetch the time at that point; do not assume a gathered fact is a continuously updating clock.

## 12. Fact Modules and Heterogeneous Operating Systems

Available facts and gathering mechanisms depend on the platform:

| Managed Target | Approach | Things to Note |
| --- | --- | --- |
| **Linux/Unix over SSH** | `ansible.builtin.setup`, `gather_facts: true` | Requires compatible Python and system utilities for certain fact groups |
| **Windows** | Fact gathering coordinated by connection/platform; `ansible.windows.setup` available | Requires the appropriate Windows collection, permissions, and connection; `filter` structure/capabilities differ |
| **Network devices** | Platform collection fact modules (e.g., `*_facts`) and corresponding fact gathering | Do not default to shell/Python like Linux hosts; check `gather_subset` supported by that module |
| **localhost** | `connection: local`, `ansible.builtin.setup` | Gathers information about **the machine running Ansible itself**, not a remote managed node |

Example commands for a Windows group **already configured with a valid connection**:

```bash
ansible-galaxy collection list ansible.windows
ansible -i windows.ini windows -m ansible.windows.setup
```

The `windows` group and `windows.ini` file here are illustrative names only; you must have an actual Windows inventory and a working connection plugin. Do not run Linux `setup` simply because the module shares a name and assume all facts/options are identical.

Network devices typically provide dedicated facts such as interfaces, platform, or network resources via their respective collections. For networking, choose the connection and module according to the device platform; do not mechanically apply `Linux/localhost` examples.

## 13. Troubleshooting Fact Gathering Failures

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `UNREACHABLE` at `Gathering Facts` | Wrong inventory, network/SSH/WinRM, user, key, or connection permissions | Check `ansible-inventory`, connection method, and an appropriate Ansible ping test |
| `MODULE FAILURE` or `/usr/bin/python: not found` | Python on managed node is missing, outside supported range, or interpreter detected incorrectly | Use `raw`/SSH to check Python; set `ansible_python_interpreter` correctly if needed |
| `ansible_facts[...] is undefined` | `gather_facts: false`, subset/filter removed required key, module error, or fact does not exist on OS | Inspect `ansible_facts.keys()` safely; choose subset and check `is defined` |
| Expected network facts missing | Missing `iproute2`/system utilities, restricted container, or no default route | Inspect `setup` output and target packages; do not assume every interface exists |
| Hostname fact differs from inventory alias | `inventory_hostname` is an alias; fact comes from actual OS | Choose the right data source for the configuration purpose |
| Slow gathering across large group | Gathering too many subsets, timeouts, connection latency, or unoptimized cache | Measure actual runtime; reduce `gather_subset` and use time-bounded caching if appropriate |
| Stale facts after network change | `setup` only ran at start of play or facts came from cache | Call `setup` at the update point; evaluate TTL |
| Task runs despite missing facts | Default Jinja2/`when` condition or pre-existing data from another play/cache | Verify source and timing of gathering; add assertions when fresh facts are required |

To observe concretely:

```bash
# Verify Ansible runtime
ansible --version

# Test connectivity and module execution capability (Linux/localhost)
ansible -i 'localhost,' localhost -c local -m ansible.builtin.ping

# View only distribution facts group
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all,!min,distribution filter=ansible_distribution*'
```

When running against real Linux VMs, replace `localhost` with the appropriate host pattern and `-i`, and omit `-c local` if connecting via SSH. Add `-vvv` when tracing errors, keeping in mind that verbose logs and facts can contain sensitive metadata. Do not send full `setup` outputs or fact caches to publicly readable locations.

### Should You Always Ignore Fact Gathering Errors and Continue?

You should not use a blanket error-ignoring mechanism to turn missing facts into a false success. If a role relies on `ansible_facts['os_family']` to pick software packages, continuing without knowing the OS can lead to misconfiguration. A better approach is to narrow subsets to what is actually needed, fix the root error source, and **assert prerequisites** before making changes.

Conversely, if a play needs no facts at all (e.g., only using inventory to call an API or check metadata), disabling `gather_facts` from the outset makes the intent much clearer.

## 14. Guided Practice Exercises

### Exercise 1: Distinguishing Values

Inventory has alias `node-a`, `ansible_host=192.0.2.10`. `setup` returns `ansible_hostname: app01`.

**Question:** What are the three values of `inventory_hostname`, `ansible_host`, and `ansible_facts['hostname']`?

**Answer:** `node-a`, `192.0.2.10`, and `app01`, respectively. The alias and connection info come from the inventory, whereas the OS hostname comes from the fact.

### Exercise 2: Why Is Gathering Facts Missing?

A playbook starts with:

```yaml
- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Display alias
      ansible.builtin.debug:
        var: inventory_hostname
```

**Question:** Why does the `Gathering Facts` step not appear, and does the `debug` task still run?

**Answer:** `gather_facts: false` disables the automatic step. `inventory_hostname` is a magic variable available from the inventory, so it can still be printed without facts.

### Exercise 3: Distinguishing `filter` and `gather_subset`

A learner wants to optimize a play that only needs distribution info. Two options:

- A: default `setup` with `filter: ['ansible_distribution*']`.
- B: `setup` with `gather_subset: ['!all', '!min', 'distribution']` and the corresponding filter.

**Question:** Which option reduces the gathering scope?

**Answer:** **B**. `gather_subset` limits the gathering work groups; `filter` mainly reduces the keys returned. Real measurements are required to prove performance gains on a specific system.

### Exercise 4: Protecting a Task Against Missing Facts

Write a task that prints the default IPv4 only when that fact has a value.

**Reference Answer:**

```yaml
- name: Print IPv4 address when available
  ansible.builtin.debug:
    msg: "{{ ansible_facts['default_ipv4']['address'] }}"
  when:
    - ansible_facts['default_ipv4'] is defined
    - ansible_facts['default_ipv4']['address'] is defined
```

### Exercise 5: Avoiding Stale Facts

A two-hour job captures `ansible_facts['date_time']` at the start of the play to log a timestamp in the final task. Later, the machine's network address is changed and the job also reads the old `default_ipv4`.

**Question:** What are the two issues?

**Answer:** Facts reflect the time of gathering, so `date_time` is no longer the current time and `default_ipv4` may reflect the old network state. Re-gather the needed facts or obtain the time right when logging; do not expect facts to update continuously on their own.

### Completion Checklist

- [ ] Can explain that `gather_facts` is a play keyword while `setup` is a module.
- [ ] Ran `setup` on `localhost` and distinguished raw output from `ansible_facts` used in playbooks.
- [ ] Wrote a playbook with `gather_facts: true` and one with `gather_facts: false` calling `setup` manually.
- [ ] Used `gather_subset` to reduce gathering scope without confusing it with `filter`.
- [ ] Accessed facts safely when a fact might not exist.
- [ ] Understood fact caching, data lifecycle, and why facts become stale.
- [ ] Know how to select appropriate fact modules when targeting Windows or network devices.

## 15. Official References

1. [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html): facts, access via `ansible_facts`, `hostvars`, fact caching, and local facts.
2. [`ansible.builtin.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html): `filter`, `gather_subset`, `gather_timeout` parameters, and platform capabilities.
3. [`ansible.builtin.gather_facts` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/gather_facts_module.html): action coordinating fact modules and default behavior using `setup`.
4. [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): play-level `gather_facts`, `gather_subset`, `gather_timeout`.
5. [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache/jsonfile.html): fact cache/inventory cache lifecycle and configuration.
6. [`ansible.builtin.jsonfile` cache plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/jsonfile_cache.html): storage location and cache expiration.
7. [`ansible.windows.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/setup_module.html): fact gathering for Windows.
8. [Ansible — Gathering facts from network devices](https://docs.ansible.com/projects/ansible/latest/network/getting_started/first_playbook.html): selecting fact modules for network devices.

**Key Takeaway:** `gather_facts` determines **when automatic gathering runs**; `ansible.builtin.setup` performs **the fact retrieval**; `ansible_facts` makes that data available in the playbook. Gather only what you genuinely need, validate data before using it, and refresh facts when host state changes to reduce misconfiguration risks across multiple hosts.
